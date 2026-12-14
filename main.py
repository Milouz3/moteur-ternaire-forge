"""main.py++ — Version 018 générée par raisonnement ternaire (1 / 0 / 1&0)
Score : 184.4 | Cycles : 12 | États : {'1_VALIDE': 4, '1&0_TRANCHE': 0, '0_ECARTE': 11}
"""

from forge import executer_session, JEU_VALIDATION, cible
from sandbox import Sandbox

PARAMETRES_ELUS = {
    "taux_apprentissage": 0.1802,
    "temperature": 0.452,
    "seuil_ennui": 3,
    "utiliser_familiarite": True,
}

ACQUIS_CANONIQUES = {'12:3:prog:4883c00248d1e048ffc04883c00548ffc04829d048ffc0c3': '4883c00248d1e048ffc04883c00548ffc04829d048ffc0c3', '12:3:prog:48ffc04829d04883c00548d1e04801d0c3': '48ffc04829d04883c00548d1e04801d0c3', '12:3:prog:4829d04801d04883c00248d1e048ffc04883c00548ffc04829d048ffc0c3': '4829d04801d04883c00248d1e048ffc04883c00548ffc04829d048ffc0c3', '12:3:prog:4829d04801d04883c00248d1e048ffc04883c00548ffc04829d048ffc04829d04801d0c3': '4829d04801d04883c00248d1e048ffc04883c00548ffc04829d048ffc04829d04801d0c3'}


def main():
    print("=== EXÉCUTION DE main.py++ (v018) ===")
    res = executer_session(**PARAMETRES_ELUS)
    print(f"Résultat : cycles={res['cycles']} | hex={res['hex']} | états={res['etats']} | économies={res.get('economie')}")
    if res["hex"]:
        for a, b in JEU_VALIDATION:
            _, out = Sandbox.executer(res["hex"], a, b)
            print(f"  f({a}, {b}) = {out} (attendu {cible(a, b)})")


if __name__ == "__main__":
    main()
