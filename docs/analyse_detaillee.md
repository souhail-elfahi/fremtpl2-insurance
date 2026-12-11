[← Retour au README](../README.md)

<img src="../assets/constat.svg" width="100%" alt="Constat de sinistre, portefeuille freMTPL2. Contrats : 678 013. Années d'exposition : 358 360. Sinistres déclarés : 36 102. Fréquence : 0,1007. Montant : case vide, vide pour 26,8 % des contrats sinistrés. Prime pure : 167 ou 228, selon ce qu'on suppose de ce vide.">

> 26,8 % des contrats sinistrés n'ont aucun montant enregistré. Selon ce qu'on suppose de ce silence, la prime pure vaut 167 ou 228. Ce dépôt documente cet écart sans le cacher.

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-1F4E9C?logo=python&logoColor=white">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-1F4E9C?logo=duckdb&logoColor=white">
  <img alt="dbt" src="https://img.shields.io/badge/dbt-1F4E9C">
  <img alt="SQL" src="https://img.shields.io/badge/SQL-1F4E9C">
  <img alt="LightGBM" src="https://img.shields.io/badge/LightGBM-1F4E9C">
  <a href="https://github.com/souhail-elfahi/fremtpl2-insurance/actions/workflows/ci.yml"><img alt="CI GitHub Actions" src="https://github.com/souhail-elfahi/fremtpl2-insurance/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="tests : 14, dont 12 réussis et 2 avertissements documentés" src="https://img.shields.io/badge/tests-14%2C%20dont%2012%20r%C3%A9ussis%20et%202%20avertissements%20document%C3%A9s-1C1C1C">
</p>

La **prime pure** est le coût attendu des sinistres par année d'exposition : fréquence × coût moyen. Note : montants dans l'unité monétaire de la source (non précisée par OpenML).

## Le devenir des 36 102 sinistres

<img src="../assets/devenir.svg" width="100%" alt="Sur 36 102 sinistres déclarés, 9 658 sont sans montant et 26 444 avec montant. Parmi ces derniers, 263 sont au-dessus du p99 et 26 181 sous le seuil.">

| Sinistres | Nombre |
|---|---:|
| Déclarés | **36 102** |
| ↳ sans montant | 9 658 |
| ↳ avec montant | 26 444 |
| &emsp;↳ écrêtés au p99 (plafonnés, pas supprimés) | 263 |
| &emsp;↳ sous le seuil | 26 181 |

## Le procès des hypothèses

Que valent les 9 658 sinistres sans montant ? Les données ne le disent pas.

Constat : la part de sinistres chiffrés va de 22,7 % (véhicules neufs) à 93,6 % (BonusMalus > 100) selon le segment ; le manque n'est pas indépendant du segment. Un [logit](../reports/missing_logit.md) sur les contrats sinistrés du train rejette un manque complètement au hasard (MCAR), avec une AUC de 0,833 sur le test ; MAR et MNAR restent indiscernables. En le supposant au hasard à l'intérieur de chaque segment (une variable à la fois), la prime pure reste entre 224,7 et 230,3 ; cela ne dit rien du coût des sinistres manquants.

<details>
<summary><strong>Hypothèse A : les montants manquants valent 0 → 167</strong></summary>

- Les sinistres sans montant comptent dans la fréquence, mais leur coût est fixé à 0.
- Calcul : montants observés ÷ années d'exposition de tout le portefeuille.
- Sur ce périmètre, c'est un plancher : un montant ne peut pas être négatif.

**Test logit :** MCAR est rejeté (AUC 0,833 sur le test). Cela n'établit pas que les sinistres manquants coûtent 0 : MAR et MNAR restent indiscernables.

</details>

<details>
<summary><strong>Hypothèse B : ils ressemblent aux montants observés → 228 (non démontrée)</strong></summary>

