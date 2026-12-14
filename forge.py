import ast
import json
import os
import random
import time
import numpy as np
from memoire_tranche import MemoireROM, MemoireTranche
from moteur import MoteurTernaire
from sandbox import Sandbox

FICHIER_SORTIE = "main.py++"
FICHIER_META = "etat_forge.json"

JEU_APPRENTISSAGE = [(0, 0), (2, 3), (5, 1), (10, 4), (1, 8), (-2, 5)]
JEU_VALIDATION = [(15, 6), (100, 25), (3, 80), (-4, 9), (0, -7), (7, -3)]


def cible(a: int, b: int) -> int:
    # Doublement de a, ajustement de b, et constante plus élevée
    return (2 * a) - b + 12


def executer_session(
    taux_apprentissage: float = 0.1477,
    temperature: float = 0.6647,
    seuil_ennui: int = 3,
    cycles_max: int = 2500,
    utiliser_familiarite: bool = True,
    max_hypotheses: int | None = 4096,
    fichier_rom: str | None = "rom_acquis.json",
) -> dict:
    memoire = MemoireTranche(
        seuil_ennui=seuil_ennui,
        max_hypotheses=max_hypotheses,
    )
    if fichier_rom:
        memoire.charger_depuis_rom(MemoireROM(fichier_rom))

    moteur = MoteurTernaire(
        memoire=memoire,
        taux_apprentissage=taux_apprentissage,
        temperature=temperature,
        utiliser_familiarite=utiliser_familiarite,
    )

    meilleure_fitness = -float("inf")
    meilleur_hex = ""
    signal = 0.0
    cycle_trouve = cycles_max + 1
    distance_estimee = float(len(JEU_APPRENTISSAGE))

    for cycle in range(1, cycles_max + 1):
        bruit, ennui = memoire.analyser_dynamique(str(moteur.dernier_chemin))
        candidat = moteur.generer_candidat(signal_precedent=signal, bruit=bruit, ennui=ennui)
        fitness, cas_ok = moteur.evaluer(
            candidat,
            JEU_APPRENTISSAGE,
            cible,
            distance_estimee=distance_estimee,
        )

        # Mise à jour de la distance estimée au but (cas non validés restants)
        distance_estimee = float(max(0, len(JEU_APPRENTISSAGE) - cas_ok))

        if cas_ok > 0:
            moteur.renforcer_sequence(candidat, delta=0.03 * cas_ok)
            moteur.synchroniser_acquis()

        if fitness > meilleure_fitness or (
            fitness == meilleure_fitness and meilleur_hex and len(candidat) < len(meilleur_hex)
        ):
            meilleure_fitness = fitness
            meilleur_hex = candidat
            signal = 2.2
        elif cas_ok > 0:
            # Récompense intermédiaire : la pièce est sur la tranche, on ne punit pas
            signal = 0.4
        else:
            signal = -0.35

        if cas_ok == len(JEU_APPRENTISSAGE):
            cycle_trouve = cycle
            break

    # Contrôle hors apprentissage
    valides_hors_test = 0
    if meilleur_hex:
        for va, vb in JEU_VALIDATION:
            _, res = Sandbox.executer(meilleur_hex, va, vb)
            if res == cible(va, vb):
                valides_hors_test += 1

    score = (valides_hors_test * 10.0) + max(0.0, (cycles_max - min(cycle_trouve, cycles_max)) * 0.05)
    return {
        "score": round(score, 4),
        "cycles": cycle_trouve,
        "hex": meilleur_hex,
        "taux_apprentissage": round(taux_apprentissage, 4),
        "temperature": round(temperature, 4),
        "seuil_ennui": seuil_ennui,
        "utiliser_familiarite": utiliser_familiarite,
        "max_hypotheses": max_hypotheses,
        "acquis": memoire.acquis_valides(),
        "etats": memoire.resume_etats(),
        "economie": memoire.stats_economie(),
    }


