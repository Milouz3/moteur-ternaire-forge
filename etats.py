from dataclasses import dataclass, field
from enum import Enum


class EtatLogique(str, Enum):
    VALIDE = "1"       # Acquis prouvé et actif
    ECARTE = "0"       # Piste invalidée
    TRANCHE = "1&0"    # État suspendu : ni vrai ni faux, en observation


@dataclass(slots=True)
class Hypothese:
    signature: str
    hex_code: str
    etat: EtatLogique = EtatLogique.TRANCHE
    confiance: float = 0.5          # 0.0 (vers 0) -> 0.5 (sur la tranche) -> 1.0 (vers 1)
    patience: int = 8               # Nombre de cycles d'observation avant décision forcée
    confirmations: int = 0
    echecs: int = 0
    cas_reussis: list[tuple[int, int]] = field(default_factory=list)

    def observer(self, a: int, b: int, reussi: bool, delta_confiance: float = 0.2):
        """Met à jour l'état sans trancher prématurément."""
        if reussi:
            self.confirmations += 1
            if (a, b) not in self.cas_reussis:
                self.cas_reussis.append((a, b))
            self.confiance = min(1.0, self.confiance + delta_confiance)
        else:
            self.echecs += 1
            self.confiance = max(0.0, self.confiance - (delta_confiance * 0.7))

        self.patience -= 1
        self._evaluer_bascule()

    def _evaluer_bascule(self):
        """Décide si la pièce reste sur la tranche ou tombe sur 1 ou 0."""
        if self.confiance >= 0.85 and len(self.cas_reussis) >= 2:
            self.etat = EtatLogique.VALIDE
        elif self.confiance <= 0.15 or (self.patience <= 0 and self.confiance < 0.6):
            self.etat = EtatLogique.ECARTE
        else:
            self.etat = EtatLogique.TRANCHE