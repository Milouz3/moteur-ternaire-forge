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

## Exécution

```powershell
& 'C:\Python314\python.exe' forge.py
& 'C:\Python314\python.exe' tracemalloc..py