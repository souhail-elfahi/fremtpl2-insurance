# Évaluation : les écarts dépassent-ils le hasard ?

Fichier produit par `modeling/evaluate.py`. Découpage par profil tarifaire, comme `modeling/data.py`.
Découpage de référence : graine 42. Bootstraps : 1 000 tirages avec remise des profils, graine 42.
Fréquence sans `Area`, coût Gamma et mutualisation au p99 du train. Primes par année d'exposition.

## Recoupement avec les autres rapports

| Mesure (découpage de référence) | Ce script | Rapport | Source |
| --- | ---: | ---: | ---: |
| Prime prédite, au hasard | 234,80 | 234,80 | pure_premium.md |
| Prime observée, au hasard | 205,20 | 205,20 | pure_premium.md |
| Prime prédite, à 0 | 170,90 | 170,90 | pure_premium.md |
| Prime observée, à 0 | 150,64 | 150,64 | pure_premium.md |
| Gini, montants observés | 0,260 | 0,260 | pure_premium.md |
| Écart de calibration, sans `Area` | 0,045 | 0,045 | freq_glm.md |
| Écart de calibration, avec `Area` | 0,033 | 0,033 | freq_glm.md |

## 1. L'écart de niveau vient-il de l'échantillon de test ?

Intervalle à 95 % de la prime pure **observée** sur le test. La prime prédite est tenue fixe.

| Hypothèse | Observée | IC 95 % | Prédite | Prédite dans l'IC ? | Tirages au moins égaux à la prédite |
| --- | ---: | ---: | ---: | ---: | ---: |
| Au hasard | 205,20 | 180,83 à 233,14 | 234,80 | non | 1,6 % |
| À 0 | 150,64 | 132,27 à 171,42 | 170,90 | oui | 2,7 % |

Le résultat dépend de l'hypothèse : prédiction dans l'intervalle (à 0), hors de l'intervalle (au hasard). **Ce test ne tranche pas.**

## 2. Stabilité sur 20 découpages

Graines 1 à 20. À chaque fois : nouveau découpage, regroupements, références et seuil appris
sur le train, fréquence et coût réajustés. La médiane, le minimum et le maximum excluent la référence.

| Mesure | Référence | Médiane | Min | Max |
| --- | ---: | ---: | ---: | ---: |
| Prédit / observé, au hasard | 1,144 | 1,048 | 0,723 | 1,347 |
| Prédit / observé, à 0 | 1,135 | 1,041 | 0,718 | 1,364 |
| Gini, montants observés | 0,260 | 0,296 | 0,180 | 0,430 |
| Écart de calibration par décile | 0,045 | 0,037 | 0,016 | 0,072 |

- **Niveau, au hasard :** le modèle surestime dans 14 découpages sur 20 et sous-estime dans 6. Rapport médian 1,048 ; le découpage de référence (1,144) est égalé ou dépassé par 5 découpages sur 20.
- **Niveau, à 0 :** le modèle surestime dans 14 découpages sur 20 et sous-estime dans 6. Rapport médian 1,041 ; le découpage de référence (1,135) est égalé ou dépassé par 5 découpages sur 20.
- **Gini :** de 0,180 à 0,430 ; la valeur de référence (0,260) est égalée ou dépassée par 16 découpages sur 20.
- **Écart de calibration :** de 0,016 à 0,072 ; la valeur de référence (0,045) est égalée ou dépassée par 7 découpages sur 20.

Les découpages se recouvrent et utilisent le même portefeuille : ils ne sont pas indépendants, et l'étendue
n'est pas un intervalle de confiance.

### Détail