def comparer_familiarite(graine: int = 42):
    """Compare Situation A (sans familiarité) vs Situation A' (avec familiarité & raccourcis)."""
    random.seed(graine)
    np.random.seed(graine)
    res_classique = executer_session(utiliser_familiarite=False)

    random.seed(graine)
    np.random.seed(graine)
    res_optimise = executer_session(utiliser_familiarite=True)

    print("=== COMPARAISON SITUATION A (Classique) vs A' (Familiarité / Raccourcis) ===")
    print(f"Classique (A)  : score={res_classique['score']} | cycles={res_classique['cycles']} | états={res_classique['etats']} | hex={res_classique['hex']}")
    print(f"Optimisé  (A') : score={res_optimise['score']} | cycles={res_optimise['cycles']} | états={res_optimise['etats']} | hex={res_optimise['hex']}")
    print(f"Économies (A') : {res_optimise['economie']}")


def simuler_flux(
    nb_requetes: int = 5000,
    fenetre: int = 1000,
    taux_apprentissage: float = 0.1477,
    temperature: float = 0.6647,
    seuil_ennui: int = 3,
    graine: int = 42,
):
    """Simule un flux soutenu de requêtes avec répétitions (familiarité)
    et compare A (sans familiarité) vs A' (avec familiarité & coupures)."""

    pool_cibles = [
        cible,
        cible,
        cible,
        lambda a, b: a + (2 * b) + 3,
        lambda a, b: (3 * a) - b + 5,
    ]
    entrees_recurrentes = JEU_APPRENTISSAGE
    candidats_connus = [
        "48d1e04829d04883c0054883c0054883c002c3",
        "48ffc048d1e04801d04883c005c3",
        "48d1e04801d048ffc04829d04801d04883c00548ffc0c3",
    ]

    def lancer_mode(utiliser_fam: bool) -> dict:
        random.seed(graine)
        np.random.seed(graine)

        memoire = MemoireTranche(seuil_ennui=seuil_ennui)
        moteur = MoteurTernaire(
            memoire=memoire,
            taux_apprentissage=taux_apprentissage,
            temperature=temperature,
            utiliser_familiarite=utiliser_fam,
        )

        signal = 0.0
        succes_flux = 0
        historique_fenetres = []
        t0 = time.perf_counter()

        for req in range(1, nb_requetes + 1):
            fn_actuelle = pool_cibles[req % len(pool_cibles)]
            if req % 10 < 7:
                candidat = candidats_connus[req % len(candidats_connus)]
            else:
                bruit, ennui = memoire.analyser_dynamique(str(moteur.dernier_chemin))
                candidat = moteur.generer_candidat(signal_precedent=signal, bruit=bruit, ennui=ennui)

            _, cas_ok = moteur.evaluer(candidat, entrees_recurrentes, fn_actuelle)
            if cas_ok == len(entrees_recurrentes):
                succes_flux += 1
                signal = 1.5
            elif cas_ok > 0:
                signal = 0.3
            else:
                signal = -0.25

            if req % fenetre == 0:
                historique_fenetres.append({
                    "req": req,
                    "etats": memoire.resume_etats(),
                    "eco": memoire.stats_economie(),
                })

        duree = max(1e-9, time.perf_counter() - t0)
        return {
            "duree_s": round(duree, 4),
            "req_par_sec": int(nb_requetes / duree),
            "succes_flux": succes_flux,
            "etats": memoire.resume_etats(),
            "economie": memoire.stats_economie(),
            "fenetres": historique_fenetres,
        }

    res_a = lancer_mode(False)
    res_b = lancer_mode(True)

    print(f"=== SIMULATION FLUX ({nb_requetes} requêtes, fenêtre {fenetre}) ===")
    print(f"A (Classique) : {res_a['duree_s']}s ({res_a['req_par_sec']} req/s) | succès={res_a['succes_flux']} | états={res_a['etats']}")
    print(f"A'(Optimisé)  : {res_b['duree_s']}s ({res_b['req_par_sec']} req/s) | succès={res_b['succes_flux']} | états={res_b['etats']}")
    print(f"Économies A'  : {res_b['economie']}")
    for f in res_b["fenetres"]:
        print(f"  [Req {f['req']:05d}] états={f['etats']} | éco={f['eco']}")


