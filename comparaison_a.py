import random
import sys
from dataclasses import dataclass


@dataclass
class Stats:
    evaluations: int = 0
    etapes_totales: int = 0
    memoire_entrees: int = 0
    reussites: int = 0


# Exemple de "Situation A" : trouver une suite d'opérations (+2, +5, *2, -1)
# pour transformer un départ x vers une cible y en plusieurs essais/vagues.
OPS = {
    "+2": lambda v: v + 2,
    "+5": lambda v: v + 5,
    "x2": lambda v: v * 2,
    "-1": lambda v: v - 1,
}


def run_classique(cibles: list[tuple[int, int]], max_pas: int = 8, essais_par_cible: int = 25) -> Stats:
    stats = Stats()
    historique_complet = []  # garde tout, sans tri

    for depart, objectif in cibles:
        trouve = False
        for _ in range(essais_par_cible):
            val = depart
            seq = []
            for _ in range(max_pas):
                op_nom = random.choice(list(OPS.keys()))
                val = OPS[op_nom](val)
                seq.append(op_nom)
                stats.evaluations += 1
                stats.etapes_totales += 1
                historique_complet.append((depart, objectif, tuple(seq), val))

                if val == objectif:
                    trouve = True
                    break
            if trouve:
                break
        if trouve:
            stats.reussites += 1

    stats.memoire_entrees = len(historique_complet)
    return stats


def run_optimise(cibles: list[tuple[int, int]], max_pas: int = 8, essais_par_cible: int = 25) -> Stats:
    stats = Stats()
    raccourcis_valides: dict[tuple[int, int], tuple[str, ...]] = {}  # état 1 (familier)
    impasses_ecartees: set[tuple[int, int, str]] = set()              # état 0 (coupé)
    tranche_tampon: dict[tuple[int, int, str], int] = {}             # état 1&0 (patience)

    for depart, objectif in cibles:
        # 1. Déjà visité / raccourci familier (état 1) ?
        cle_route = (depart, objectif)
        if cle_route in raccourcis_valides:
            seq = raccourcis_valides[cle_route]
            val = depart
            # Familiarité : contrôle allégé (on vérifie l'arrivée, pas chaque pas)
            for op_nom in seq:
                val = OPS[op_nom](val)
                stats.etapes_totales += 1
            stats.evaluations += 1
            if val == objectif:
                stats.reussites += 1
                continue

        # 2. Sinon exploration avec distance, coupure (0) et suspension (1&0)
        trouve = False
        for _ in range(essais_par_cible):
            val = depart
            seq = []
            dist_avant = abs(objectif - val)

            for _ in range(max_pas):
                candidats = [
                    op for op in OPS.keys()
                    if (val, objectif, op) not in impasses_ecartees
                ]
                if not candidats:
                    break

                op_nom = random.choice(candidats)
                nouveau_val = OPS[op_nom](val)
                stats.evaluations += 1
                stats.etapes_totales += 1
                seq.append(op_nom)

                dist_apres = abs(objectif - nouveau_val)
                cle_tranche = (val, objectif, op_nom)

                # Si on s'éloigne fortement du but, on met en tranche (1&0) ou on coupe (0)
                if dist_apres > dist_avant + 15:
                    tranche_tampon[cle_tranche] = tranche_tampon.get(cle_tranche, 0) + 1
                    if tranche_tampon[cle_tranche] >= 2:
                        impasses_ecartees.add(cle_tranche)
                        tranche_tampon.pop(cle_tranche, None)
                    break

                val = nouveau_val
                dist_avant = dist_apres

                if val == objectif:
                    trouve = True
                    # Mémorise uniquement le raccourci utile (état 1)
                    if cle_route not in raccourcis_valides or len(seq) < len(raccourcis_valides[cle_route]):
                        raccourcis_valides[cle_route] = tuple(seq)
                    break
            if trouve:
                break

        if trouve:
            stats.reussites += 1

    # Mémoire compacte : uniquement raccourcis (1), impasses (0) et tampon limité (1&0)
    stats.memoire_entrees = (
        len(raccourcis_valides) + len(impasses_ecartees) + len(tranche_tampon)
    )
    return stats


if __name__ == "__main__":
    random.seed(42)
    # On répète certaines cibles pour simuler la familiarité / les retours sur un terrain connu
    cibles = [
        (1, 13), (2, 19), (1, 13), (3, 21), (2, 19),
        (4, 15), (1, 13), (5, 23), (3, 21), (4, 15),
    ]

    s_a = run_classique(cibles)
    random.seed(42)
    s_b = run_optimise(cibles)

    print("=== SITUATION A (Classique) ===")
    print(s_a)
    print("\n=== SITUATION A' (Optimisée 1 / 0 / 1&0) ===")
    print(s_b)