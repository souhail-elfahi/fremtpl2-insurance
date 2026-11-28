# Prime pure

Fichier produit par `modeling/pure_premium.py`. Montants dans l'unité monétaire de la source.

## Unité et bases de calcul

**Toutes les primes de ce rapport sont des montants par année d'exposition**, et non par contrat : un total de montants
rapporté à un total d'années (`exposure_capped`). Les montants sont bruts (non écrêtés) et excluent les sinistres orphelins.

- **Observée, à 0** = montants / années d'exposition.
- **Observée, au hasard** = (sinistres déclarés / années) x (montants / sinistres chiffrés).

La même formule donne des valeurs différentes selon la **base**, c'est-à-dire la population sur laquelle elle est calculée :

| Base | Contrats | Années d'exposition | Observée, à 0 | Observée, au hasard |
| --- | ---: | ---: | ---: | ---: |
| Train | 542 388 | 286 746,5 | 171,31 | 234,00 |
| Test | 135 625 | 71 613,6 | 150,64 | 205,20 |
| Portefeuille (train + test) | 678 013 | 358 360,1 | 167,18 | 228,23 |

Le test (150,64 et 205,20) sert à évaluer le modèle, ajusté sur le train. Le portefeuille
(167,18 et 228,23) est l'estimation d'ensemble, celle de l'intervalle de confiance.

## Modèle

Prime modélisée de chaque contrat, par année d'exposition : **fréquence GLM x (coût Gamma + charge de mutualisation)**.
Le coût attendu sur la période d'un contrat est cette prime multipliée par son exposition.
Modèle principal : seuil p99 (16 257,92, calculé sur le train), charge 748,90 par sinistre.

- **Au hasard :** fréquence ajustée sur tous les sinistres déclarés. Le manque est supposé au hasard à variables égales.
- **À 0 :** fréquence ajustée sur les seuls sinistres chiffrés.

## Niveau moyen (base : test, par année d'exposition)

Moyenne des primes modélisées, pondérée par l'exposition, face à la prime observée.

| Hypothèse | Modélisée | Observée | Écart du modèle |
| --- | ---: | ---: | ---: |
| Manquants à 0 | 170,90 | 150,64 | 13,5 % |
| Manquants au hasard | 234,80 | 205,20 | 14,4 % |

## Courbes de Lorenz et indice de Gini (base : test, indice sans unité)

![Lorenz](lorenz.png)

| Montants évalués | Gini | IC 95 % (bootstrap par profil) | Dépassement maximal de la diagonale |
| --- | ---: | ---: | ---: |
| Montants observés (manquants à 0) | 0,260 | 0,177 à 0,334 | 0,00070 |
| Manquants imputés au coût moyen (au hasard) | 0,287 | 0,221 à 0,342 | 0,00002 |
| Montants écrêtés au p99 (manquants à 0) | 0,283 | 0,256 à 0,308 | 0,00033 |

Dépassement maximal : plus grand écart de la courbe au-dessus de la diagonale, en part cumulée des montants.

## Calibration par décile de prime prédite (base : test)

Primes par année d'exposition. « Exposition » est en années. La dernière colonne est le montant total d'un seul
contrat sur sa période, non rapporté à une année.

| Décile | Exposition | Prédit, à 0 | Observé, à 0 | Prédit, au hasard | Observé, au hasard | Plus gros montant d'un contrat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 7 162 | 87,1 | 54,6 | 111,1 | 73,5 | 62 400 |
| 2 | 7 161 | 103,1 | 101,2 | 135,1 | 132,1 | 186 584 |
| 3 | 7 162 | 114,4 | 118,1 | 150,0 | 153,5 | 301 635 |
| 4 | 7 161 | 124,9 | 92,4 | 163,7 | 128,9 | 116 319 |
| 5 | 7 162 | 133,7 | 106,4 | 177,2 | 151,6 | 152 085 |
| 6 | 7 161 | 147,1 | 169,3 | 192,8 | 221,4 | 287 423 |
| 7 | 7 162 | 168,7 | 125,3 | 214,0 | 154,1 | 43 964 |
| 8 | 7 161 | 213,6 | 158,1 | 251,4 | 173,8 | 26 499 |
| 9 | 7 162 | 285,4 | 223,2 | 319,1 | 250,6 | 114 760 |
| 10 | 7 161 | 331,0 | 357,8 | 633,6 | 678,7 | 210 239 |

« Observé, au hasard » : fréquence observée du décile x coût moyen observé du décile.

Écart absolu moyen entre prédit et observé sur les dix déciles du test, par année d'exposition.
La baseline est une prime unique calculée sur le train.

| Hypothèse | Écart du modèle | Écart de la baseline | Prime de la baseline (train) |
| --- | ---: | ---: | ---: |
| Manquants à 0 | 30,8 | 68,4 | 171,31 |
| Manquants au hasard | 38,4 | 114,5 | 234,00 |

## Intervalle de confiance de la prime pure (base : portefeuille entier)

Prime pure **observée**, par année d'exposition, sur les 678 013 contrats, 1 000 tirages avec remise des 528 765 profils.
L'intervalle mesure l'aléa d'échantillonnage, pas l'incertitude sur l'hypothèse des montants manquants.
Avec quelques sinistres très grands, il reste approximatif.

| Hypothèse | Prime pure | IC 95 % |
| --- | ---: | ---: |
| Manquants à 0 | 167,18 | 146,21 à 199,40 |
| Manquants au hasard | 228,23 | 199,56 à 272,29 |

## Sensibilité de la prime modélisée (base : test, par année d'exposition)

La dernière ligne est observée et ne dépend pas du seuil.

| Seuil | Valeur du seuil (train) | Charge par sinistre | Manquants à 0 | Manquants au hasard |
| --- | ---: | ---: | ---: | ---: |
| p95 | 4 797,06 | 987,51 | 170,90 | 234,03 |
| p99 | 16 257,92 | 748,90 | 170,90 | 234,80 |
| p99,5 | 34 870,89 | 619,96 | 170,88 | 235,70 |
| observé sur le test |  |  | 150,64 | 205,20 |

La mutualisation redistribue l'excédent : changer de seuil déplace surtout la prime entre contrats.

Conducteurs de 18-25 ans (base : les 7 822 contrats de 18-25 ans du test,
3 221,9 années ; par année d'exposition) :

| Seuil | Manquants à 0 | Manquants au hasard |
| --- | ---: | ---: |
| p95 | 353,27 | 418,04 |
| p99 | 365,77 | 434,67 |
| p99,5 | 372,26 | 444,19 |
| observé sur le test | 410,59 | 474,91 |