def generer_script_main_pp(resultat: dict, version: int) -> str:
    return f'''"""main.py++ — Version {version:03d} générée par raisonnement ternaire (1 / 0 / 1&0)
Score : {resultat["score"]} | Cycles : {resultat["cycles"]} | États : {resultat["etats"]}
"""

from forge import executer_session, JEU_VALIDATION, cible
from sandbox import Sandbox

PARAMETRES_ELUS = {{
    "taux_apprentissage": {resultat["taux_apprentissage"]},
    "temperature": {resultat["temperature"]},
    "seuil_ennui": {resultat["seuil_ennui"]},
    "utiliser_familiarite": {resultat.get("utiliser_familiarite", True)},
}}

ACQUIS_CANONIQUES = {repr(resultat["acquis"])}


def main():
    print("=== EXÉCUTION DE main.py++ (v{version:03d}) ===")
    res = executer_session(**PARAMETRES_ELUS)
    print(f"Résultat : cycles={{res['cycles']}} | hex={{res['hex']}} | états={{res['etats']}} | économies={{res.get('economie')}}")
    if res["hex"]:
        for a, b in JEU_VALIDATION:
            _, out = Sandbox.executer(res["hex"], a, b)
            print(f"  f({{a}}, {{b}}) = {{out}} (attendu {{cible(a, b)}})")


if __name__ == "__main__":
    main()
'''


def forger_meilleure_version(
    tentatives: int = 8,
    max_hypotheses: int | None = 4096,
    fichier_rom: str | None = "rom_acquis.json",
):
    etat_precedent = {
        "version": 0,
        "score": -float("inf"),
        "taux_apprentissage": 0.1477,
        "temperature": 0.6647,
        "seuil_ennui": 3,
        "max_hypotheses": max_hypotheses,
    }
    if os.path.exists(FICHIER_META):
        with open(FICHIER_META, "r", encoding="utf-8") as f:
            etat_precedent.update(json.load(f))

    meilleur = dict(etat_precedent)
    borne_ram = meilleur.get("max_hypotheses", max_hypotheses)
    rom = MemoireROM(chemin_fichier=fichier_rom) if fichier_rom else None

    print(
        f"=== DÉPART FORGE TERNAIRE (Version actuelle : v{meilleur['version']:03d} "
        f"| Score : {meilleur['score']} | max_hypotheses : {borne_ram}) ==="
    )

    for i in range(1, tentatives + 1):
        lr = max(0.03, min(0.4, meilleur["taux_apprentissage"] * random.uniform(0.8, 1.25)))
        temp = max(0.4, min(1.8, meilleur["temperature"] * random.uniform(0.85, 1.2)))
        ennui = max(3, min(10, meilleur["seuil_ennui"] + random.choice([-1, 0, 1])))

        res = executer_session(
            taux_apprentissage=lr,
            temperature=temp,
            seuil_ennui=ennui,
            max_hypotheses=borne_ram,
            fichier_rom=fichier_rom,
        )
        print(
            f"[Essai {i:02d}] score={res['score']} | cycles={res['cycles']} | "
            f"états={res['etats']} | éco={res['economie']} | hex={res['hex']}"
        )

        if rom is not None and res["acquis"]:
            nouveaux = {k: v for k, v in res["acquis"].items() if not rom.est_en_rom(k)}
            if nouveaux:
                rom.graver(nouveaux)

        if res["score"] > meilleur["score"] + 1e-6:
            nouvelle_ver = meilleur["version"] + 1
            code = generer_script_main_pp(res, nouvelle_ver)
            ast.parse(code)

            with open(FICHIER_SORTIE, "w", encoding="utf-8") as f:
                f.write(code)

            meilleur = {
                "version": nouvelle_ver,
                "score": res["score"],
                "taux_apprentissage": res["taux_apprentissage"],
                "temperature": res["temperature"],
                "seuil_ennui": res["seuil_ennui"],
                "max_hypotheses": borne_ram,
            }
            with open(FICHIER_META, "w", encoding="utf-8") as f:
                json.dump(meilleur, f, indent=2)

            print(f"  -> PROMU EN '{FICHIER_SORTIE}' (v{nouvelle_ver:03d})")


if __name__ == "__main__":
    comparer_familiarite(graine=42)
    simuler_flux(nb_requetes=100000, fenetre=1000)
    forger_meilleure_version(tentatives=8)