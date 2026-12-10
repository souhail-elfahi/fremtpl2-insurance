# Note tarifaire : responsabilité civile auto, portefeuille freMTPL2

Une page pour décider. Chaque chiffre vient d'un rapport du dossier `reports/`, cité entre crochets.
Primes pures par année d'exposition, hors chargements (frais, marge, taxes), dans l'unité monétaire de la source.

## 1. Le tarif recommandé : le GLM

**Prime pure = fréquence (GLM Poisson) x (coût (GLM Gamma) + charge de mutualisation).**

- **Fréquence :** âge du conducteur, âge du véhicule, BonusMalus, puissance, carburant, marque, région en tranches,
  plus log(densité). `Area` est retirée, redondante avec la densité [freq_glm].
- **Coût :** mêmes variables, montants écrêtés au p99 du train (16 257,92). L'excédent (32,4 % du montant brut)
  est réparti à parts égales : **748,90 ajoutés au coût de chaque sinistre** [sev_glm].
- **Relativités qui portent le tarif** (fréquence, référence = modalité la plus exposée) : BonusMalus > 100 : **5,215** ;
  76-100 : 2,245 ; véhicule neuf : **3,710** ; conducteurs de 26-35 ans : 0,715 [freq_glm].

Pourquoi le GLM et pas LightGBM : voir le point 4.

## 2. La fourchette : 167 ou 228

26,8 % des contrats sinistrés n'ont aucun montant. Selon l'hypothèse, la prime pure du portefeuille vaut [pure_premium] :

| Hypothèse | Prime pure | IC 95 % (bootstrap par profil) |
|---|---:|---:|
| A : sinistres sans montant à 0 (plancher) | 167,18 | 146,21 à 199,40 |
| B : ils coûtent comme les autres, à variables égales (non démontrée) | 228,23 | 199,56 à 272,29 |

Le manque n'est pas au hasard au sens strict : un logit le prédit avec une AUC de 0,833 [missing_logit].
**Décision :** tarifer sous B, afficher A comme plancher. L'écart entre les deux (61) est une incertitude
sur les données, pas un aléa statistique : aucun intervalle ne la couvre.

## 3. Trois segments à surveiller (test, hypothèse B) [lgbm]

| Segment | Exposition | Observée | GLM | Lecture |
|---|---:|---:|---:|---|
| Conducteurs 18-25 ans | 3 221,9 | 474,91 | 434,67 | probablement sous-tarifés ; seulement 29 sinistres au-dessus du seuil dans le train [sev_glm] |
| BonusMalus > 100 | 700,8 | 1 236,72 | 881,62 | sous-tarifés sur le test, sur 272 sinistres : la tranche est petite et l'écart n'est pas testé |
| Véhicules neufs | 3 325,8 | 628,86 | 776,44 | fourchette extrême : 225 sinistres chiffrés sur 1 002, observée 141,21 sous A |

Pour les véhicules neufs, la prime dépend presque entièrement de l'hypothèse sur les montants manquants :
c'est là qu'une vérification auprès de la gestion des sinistres rapporterait le plus.

## 4. Ce que LightGBM ajoute [lgbm]

- **Il classe mieux les risques :** Gini 0,323 (IC 0,246 à 0,393) contre 0,260 (0,177 à 0,334) pour le GLM ;
  l'écart (0,063, IC 0,012 à 0,118) dépasse le bruit, et se retrouve sur 5 autres découpages sur 5.
- **Il ne règle pas le niveau :** 233,92 prédits contre 205,20 observés (1,140), comme le GLM (1,144).
- **Il montre où le GLM est grossier :** à 18 ans, fréquence 1,43 fois la moyenne contre 1,04 pour le GLM ;
  à BonusMalus 100, 2,13 contre 1,64.
- **Pourquoi il ne devient pas le tarif :** pas de relativités à lire, à justifier ni à ajuster variable par variable,
  et des pics sur des valeurs peu exposées. Il reste un modèle de contrôle.

## 5. Décisions et limites

- **Décidé :** GLM comme structure ; hypothèse B pour le niveau, A comme plancher ; mutualisation de l'excédent au p99.
- **À faire :** affiner les tranches 18-25 et BonusMalus 76-100 dans le GLM, puis vérifier que l'écart de Gini se réduit
  (non testé) ; documenter l'origine des montants manquants, en priorité pour les véhicules neufs.
- **Niveau incertain :** le GLM surestime de 14,4 % sur le test [pure_premium], mais le rapport prédit / observé va de
  0,723 à 1,347 sur 20 découpages (médiane 1,048) [evaluate] : l'écart n'est pas établi.
- **Coût fragile :** 40,6 % des montants du train prennent l'une de 4 valeurs ; les intervalles du Gamma sont
  seulement indicatifs [sev_glm].
- **Hors champ :** chargements, inflation des sinistres, unité monétaire (non précisée par la source).

Sources : [freq_glm](freq_glm.md), [sev_glm](sev_glm.md), [pure_premium](pure_premium.md),
[missing_logit](missing_logit.md), [evaluate](evaluate.md), [lgbm](lgbm.md).