| Graine | Observée, au hasard | Prédite, au hasard | Prédit / observé, au hasard | Prédit / observé, à 0 | Gini, montants observés | Écart de calibration par décile |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 211,51 | 233,12 | 1,102 | 1,099 | 0,180 | 0,016 |
| 2 | 294,49 | 213,02 | 0,723 | 0,718 | 0,426 | 0,050 |
| 3 | 224,22 | 231,24 | 1,031 | 1,036 | 0,315 | 0,023 |
| 4 | 214,17 | 232,44 | 1,085 | 1,110 | 0,225 | 0,027 |
| 5 | 224,25 | 230,82 | 1,029 | 1,017 | 0,286 | 0,042 |
| 6 | 179,56 | 241,94 | 1,347 | 1,364 | 0,263 | 0,032 |
| 7 | 202,57 | 235,88 | 1,164 | 1,164 | 0,185 | 0,055 |
| 8 | 217,81 | 231,90 | 1,065 | 1,057 | 0,216 | 0,048 |
| 9 | 219,02 | 231,81 | 1,058 | 1,046 | 0,321 | 0,057 |
| 10 | 224,87 | 230,19 | 1,024 | 1,021 | 0,297 | 0,031 |
| 11 | 263,60 | 219,19 | 0,832 | 0,828 | 0,430 | 0,019 |
| 12 | 216,64 | 232,18 | 1,072 | 1,080 | 0,290 | 0,037 |
| 13 | 231,49 | 227,50 | 0,983 | 0,980 | 0,301 | 0,031 |
| 14 | 222,51 | 230,70 | 1,037 | 1,033 | 0,297 | 0,029 |
| 15 | 244,01 | 226,36 | 0,928 | 0,910 | 0,357 | 0,072 |
| 16 | 232,20 | 228,70 | 0,985 | 0,982 | 0,313 | 0,052 |
| 17 | 197,29 | 236,49 | 1,199 | 1,209 | 0,271 | 0,037 |
| 18 | 189,74 | 240,16 | 1,266 | 1,249 | 0,296 | 0,042 |
| 19 | 191,19 | 239,19 | 1,251 | 1,247 | 0,268 | 0,046 |
| 20 | 247,60 | 223,64 | 0,903 | 0,901 | 0,381 | 0,033 |

## 3. La calibration de la fréquence par décile

Écart moyen, sur les dix déciles du test, entre le rapport observé / prédit et 1. Déciles fixés sur le test
d'origine, modèles non réajustés, mêmes tirages pour les trois calculs.

### 3.1 Variabilité de l'écart

| Mesure | Valeur |
| --- | ---: |
| Écart observé, sans `Area` | 0,045 |
| IC 95 % bootstrap | 0,035 à 0,077 |
| Médiane des tirages | 0,054 |

Cet intervalle mesure la variabilité de l'écart. L'écart étant une moyenne de valeurs absolues, il n'est pas
nul même pour un modèle bien calibré : l'intervalle seul ne se compare pas à zéro.

### 3.2 Référence « modèle bien calibré »

Dans chaque tirage, chaque décile est recentré pour que son rapport observé / prédit vaille 1 en moyenne.

| Mesure | Valeur |
| --- | ---: |
| Écart médian de référence | 0,034 |
| Quantile 95 % de référence | 0,048 |
| Écart observé | 0,045 |
| Tirages de référence au moins égaux à l'écart observé | 11,7 % |

### 3.3 Avec ou sans `Area`

| Mesure | Valeur |
| --- | ---: |
| Écart avec `Area` | 0,033 |
| Écart sans `Area` | 0,045 |
| Différence (sans moins avec) | 0,012 |
| IC 95 % de la différence | -0,007 à 0,024 |
| Tirages où la différence est nulle ou négative | 11,5 % |

### Lecture

- **0,045 ne se distingue pas du hasard** au seuil de 5,0 % : 11,7 % des tirages de référence l'atteignent. Cela ne prouve pas que le modèle est bien calibré.
- **Retrait d'`Area` :** l'intervalle de la différence contient 0. Ce test **ne permet pas de dire** que le retrait dégrade (ou améliore) la calibration.

## Ce que ces tests ne couvrent pas

- Les bootstraps (tests 1 et 3) tiennent les modèles fixes : l'incertitude d'ajustement sur le train n'y est pas.
- Le rééchantillonnage suppose les profils indépendants et décrit mal les très grands sinistres, rares.
- Un test qui ne rejette pas ne démontre pas l'absence d'écart.
- Le seuil de 5,0 % est une convention, et plusieurs comparaisons sont faites sans correction.
