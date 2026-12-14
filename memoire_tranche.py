import json
import time
from etats import EtatLogique, Hypothese


class MemoireROM:
    """Stockage persistant des acquis validés (1_VALIDE), lu en début de run."""

    def __init__(self, chemin_fichier: str = "rom_acquis.json"):
        self.chemin_fichier = chemin_fichier
        self.entrees: dict[str, str] = {}

    def charger(self) -> dict[str, str]:
        try:
            with open(self.chemin_fichier, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.entrees = {str(k): str(v) for k, v in data.items()}
        except FileNotFoundError:
            self.entrees = {}
        return self.entrees

    def graver(self, acquis: dict[str, str]):
        """Fige les séquences validées en ROM (à appeler en fin de session / promotion)."""
        if not acquis:
            return
        self.entrees.update(acquis)
        with open(self.chemin_fichier, "w", encoding="utf-8") as f:
            json.dump(self.entrees, f, indent=2)

    def est_en_rom(self, sig: str) -> bool:
        return sig in self.entrees


class MemoireTranche:
    """Conserve les hypothèses 'sur la tranche' (1&0), promeut celles vers 1,
    et gère les raccourcis familiers à contrôle allégé ainsi que les coupures (0)."""

    def __init__(
        self,
        seuil_ennui: int = 5,
        seuil_familiarite: int = 3,
        max_hypotheses: int | None = 4096,
    ):
        self.hypotheses: dict[str, Hypothese] = {}
        self.derniere_empreinte = ""
        self.compteur_ennui = 0
        self.seuil_ennui = seuil_ennui
        self.seuil_familiarite = seuil_familiarite
        self.max_hypotheses = max_hypotheses
        self.evictions_ram = 0

        self.appels_sandbox_evites = 0
        self.controles_alleges = 0
        self.impasses_coupees = 0

    def bruit_cpu(self) -> int:
        return int((time.perf_counter_ns() ^ time.process_time_ns()) & 0xFFFFFFFF)

    def analyser_dynamique(self, empreinte: str) -> tuple[bool, bool]:
        """Détecte si le raisonnement tourne en rond (ennui) et injecte un jitter."""
        if empreinte == self.derniere_empreinte:
            self.compteur_ennui += 1
        else:
            self.compteur_ennui = max(0, self.compteur_ennui - 1)
        self.derniere_empreinte = empreinte

        ennui = self.compteur_ennui >= self.seuil_ennui
        impulsion_bruit = (self.bruit_cpu() & 0b11) == 0
        return impulsion_bruit, ennui

    @staticmethod
    def nettoyer_hex(hex_code: str) -> str:
        code = hex_code.lower().strip()
        paires_nulles = ["48ffc048ffc8", "48ffc848ffc0", "4831d04831d0"]
        modifie = True
        while modifie:
            modifie = False
            for motif in paires_nulles:
                if motif in code:
                    code = code.replace(motif, "")
                    modifie = True
        return code

    @staticmethod
    def decouper_opcodes(hex_code: str) -> list[str]:
        code = hex_code.lower().strip()
        ops = []
        i = 0
        while i < len(code):
            if code[i : i + 2] == "c3":
                ops.append("c3")
                i += 2
            elif code[i : i + 6] == "4883c0" and i + 8 <= len(code):
                ops.append(code[i : i + 8])
                i += 8
            elif code[i : i + 2] == "48" and i + 6 <= len(code):
                ops.append(code[i : i + 6])
                i += 6
            else:
                ops.append(code[i : i + 2])
                i += 2
        return ops

    def charger_depuis_rom(self, rom: MemoireROM):
        """Pré-remplit les états 1_VALIDE connus depuis la ROM."""
        for sig, hex_code in rom.charger().items():
            if sig not in self.hypotheses:
                hyp = Hypothese(
                    signature=sig,
                    hex_code=self.nettoyer_hex(hex_code),
                    etat=EtatLogique.VALIDE,
                    confiance=1.0,
                )
                hyp.confirmations = max(getattr(hyp, "confirmations", 0), self.seuil_familiarite)
                self.hypotheses[sig] = hyp

    def _evincer_si_plein(self):
        """Plafonne la RAM en supprimant d'abord les pistes 0_ECARTE les plus anciennes."""
        if self.max_hypotheses is None or self.max_hypotheses <= 0:
            return
        if len(self.hypotheses) <= self.max_hypotheses:
            return

        surplus = len(self.hypotheses) - self.max_hypotheses
        cles_ecartees = [
            sig for sig, hyp in self.hypotheses.items() if hyp.etat == EtatLogique.ECARTE
        ]
        for sig in cles_ecartees[:surplus]:
            del self.hypotheses[sig]
            self.evictions_ram += 1
            surplus -= 1

        if surplus > 0:
            cles_tranche = [
                sig for sig, hyp in self.hypotheses.items() if hyp.etat == EtatLogique.TRANCHE
            ]
            for sig in cles_tranche[:surplus]:
                del self.hypotheses[sig]
                self.evictions_ram += 1
                surplus -= 1

    def est_ecarte(self, signature: str) -> bool:
        hyp = self.hypotheses.get(signature)
        return hyp is not None and hyp.etat == EtatLogique.ECARTE

    def est_familier(self, signature: str) -> bool:
        """Retourne True si l'hypothèse est validée (1) et assez familière pour un contrôle allégé."""
        hyp = self.hypotheses.get(signature)
        if hyp is None or hyp.etat != EtatLogique.VALIDE:
            return False
        return hyp.confirmations >= self.seuil_familiarite and len(hyp.cas_reussis) >= 2

    def soumettre_observation(
        self,
        signature: str,
        hex_code: str,
        a: int,
        b: int,
        est_exact_sur_cas: bool,
    ) -> Hypothese:
        """Place une piste sur la tranche (1&0) ou met à jour son équilibre."""
        code_propre = self.nettoyer_hex(hex_code)
        if signature not in self.hypotheses:
            self.hypotheses[signature] = Hypothese(
                signature=signature,
                hex_code=code_propre,
                etat=EtatLogique.TRANCHE,
                confiance=0.55 if est_exact_sur_cas else 0.45,
            )
            self._evincer_si_plein()

        hyp = self.hypotheses[signature]
        if len(code_propre) < len(hyp.hex_code) and est_exact_sur_cas:
            hyp.hex_code = code_propre

        hyp.observer(a, b, reussi=est_exact_sur_cas)
        return hyp

    def pistes_sur_la_tranche(self) -> list[Hypothese]:
        """Retourne les hypothèses encore en suspension (1&0), triées par confiance."""
        en_attente = [
            h for h in self.hypotheses.values() if h.etat == EtatLogique.TRANCHE
        ]
        return sorted(en_attente, key=lambda h: h.confiance, reverse=True)

    def acquis_valides(self) -> dict[str, str]:
        """Retourne uniquement les hypothèses tombées du côté 1 (VALIDE)."""
        return {
            h.signature: h.hex_code
            for h in self.hypotheses.values()
            if h.etat == EtatLogique.VALIDE
        }

    def resume_etats(self) -> dict[str, int]:
        return {
            "1_VALIDE": sum(1 for h in self.hypotheses.values() if h.etat == EtatLogique.VALIDE),
            "1&0_TRANCHE": sum(1 for h in self.hypotheses.values() if h.etat == EtatLogique.TRANCHE),
            "0_ECARTE": sum(1 for h in self.hypotheses.values() if h.etat == EtatLogique.ECARTE),
        }

    def stats_economie(self) -> dict[str, int]:
        return {
            "sandbox_evites": self.appels_sandbox_evites,
            "controles_alleges": self.controles_alleges,
            "impasses_coupees": self.impasses_coupees,
            "evictions_ram": self.evictions_ram,
        }