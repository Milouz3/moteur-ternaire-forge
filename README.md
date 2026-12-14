# Moteur Ternaire & Forge Expérimentale

Projet expérimental en Python visant à étudier l'élagage d'espace de recherche par **logique ternaire** (`1_VALIDE`, `1&0_TRANCHE`, `0_ECARTE`), la maîtrise de l'empreinte mémoire via une **RAM bornée** (`max_hypotheses` avec éviction ciblée des impasses) et la réutilisation d'acquis via une **ROM JSON** (`rom_acquis.json`).

## Principes testés

- **État ternaire des hypothèses** :
  - `1_VALIDE` : séquences validées, réutilisables via des contrôles allégés sur les cas familiers.
  - `1&0_TRANCHE` : pistes en observation/progression, conservées temporairement avant décision.
  - `0_ECARTE` : impasses écartées tôt pour éviter de multiplier les évaluations coûteuses.
- **Séparation RAM / ROM** :
  - La ROM conserve des séquences validées associées à un contexte (`rom_acquis.json`) pour accélérer le démarrage.
  - La RAM borne le nombre d'hypothèses actives (`max_hypotheses`) et évince les impasses anciennes (`evictions_ram`), réduisant nettement la mémoire sous flux continu.
- **Boucle de forge (`forge.py`)** : teste des variations de paramètres d'apprentissage et génère des versions successives (`main.py++`) évaluées sur un jeu de validation.

###  À quoi ce projet peut servir concrètement

* **Expérimenter des stratégies de cache et d'éviction mémoire** : tester l'impact concret d'une borne RAM (`max_hypotheses`), d'une priorité de conservation (`1_VALIDE` vs `0_ECARTE`) ou d'une persistance ROM sur l'empreinte mémoire et le débit sous flux continu.
* **Prototyper des filtres d'exploration (*pruning*)** : étudier comment couper tôt des candidats peu prometteurs dans un espace de recherche coûteux à évaluer, avant d'investir dans un solveur ou une heuristique plus lourde.
* **Tester des transformations sur des données bornées** : adapter l'évaluateur à de petits problèmes déterministes ou de manipulation de buffers/octets (`bytearray`) pour observer la convergence et le coût des évaluations.
* **Servir de banc d'essai et de journal d'ingénierie** : conserver un historique clair d'itérations, de mesures (`tracemalloc`, cycles, économies) et de pièges de métriques (comme un compteur de succès qui ne reflète pas les contrôles allégés).
  
## Exécution

```powershell
& 'C:\Python314\python.exe' forge.py
& 'C:\Python314\python.exe' tracemalloc..py