- Chaque sinistre sans montant est supposé coûter en moyenne autant qu'un sinistre avec montant.
- Calcul : fréquence × coût moyen observé.
- Ce n'est pas un plafond : des sinistres manquants plus coûteux donneraient davantage.

**Test logit :** MCAR est rejeté (AUC 0,833 sur le test), le manque ne peut donc pas être tenu pour complètement au hasard. Cela n'établit pas ce que coûtent les sinistres manquants : MAR et MNAR restent indiscernables.

</details>

## La chaîne de traitement

```mermaid
flowchart TD
    A[OpenML] --> B[ingest.py]
    B --> C[(DuckDB)]
    C -. audit en lecture seule .-> D[checks.py]
    C --> E[dbt staging]
    E --> F[mart_policy_claims]
    F --> H[mart_segments]
    F --> G[indicateurs.sql]
    H --> G
```

## Le poids des gros sinistres

<img src="../assets/capping.svg" alt="Moyenne observée 2 265,51 ; moyenne écrêtée 1 572,58 ; médiane 1 172. L'écrêtement au p99 touche 263 sinistres et retire 30,6 % du montant." width="100%">

Dans les indicateurs dbt, le seuil (16 793,70) est **provisoire** et l'excédent n'est pas redistribué : la fourchette de prime pure utilise les montants bruts. La modélisation calcule son propre seuil sur le train (16 257,92) et ajoute 748,90 au coût de chaque sinistre, ce qui [mutualise l'excédent](../reports/sev_glm.md) au prorata des sinistres.

## L'âge du conducteur

![Fréquence des sinistres par tranche d'âge du conducteur, avec la moyenne du portefeuille en pointillé et l'exposition sous chaque barre](../reports/frequency_by_driver_age.png)

La fréquence des 18-25 ans (0,175) dépasse nettement celle des autres tranches (de 0,095 à 0,099) : ce constat descriptif n'isole pas l'effet de l'âge.

## Le modèle de prime

Prime modélisée = fréquence (GLM Poisson) × (coût (GLM Gamma) + charge de mutualisation). Les valeurs ci-dessous sont des montants **par année d'exposition, sur le test**, sous l'hypothèse « manquants au hasard ». Le 228 du haut de page porte, lui, sur le portefeuille entier.

`Area` découpe `Density` en 6 classes : sur le train, sa corrélation avec log(Density) est de 0,971 (classes codées dans l'ordre), et le VIF de log(Density) passe de 19,95 avec `Area` à 1,43 sans elle. `Area` est donc retirée des GLM de fréquence et de coût ; le logit des montants manquants la conserve.

- **Niveau moyen surestimé de 14 % :** 234,80 prédits contre 205,20 observés. Le niveau observé sur le train (234,00) est proche du prédit : l'écart avec le test pourrait venir en partie de l'échantillon. C'est une piste, pas une démonstration.
- **18-25 ans probablement sous-estimés :** 434,67 prédits contre 474,91 observés, avec seulement 29 sinistres de cette tranche au-dessus du seuil (dans le train).
- **Modèle de coût fragile :** 40,6 % des montants du train prennent l'une de 4 valeurs ; les intervalles du Gamma sont seulement indicatifs.

<img src="../reports/lorenz.png" width="600" alt="Courbes de Lorenz sur le test : part cumulée des montants selon la part cumulée de l'exposition, contrats rangés par prime modélisée croissante. Les trois courbes restent sous la diagonale, à moins de 0,001 près ; Gini de 0,260 sur les montants observés.">

*Lecture : la diagonale correspond à une prime unique ; plus la courbe s'en écarte vers le bas, mieux le modèle classe les risques (les trois courbes restent sous la diagonale, à moins de 0,001 près).*<br>
*Gini sur les montants observés (manquants à 0), sur le test du découpage de référence : 0,260, IC 95 % de 0,177 à 0,334 ; médiane sur 20 autres découpages : 0,296.*

Rapports : [fréquence](../reports/freq_glm.md), [coût et mutualisation](../reports/sev_glm.md), [prime pure](../reports/pure_premium.md), [évaluation](../reports/evaluate.md), [GLM ou LightGBM](../reports/lgbm.md).

## GLM ou LightGBM ?

Deux LightGBM sur le même train / test : (a) Tweedie sur la prime par année d'exposition, (b) Poisson sur la fréquence, multipliée par le même coût Gamma que le GLM. Même hypothèse « au hasard » pour les montants manquants, réglage léger sur une validation prise dans le train.

<img src="../reports/lorenz_glm_lgbm.png" width="600" alt="Courbes de Lorenz sur le test pour le GLM (Gini 0,260), LightGBM Tweedie (0,309) et LightGBM Poisson x Gamma (0,323). Les deux courbes LightGBM passent sous celle du GLM sur la plus grande partie de l'exposition.">

| Sur le test | GLM | LightGBM (a) | LightGBM (b) |
|---|---:|---:|---:|
| Gini, montants observés (IC 95 %) | 0,260 (0,177 à 0,334) | 0,309 (0,223 à 0,387) | 0,323 (0,246 à 0,393) |
| Déviance Tweedie (p = 1,5) | 90,19 | 87,87 | 87,49 |
| Prédit / observé | 1,144 | 1,093 | 1,140 |

- **Verdict :** la variante (b) classe mieux que le GLM au-delà du bruit (écart de Gini 0,063, IC 0,012 à 0,118), et sur 5 autres découpages sur 5. Elle ne corrige pas le niveau.
- **Le GLM reste le tarif :** ses relativités se lisent et s'ajustent variable par variable. LightGBM sert de contrôle : il montre que les tranches 18-25 et BonusMalus 76-100 du GLM sont trop grossières.

Détail : [rapport LightGBM](../reports/lgbm.md). Synthèse pour décider : [note tarifaire](../reports/note_tarifaire.md).

## Limites

- **Niveau :** sur 20 autres découpages, le rapport prédit / observé (au hasard) va de 0,723 à 1,347, médiane 1,048 ; celui de référence (1,144) est égalé ou dépassé 5 fois. Un léger biais positif n'est pas exclu (surestimation dans 14 découpages sur 20). Sur le découpage de référence, à modèle fixé, la prime prédite au hasard (234,80) sort de l'intervalle à 95 % de la prime observée (180,83 à 233,14), mais pas celle à 0 : les tests ne tranchent pas.
- **Classement :** le Gini sur les montants observés dépend fortement du découpage : de 0,180 à 0,430 sur 20 découpages, médiane 0,296.
- **Calibration :** l'écart de fréquence par décile (0,045) ne se distingue pas du hasard au seuil de 5,0 % (11,7 % des tirages de référence l'atteignent), ce qui ne prouve pas une bonne calibration.

## Reproduire

Dans PowerShell, depuis la racine du projet. Le chargement des données demande un accès à internet.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe ingest.py
.venv\Scripts\python.exe checks.py
.venv\Scripts\dbt.exe run
.venv\Scripts\dbt.exe test
.venv\Scripts\dbt.exe show --select indicateurs --limit 50 --output json
.venv\Scripts\python.exe reports\plot_frequency.py
.venv\Scripts\python.exe modeling\freq_glm.py
.venv\Scripts\python.exe modeling\sev_glm.py
.venv\Scripts\python.exe modeling\pure_premium.py
.venv\Scripts\python.exe modeling\missing_logit.py
.venv\Scripts\python.exe modeling\evaluate.py
.venv\Scripts\python.exe modeling\lgbm.py
.venv\Scripts\python.exe powerbi\export.py
```

Les chiffres de cette page viennent de [`checks.py`](../checks.py), des tests dbt, de [`analyses/indicateurs.sql`](../analyses/indicateurs.sql) et, pour la modélisation, des rapports du dossier [`reports/`](../reports).

## Feuille de route

- [x] Ingestion
- [x] Audit qualité
- [x] Transformations dbt
- [x] 14 tests de qualité des données
- [x] Test de l'hypothèse de manque (logit)
- [x] Mutualisation de l'excédent d'écrêtement
- [x] GLM Poisson (fréquence)
- [ ] GLM Gamma (coût) : ajusté, intervalles seulement indicatifs à cause des montants forfaitaires
- [x] LightGBM face au GLM (Tweedie et Poisson)
- [x] Intégration continue (GitHub Actions : ingestion, dbt run, dbt test)
- [x] Note tarifaire d'une page
- [ ] Power BI : rapport en 4 pages construit (voir le [README](../README.md))

## Registre de décisions

<details>
<summary><strong>Sinistres orphelins</strong></summary>

- **Constat :** 6 polices absentes des contrats, soit 195 sinistres et 1,3 % des montants.
- **Décision :** conservés dans le staging, absents du mart.
- **Impact :** exclus de la fréquence et de la prime pure, mais inclus dans le calcul du seuil p99.
- **Fichiers :** [mart](../models/marts/mart_policy_claims.sql) et [test `relationships`](../models/staging/_staging.yml)

</details>

<details>
<summary><strong>Expositions supérieures à 1</strong></summary>

- **Constat :** 1 224 contrats.
- **Décision :** contrats conservés ; valeur brute (`exposure`), valeur plafonnée à 1 (`exposure_capped`) et signalement (`exposure_flag`).
- **Impact :** la fréquence et la prime pure utilisent la valeur plafonnée.
- **Fichier :** [`stg_policies.sql`](../models/staging/stg_policies.sql)

</details>

<details>
<summary><strong>Montants NULL ou 0</strong></summary>

- **Constat :** 9 116 contrats sinistrés sur 34 060 n'ont aucun montant. Avec un sinistre sans montant sur un autre contrat, cela fait 9 658 sinistres sur 36 102.
- **Décision :** montant `NULL` (inconnu) pour ces 9 116 contrats, 0 pour les contrats sans sinistre.
- **Impact :** un coût inconnu n'est pas confondu avec un coût nul.
- **Fichiers :** [mart](../models/marts/mart_policy_claims.sql) et [test](../tests/assert_total_amount_null_ssi_sinistre_sans_montant.sql)

</details>

<details>
<summary><strong>Seuil p99 provisoire</strong></summary>

- **Constat :** quelques gros sinistres pèsent lourd dans la moyenne.
- **Décision :** écrêtement sinistre par sinistre au p99 (16 793,70), calculé sur les 26 639 lignes de sinistres, orphelines comprises.
- **Impact :** dans les indicateurs dbt, seuil recalculé à chaque `dbt run`, à justifier, et excédent non redistribué. La modélisation mutualise l'excédent du train.
- **Fichiers :** [mart](../models/marts/mart_policy_claims.sql) et [modèle de coût](../modeling/sev_glm.py)

</details>

<details>
<summary><strong>Avertissements dbt</strong></summary>

- **Constat :** 12 tests réussissent et 2 émettent un avertissement : 195 sinistres sans contrat (6 polices), et 1 contrat dont `ClaimNb` diffère du nombre de montants.
- **Décision :** les documenter sans bloquer la chaîne.
- **Impact :** un nombre différent de celui indiqué ici doit être examiné.
- **Fichiers :** [test `relationships`](../models/staging/_staging.yml) et [test `ClaimNb`](../tests/assert_claimnb_matches_amount_lines.sql)

</details>

<details>
<summary><strong>Unité monétaire</strong></summary>

- **Constat :** les descriptions OpenML ne précisent pas la monnaie.
- **Décision :** aucun symbole ; montants dans l'unité monétaire de la source.
- **Impact :** les montants ne doivent pas être convertis ni comparés à une autre monnaie sans vérification.
- **Fichier :** [`indicateurs.sql`](../analyses/indicateurs.sql)

</details>
