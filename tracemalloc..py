import random
import tracemalloc
import numpy as np
from memoire_tranche import MemoireROM, MemoireTranche
from moteur import MoteurTernaire


def benchmark_borne_ram(max_hypotheses: int | None, nb_requetes: int = 5000, graine: int = 42):
    random.seed(graine)
    np.random.seed(graine)

    tracemalloc.start()

    memoire = MemoireTranche(
        seuil_ennui=3,
        max_hypotheses=max_hypotheses,
    )
    memoire.charger_depuis_rom(MemoireROM("rom_acquis.json"))
    moteur = MoteurTernaire(
        memoire=memoire,
        taux_apprentissage=0.1477,
        temperature=0.6647,
        utiliser_familiarite=True,
    )

    pool_cibles = [
        lambda a, b: (2 * a) - b + 12,
        lambda a, b: a + (2 * b) + 3,
        lambda a, b: (3 * a) - b + 5,
    ]
    entrees = [(0, 0), (2, 3), (5, 1), (10, 4), (1, 8), (-2, 5)]
    connus = [
        "48d1e04829d04883c0054883c0054883c002c3",
        "48ffc048d1e04801d04883c005c3",
        "48d1e04801d048ffc04829d04801d04883c00548ffc0c3",
    ]

    signal = 0.0
    for req in range(1, nb_requetes + 1):
        fn = pool_cibles[req % len(pool_cibles)]
        if req % 10 < 7:
            cand = connus[req % len(connus)]
        else:
            bruit, ennui = memoire.analyser_dynamique(str(moteur.dernier_chemin))
            cand = moteur.generer_candidat(signal_precedent=signal, bruit=bruit, ennui=ennui)

        _, cas_ok = moteur.evaluer(cand, entrees, fn)
        signal = 1.5 if cas_ok == len(entrees) else (0.3 if cas_ok > 0 else -0.25)

    courant, pic = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"=== max_hypotheses={max_hypotheses} ===")
    print(f"  RAM courante : {courant / (1024 * 1024):.3f} Mo | Pic : {pic / (1024 * 1024):.3f} Mo")
    print(f"  États final  : {memoire.resume_etats()}")
    print(f"  Économies    : {memoire.stats_economie()}")


if __name__ == "__main__":
    benchmark_borne_ram(max_hypotheses=None)
    benchmark_borne_ram(max_hypotheses=250)