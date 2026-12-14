import numpy as np
from memoire_tranche import MemoireTranche
from sandbox import Sandbox


class MoteurTernaire:
    def __init__(
        self,
        memoire: MemoireTranche,
        taux_apprentissage: float = 0.14,
        temperature: float = 1.0,
        utiliser_familiarite: bool = True,
    ):
        self.memoire = memoire
        self.taux_apprentissage = taux_apprentissage
        self.temperature = temperature
        self.utiliser_familiarite = utiliser_familiarite

        self.vocabulaire_base = {
            "SHL_1": "48d1e0",    # rax = rax * 2
            "ADD_B": "4801d0",    # rax = rax + rdx
            "SUB_B": "4829d0",    # rax = rax - rdx
            "ADD_1": "48ffc0",    # rax = rax + 1
            "ADD_2": "4883c002",  # rax = rax + 2
            "ADD_5": "4883c005",  # rax = rax + 5
            "RET": "c3",
        }
        self.vocabulaire = dict(self.vocabulaire_base)
        self._reconstruire_matrice()
        self.dernier_chemin: list[int] = []

    def _reconstruire_matrice(self, anciens_poids: dict[tuple[str, str], float] | None = None):
        self.labels = list(self.vocabulaire.keys())
        self.n = len(self.labels)
        self.hex_to_idx = {v.lower(): i for i, v in enumerate(self.vocabulaire.values())}
        self.poids = np.ones((self.n, self.n), dtype=np.float64)

        idx_ret = self.labels.index("RET")
        self.poids[:, idx_ret] = 0.08

        if anciens_poids:
            for (src_lbl, dst_lbl), val in anciens_poids.items():
                if src_lbl in self.labels and dst_lbl in self.labels:
                    self.poids[self.labels.index(src_lbl), self.labels.index(dst_lbl)] = val

        if self.utiliser_familiarite:
            for i, lbl in enumerate(self.labels):
                if lbl.startswith("CANON_"):
                    self.poids[:, i] = np.maximum(self.poids[:, i], 1.35)

    def synchroniser_acquis(self):
        """Intègre les hypothèses passées à l'état 1 (VALIDE) comme nouvelles briques CANON_x."""
        anciens = {}
        for i, src in enumerate(self.labels):
            for j, dst in enumerate(self.labels):
                anciens[(src, dst)] = float(self.poids[i, j])

        nouveau_vocab = dict(self.vocabulaire_base)
        for idx, (_, hex_code) in enumerate(self.memoire.acquis_valides().items()):
            corps = hex_code[:-2] if hex_code.endswith("c3") else hex_code
            if corps and corps not in nouveau_vocab.values():
                nouveau_vocab[f"CANON_{idx}"] = corps

        if nouveau_vocab != self.vocabulaire:
            self.vocabulaire = nouveau_vocab
            self._reconstruire_matrice(anciens)

    def _softmax(self, x: np.ndarray, temp: float) -> np.ndarray:
        t = max(0.05, temp)
        z = (x - np.max(x)) / t
        e = np.exp(z)
        return e / e.sum()

    def renforcer_sequence(self, hex_code: str, delta: float):
        ops = self.memoire.decouper_opcodes(hex_code)
        for k in range(len(ops) - 1):
            i = self.hex_to_idx.get(ops[k])
            j = self.hex_to_idx.get(ops[k + 1])
            if i is not None and j is not None:
                self.poids[i, j] = max(0.01, self.poids[i, j] + delta)

    def generer_candidat(self, signal_precedent: float, bruit: bool, ennui: bool) -> str:
        if self.dernier_chemin:
            ajustement = self.taux_apprentissage * (signal_precedent - (0.5 if ennui else 0.0))
            for k in range(len(self.dernier_chemin) - 1):
                de = self.dernier_chemin[k]
                vers = self.dernier_chemin[k + 1]
                if de < self.n and vers < self.n:
                    self.poids[de, vers] = max(0.01, self.poids[de, vers] + ajustement)

        pistes_tranche = self.memoire.pistes_sur_la_tranche()
        if ennui and pistes_tranche and np.random.rand() < 0.45:
            base_hex = pistes_tranche[0].hex_code
            if base_hex.endswith("c3"):
                base_hex = base_hex[:-2]
            choix_extra = np.random.choice([k for k in self.labels if k != "RET"])
            self.dernier_chemin = []
            return base_hex + self.vocabulaire[choix_extra] + "c3"

        self.dernier_chemin = []
        idx_ret = self.labels.index("RET")
        candidats_depart = [i for i in range(self.n) if i != idx_ret]
        actuel = int(np.random.choice(candidats_depart))
        self.dernier_chemin.append(actuel)
        bytecode = self.vocabulaire[self.labels[actuel]]

        temp_eff = self.temperature * (1.5 if (ennui or bruit) else 1.0)
        for _ in range(6):
            probs = self._softmax(self.poids[actuel], temp_eff)
            suivant = int(np.random.choice(self.n, p=probs))
            self.dernier_chemin.append(suivant)
            bytecode += self.vocabulaire[self.labels[suivant]]
            if suivant == idx_ret:
                break
            actuel = suivant

        if self.dernier_chemin[-1] != idx_ret:
            bytecode += "c3"
            self.dernier_chemin.append(idx_ret)

        return bytecode

    @staticmethod
    def _empreinte_cible(jeu_test: list[tuple[int, int]], fn_cible) -> str:
        """Identifie le contexte cible sans dépendre du nom de fonction."""
        if not jeu_test:
            return "vide"
        a0, b0 = jeu_test[0]
        a1, b1 = jeu_test[-1]
        return f"{fn_cible(a0, b0)}:{fn_cible(a1, b1)}"

    def evaluer(
        self,
        hex_code: str,
        jeu_test: list[tuple[int, int]],
        fn_cible,
        distance_estimee: float | None = None,
    ) -> tuple[float, int]:
        """Évalue le candidat avec signature liée à la cible, familiarité (contrôle allégé
        sur 1_VALIDE) et coupure rapide sur 0_ECARTE."""
        ctx = self._empreinte_cible(jeu_test, fn_cible)
        sig = f"{ctx}:prog:{self.memoire.nettoyer_hex(hex_code)}"
        bonus_dist = -(0.01 * distance_estimee) if distance_estimee is not None else 0.0

        if self.utiliser_familiarite:
            if self.memoire.est_ecarte(sig):
                self.memoire.impasses_coupees += 1
                self.memoire.appels_sandbox_evites += len(jeu_test)
                return -999.0 + bonus_dist, 0

            if jeu_test and self.memoire.est_familier(sig):
                a0, b0 = jeu_test[0]
                attendu0 = fn_cible(a0, b0)
                ok0, obtenu0 = Sandbox.executer(hex_code, a0, b0)
                if ok0 and obtenu0 == attendu0:
                    self.memoire.controles_alleges += 1
                    self.memoire.appels_sandbox_evites += max(0, len(jeu_test) - 1)
                    self.memoire.soumettre_observation(sig, hex_code, a0, b0, est_exact_sur_cas=True)
                    # On ne prétend pas tous les cas validés sans les avoir exécutés
                    cas_estimes = 1 if len(jeu_test) > 1 else 1
                    return (cas_estimes * 0.5) + bonus_dist, cas_estimes

        erreur = 0
        cas_valides = 0

        for a, b in jeu_test:
            attendu = fn_cible(a, b)
            ok, obtenu = Sandbox.executer(hex_code, a, b)
            if not ok or obtenu is None:
                return -9999.0, 0

            exact = (obtenu == attendu)
            if exact:
                cas_valides += 1
            erreur += abs(attendu - obtenu)

            self.memoire.soumettre_observation(sig, hex_code, a, b, est_exact_sur_cas=exact)

        fitness = -float(erreur) + (cas_valides * 0.5) + bonus_dist
        return fitness, cas_valides