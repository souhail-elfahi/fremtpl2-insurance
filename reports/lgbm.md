# GLM ou LightGBM ?

Fichier produit par `modeling/lgbm.py`. Même découpage que les GLM (par profil tarifaire, graine 42),
même seuil p99 appris sur le train (16 257,92) et même charge de mutualisation (748,90 par sinistre).
Primes par année d'exposition, sur le test. Montants dans l'unité monétaire de la source.

## Les modèles comparés

- **GLM :** fréquence Poisson x (coût Gamma + charge), celui de [la prime pure](pure_premium.md), hypothèse « au hasard ».
- **LightGBM Tweedie (a) :** cible = charge du contrat / exposition, poids = exposition, puissance de variance 1,5.
  Charge du contrat = montants écrêtés au seuil + charge de mutualisation par sinistre chiffré.
- **LightGBM Poisson x Gamma (b) :** fréquence LightGBM (nombre de sinistres, log de l'exposition en score initial),
  multipliée par le même coût Gamma + charge que le GLM. Seule la fréquence change.

Variables : `VehPower`, `VehAge`, `DrivAge`, `BonusMalus` et log(`Density`) en valeurs brutes (sans tranches),
`VehBrand`, `VehGas` et `Region` en catégories. `Area` est écartée, comme dans les GLM.

**Montants manquants, hypothèse « au hasard » (non démontrée) :** dans la cible de (a), chaque sinistre sans montant
vaut le coût Gamma prédit pour son contrat + la charge. C'est l'hypothèse du GLM : à variables égales, un sinistre
sans montant coûte comme un sinistre chiffré. La cible de (a) emprunte donc le modèle de coût du GLM pour ces sinistres.

## Réglage (train seulement)

Validation : 20 % des profils du train, tirés par profil (graine 42) ; le test n'y sert pas.
Taux d'apprentissage 0,05, arrêt après 100 tours sans progrès. Grille : nombre de feuilles x effectif minimal par feuille.
Le modèle retenu est réajusté sur tout le train avec le nombre de tours trouvé.

| Variante | Feuilles | Effectif minimal | Tours | Déviance de validation |
| --- | ---: | ---: | ---: | ---: |
| (a) Tweedie, prime par année | 15 | 100 | 221 | 58,365832 |
| (b) Poisson, fréquence | 31 | 500 | 680 | 0,200885 |

<details>
<summary>Grille complète</summary>

(a) Tweedie :

| Feuilles | Effectif minimal | Tours | Déviance de validation |
| ---: | ---: | ---: | ---: |
| 7 | 100 | 866 | 58,387709 |
| 7 | 500 | 610 | 58,378384 |
| 15 | 100 | 221 | 58,365832 |
| 15 | 500 | 212 | 58,378037 |
| 31 | 100 | 99 | 58,367460 |
| 31 | 500 | 111 | 58,369240 |
| 63 | 100 | 58 | 58,409254 |
| 63 | 500 | 66 | 58,396674 |

(b) Poisson :

| Feuilles | Effectif minimal | Tours | Déviance de validation |
| ---: | ---: | ---: | ---: |
| 7 | 100 | 2556 | 0,201065 |
| 7 | 500 | 1626 | 0,201136 |
| 15 | 100 | 1351 | 0,200946 |
| 15 | 500 | 965 | 0,200897 |
| 31 | 100 | 601 | 0,200911 |
| 31 | 500 | 680 | 0,200885 |
| 63 | 100 | 392 | 0,200990 |
| 63 | 500 | 344 | 0,200903 |

</details>

## Recoupement du GLM avec les autres rapports

| Mesure | Ce script | Rapport | Source |
| --- | ---: | ---: | ---: |
| Prime GLM prédite, au hasard | 234,80 | 234,80 | pure_premium.md |
| Prime observée, au hasard | 205,20 | 205,20 | pure_premium.md |
| Gini GLM, montants observés | 0,260 | 0,260 | pure_premium.md |
| Déviance Poisson GLM | 0,310886 | 0,310886 | freq_glm.md |

## Comparaison sur le test

| Modèle | Gini, montants observés | IC 95 % (bootstrap par profil) | Déviance Tweedie (p = 1,5) | Déviance Poisson (fréquence) | Prime moyenne prédite | Prédit / observé |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GLM | 0,260 | 0,177 à 0,334 | 90,1919 | 0,310886 | 234,80 | 1,144 |
| LightGBM Tweedie (a) | 0,309 | 0,223 à 0,387 | 87,8654 | sans objet | 224,21 | 1,093 |
| LightGBM Poisson x Gamma (b) | 0,323 | 0,246 à 0,393 | 87,4853 | 0,299753 | 233,92 | 1,140 |

- Gini : montants observés, manquants à 0, contrats rangés par prime prédite (comme dans [la prime pure](pure_premium.md)).
- Déviance Tweedie : sur la cible de (a), pondérée par l'exposition. Prime unique du train (234,00) : 94,9930.
- Déviance Poisson : moyenne par contrat, en nombres de sinistres. Fréquence unique du train : 0,326054.
- Prédit / observé : prime observée au hasard sur le test = 205,20.

![Lorenz](lorenz_glm_lgbm.png)

## Les écarts dépassent-ils le bruit ?

1 000 tirages avec remise des profils du test (graine 42, les mêmes que [la prime pure](pure_premium.md)),
modèles fixés. Pour chaque tirage, la mesure de LightGBM moins celle du GLM.

| Variante | Mesure | Écart (LightGBM moins GLM) | IC 95 % de l'écart | Tirages où LightGBM fait mieux | Lecture |
| --- | --- | ---: | ---: | ---: | ---: |
| LightGBM Tweedie (a) | Gini, montants observés | 0,050 | -0,016 à 0,112 | 93,0 % | non distinguable du bruit |
| LightGBM Tweedie (a) | Déviance Tweedie (p = 1,5) | -2,3265 | -2,6998 à -1,9941 | 100,0 % | LightGBM meilleur, au-delà du bruit |
| LightGBM Poisson x Gamma (b) | Gini, montants observés | 0,063 | 0,012 à 0,118 | 99,0 % | LightGBM meilleur, au-delà du bruit |
| LightGBM Poisson x Gamma (b) | Déviance Tweedie (p = 1,5) | -2,7066 | -3,0747 à -2,3629 | 100,0 % | LightGBM meilleur, au-delà du bruit |
| LightGBM Poisson x Gamma (b) | Déviance Poisson (fréquence) | -0,011132 | -0,012522 à -0,009751 | 100,0 % | LightGBM meilleur, au-delà du bruit |

Contrôle de la puissance Tweedie (déviance seulement, modèles inchangés) :

| Puissance | Prime unique du train | GLM | LightGBM Tweedie (a) | LightGBM Poisson x Gamma (b) |
| --- | ---: | ---: | ---: | ---: |
| p = 1,5 | 94,9930 | 90,1919 | 87,8654 | 87,4853 |
| p = 1,2 | 462,3420 | 436,1610 | 422,5309 | 420,3257 |
| p = 1,8 | 33,4516 | 32,5596 | 32,1398 | 32,0691 |

## Stabilité sur 5 autres découpages

Graines 1 à 5 d'[`evaluate.py`](evaluate.md) : nouveau découpage, GLM et LightGBM
réajustés sur chaque train avec les réglages retenus ci-dessus (sans nouveau réglage), mesurés sur chaque test.
Le Gini du GLM est recoupé avec `evaluate.md`.

| Graine | Gini GLM | Gini (a) | Gini (b) | Gini (b) moins GLM | Déviance Poisson GLM | Déviance Poisson (b) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0,180 | 0,219 | 0,233 | 0,054 | 0,317369 | 0,304644 |
| 2 | 0,426 | 0,528 | 0,539 | 0,113 | 0,314383 | 0,303220 |
| 3 | 0,315 | 0,383 | 0,387 | 0,072 | 0,318778 | 0,305762 |
| 4 | 0,225 | 0,263 | 0,257 | 0,032 | 0,314244 | 0,303161 |
| 5 | 0,286 | 0,334 | 0,333 | 0,047 | 0,321201 | 0,309925 |

Les découpages se recouvrent : ce n'est pas un intervalle de confiance, mais un contrôle que l'écart ne tient pas
à un seul tirage.

## Niveau

|  | Prime par année | IC 95 % de l'observé | Prédit / observé (IC 95 %) |
| --- | ---: | ---: | ---: |
| Observé, au hasard | 205,20 | 180,83 à 233,14 |  |
| GLM | 234,80 |  | 1,144 (1,007 à 1,300) |
| LightGBM Tweedie (a) | 224,21 |  | 1,093 (0,962 à 1,240) |
| LightGBM Poisson x Gamma (b) | 233,92 |  | 1,140 (1,003 à 1,293) |

Les intervalles du rapport prédit / observé tiennent les modèles fixes : ils mesurent l'aléa du test seulement.

## Calibration par décile de prime prédite (test)

Dix groupes d'exposition égale, rangés par la prime de chaque modèle. Observé au hasard = fréquence observée du
décile x coût moyen observé du décile.

| Décile | GLM prédit | GLM observé | (a) prédit | (a) observé | (b) prédit | (b) observé |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 111,1 | 73,5 | 77,2 | 105,6 | 81,5 | 44,3 |
| 2 | 135,1 | 132,1 | 112,3 | 85,2 | 112,9 | 104,8 |
| 3 | 150,0 | 153,5 | 133,1 | 128,1 | 133,9 | 148,6 |
| 4 | 163,7 | 128,9 | 152,7 | 125,3 | 152,6 | 133,9 |
| 5 | 177,2 | 151,6 | 170,1 | 127,8 | 170,4 | 117,1 |
| 6 | 192,8 | 221,4 | 187,3 | 131,6 | 188,3 | 137,9 |
| 7 | 214,0 | 154,1 | 205,6 | 238,8 | 208,3 | 254,1 |
| 8 | 251,4 | 173,8 | 235,0 | 185,9 | 239,7 | 195,4 |
| 9 | 319,1 | 250,6 | 304,2 | 221,5 | 314,0 | 206,2 |
| 10 | 633,6 | 678,7 | 664,5 | 733,3 | 737,7 | 744,4 |

| Modèle | Écart absolu moyen prédit / observé |
| --- | ---: |
| GLM | 38,4 |
| LightGBM Tweedie (a) | 42,0 |
| LightGBM Poisson x Gamma (b) | 38,7 |

## Trois segments à surveiller (test)

Primes par année d'exposition. Sur ces petits segments, quelques gros sinistres font varier l'observé : l'écart
entre prédit et observé n'est pas testé ici.

| Segment | Contrats | Exposition | Sinistres | Sinistres chiffrés | Observée, à 0 | Observée, au hasard | GLM | LightGBM Tweedie (a) | LightGBM Poisson x Gamma (b) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Conducteurs 18-25 ans | 7 822 | 3 221,9 | 539 | 466 | 410,59 | 474,91 | 434,67 | 405,83 | 433,39 |
| BonusMalus > 100 | 1 542 | 700,8 | 272 | 259 | 1 177,61 | 1 236,72 | 881,62 | 795,69 | 864,42 |
| Véhicules neufs (VehAge 0) | 11 576 | 3 325,8 | 1 002 | 225 | 141,21 | 628,86 | 776,44 | 689,87 | 763,83 |

## Ce que LightGBM regarde

![Importance](lgbm_importance.png)

| Variable | Gain, Tweedie (a) | Gain, Poisson (b) |
| --- | ---: | ---: |
| VehAge | 31,0 % | 25,0 % |
| BonusMalus | 30,9 % | 27,4 % |
| DrivAge | 9,7 % | 9,2 % |
| VehBrand | 9,1 % | 10,9 % |
| Region | 8,5 % | 9,1 % |
| VehPower | 4,3 % | 7,9 % |
| log_density | 3,8 % | 6,1 % |
| VehGas | 2,8 % | 4,4 % |

Le gain mesure la baisse de perte apportée par les coupures sur chaque variable ; il ne dit pas le sens de l'effet.

### Âge du conducteur et BonusMalus

![Dépendance partielle](lgbm_dependance.png)

Pour 20 000 contrats tirés dans le train, la variable est fixée à chaque valeur, et la prédiction moyenne
est divisée par celle des mêmes contrats non modifiés. Même calcul pour le GLM (marches : ses tranches).
BonusMalus est tracé de 50 à 150 : au-delà, l'exposition est très faible.

| Variable | Valeur | Fréquence GLM | Fréquence LightGBM (b) | Prime GLM | Prime LightGBM (a) |
| --- | ---: | ---: | ---: | ---: | ---: |
| DrivAge | 18 | 1,04 | 1,43 | 1,08 | 1,31 |
| DrivAge | 22 | 1,04 | 1,23 | 1,08 | 1,03 |
| DrivAge | 30 | 0,76 | 0,85 | 0,76 | 0,81 |
| DrivAge | 45 | 1,07 | 1,12 | 1,06 | 1,14 |
| DrivAge | 60 | 1,12 | 1,03 | 1,12 | 1,05 |
| DrivAge | 75 | 1,15 | 1,11 | 1,17 | 1,15 |
| DrivAge | 90 | 1,15 | 0,85 | 1,17 | 1,09 |
| BonusMalus | 50 | 0,73 | 0,77 | 0,72 | 0,74 |
| BonusMalus | 60 | 1,17 | 1,07 | 1,16 | 1,15 |
| BonusMalus | 80 | 1,64 | 1,34 | 1,73 | 1,40 |
| BonusMalus | 100 | 1,64 | 2,13 | 1,73 | 2,44 |
| BonusMalus | 125 | 3,82 | 3,63 | 3,94 | 3,27 |
| BonusMalus | 150 | 3,82 | 3,90 | 3,94 | 4,15 |

La dépendance partielle fait varier une variable en gardant les autres : pour des variables liées (âge et BonusMalus),
elle crée des profils rares, et sa lecture reste descriptive.

Les irrégularités de LightGBM tombent sur des valeurs peu exposées : les 85 ans et plus font 0,44 %
de l'exposition du train, et entre 51 et 100, 45,7 % de l'exposition de BonusMalus est sur les multiples
de 4. Ailleurs, LightGBM suit en partie le bruit du train ; un tarif ne reprendrait pas ces pics tels quels.

## Verdict

**Sur le découpage de référence, LightGBM fait mieux que le GLM au-delà du bruit sur : LightGBM Tweedie (a), déviance Tweedie (p = 1,5) ; LightGBM Poisson x Gamma (b), Gini, montants observés ; LightGBM Poisson x Gamma (b), déviance Tweedie (p = 1,5) ; LightGBM Poisson x Gamma (b), déviance Poisson (fréquence).** Non distinguable du bruit : LightGBM Tweedie (a), Gini, montants observés.

Sur 5 autres découpages, la variante (b) a un Gini plus élevé que le GLM 5 fois sur 5 (écart de 0,032 à 0,113), la variante (a) 5 fois sur 5, et la déviance Poisson de (b) est plus basse 5 fois sur 5. Le niveau ne s'améliore pas : (b) reste à 1,140 fois l'observé (GLM 1,144), et l'écart moyen par décile est de 38,7 contre 38,4.

**Le GLM reste la structure tarifaire recommandée.** LightGBM classe mieux les risques, mais un tarif doit se lire, se justifier et s'ajuster variable par variable : les relativités du GLM le permettent, pas un ensemble de centaines d'arbres. La dépendance partielle montre où les deux modèles divergent : à 18 ans, la fréquence LightGBM vaut 1,43 fois la moyenne contre 1,04 pour le GLM, dont la tranche 18-25 est uniforme ; à BonusMalus 100, 2,13 contre 1,64, la tranche 76-100 du GLM étant elle aussi uniforme. Piste, non testée ici : affiner ces tranches dans le GLM, et garder LightGBM comme modèle de contrôle pour repérer les segments mal classés.

## Limites

- Un seul découpage train / test ; [l'évaluation](evaluate.md) montre que le Gini du GLM varie de 0,180 à 0,430 selon le découpage.
- Les bootstraps tiennent les modèles fixes : l'incertitude d'ajustement n'y est pas.
- Réglage volontairement léger (8 combinaisons par variante) : un réglage plus poussé pourrait changer les écarts.
- La cible de (a) et le coût de (b) reposent sur le Gamma du GLM pour les sinistres sans montant : la comparaison
  ne teste pas l'hypothèse « au hasard », elle la suppose.
