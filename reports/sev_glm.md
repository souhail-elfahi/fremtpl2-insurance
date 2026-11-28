# GLM de sévérité

Fichier produit par `modeling/sev_glm.py`. Gamma, lien log, une observation par sinistre chiffré.
Mêmes variables que la fréquence, sauf `Area`. Montants dans l'unité monétaire de la source.

Les sinistres sans montant n'entrent pas dans le modèle : il suppose qu'à variables égales
ils coûtent comme les sinistres chiffrés, ce qui n'est pas démontré.

**Les intervalles de confiance de ce modèle Gamma sont indicatifs** : les montants répétés ci-dessous
contredisent la loi supposée.

## Découverte : des montants forfaitaires

**40,6 % des sinistres chiffrés du train prennent l'une de 4 valeurs.** L'hypothèse est celle
d'un barème d'indemnisation forfaitaire ; les données ne permettent pas de la confirmer.

| Montant | Sinistres | Part |
| ---: | ---: | ---: |
| 1 204,00 | 3 821 | 18,0 % |
| 1 128,12 | 2 487 | 11,7 % |
| 1 172,00 | 1 683 | 7,9 % |
| 1 128,00 | 637 | 3,0 % |

## Résumé

| Mesure | Valeur |
| --- | ---: |
| Sinistres chiffrés (train / test) | 21 237 / 5 207 |
| Seuil d'écrêtement (p99 du train) | 16 257,92 |
| Coût moyen écrêté du train | 1 564,11 |
| Paramètres | 53 |
| Dispersion (Pearson chi2 / ddl) | 1,922 |
| Montant écrêté prédit / observé, train | 1,0002 |
| Montant écrêté prédit / observé, test | 0,9885 |
| Déviance Gamma moyenne sur le test : GLM | 1,03771 |
| Déviance Gamma moyenne sur le test : coût moyen du train | 1,04562 |
| Gain face au coût moyen | 0,76 % |

## Mutualisation de l'excédent écrêté

Excédent du train au-dessus du seuil : **15 904 332,23**, soit 32,4 % du montant brut.
Il est réparti au prorata des sinistres : **748,90** sont ajoutés au coût de chaque sinistre
(15 904 332,23 / 21 237 sinistres chiffrés).

- **Hypothèse :** la probabilité qu'un sinistre dépasse le seuil est la même pour tous. Un montant fixe suppose
  aussi que le dépassement moyen, quand il a lieu, est le même pour tous.
- **Limite :** les 18-25 ans ont un coût moyen brut de 5 122 contre 2 266 pour l'ensemble
  (portefeuille entier), donc cette méthode peut les sous-tarifer.

Contrôle sur le train, par âge du conducteur :

| Âge | Sinistres chiffrés | Au-dessus du seuil | Part | Excédent moyen par sinistre |
| --- | ---: | ---: | ---: | ---: |
| 18-25 | 1 937 | 29 | 1,50 % | 3 965,40 |
| 26-35 | 4 157 | 46 | 1,11 % | 515,07 |
| 36-50 | 7 725 | 67 | 0,87 % | 334,67 |
| 51-65 | 5 318 | 45 | 0,85 % | 370,26 |
| 66+ | 2 100 | 26 | 1,24 % | 727,55 |
| Tous | 21 237 | 213 | 1,00 % | 748,90 |

## Diagnostic des résidus

![Résidus](sev_residuals.png)

## Relativités (coût écrêté, avant mutualisation)

Références : la modalité la plus exposée du train. Intervalles indicatifs.

| Variable | Modalité | Sinistres train | Coût moyen écrêté | Relativité | IC 95 % |
| --- | --- | ---: | ---: | ---: | ---: |
| DrivAge | 18-25 | 1 937 | 1 705,41 | 1,074 | 0,992 à 1,164 |
| DrivAge | 26-35 | 4 157 | 1 569,66 | 1,000 | 0,945 à 1,057 |
| DrivAge | 36-50 | 7 725 | 1 530,84 | 1,000 | référence |
| DrivAge | 51-65 | 5 318 | 1 540,95 | 1,009 | 0,961 à 1,059 |
| DrivAge | 66+ | 2 100 | 1 603,86 | 1,047 | 0,978 à 1,121 |
| VehAge | 0 | 956 | 1 732,21 | 1,178 | 1,068 à 1,299 |
| VehAge | 1-4 | 6 606 | 1 648,90 | 1,141 | 1,085 à 1,200 |
| VehAge | 5-9 | 6 462 | 1 574,37 | 1,088 | 1,038 à 1,141 |
| VehAge | 10+ | 7 213 | 1 454,99 | 1,000 | référence |
| BonusMalus | 50 | 9 294 | 1 526,26 | 1,000 | référence |
| BonusMalus | 51-75 | 6 300 | 1 544,52 | 1,026 | 0,979 à 1,075 |
| BonusMalus | 76-100 | 4 646 | 1 660,28 | 1,110 | 1,047 à 1,177 |
| BonusMalus | >100 | 997 | 1 592,64 | 1,081 | 0,980 à 1,192 |
| VehPower | 4 | 3 191 | 1 522,93 | 0,965 | 0,905 à 1,030 |
| VehPower | 5 | 4 117 | 1 508,87 | 0,954 | 0,900 à 1,011 |
| VehPower | 6 | 5 065 | 1 563,47 | 1,000 | référence |
| VehPower | 7 | 4 497 | 1 582,52 | 1,011 | 0,955 à 1,071 |
| VehPower | 8 | 1 327 | 1 633,98 | 1,030 | 0,945 à 1,123 |
| VehPower | 9 | 985 | 1 623,28 | 1,037 | 0,940 à 1,144 |
| VehPower | 10 | 961 | 1 619,19 | 1,027 | 0,931 à 1,134 |
| VehPower | 11 | 575 | 1 586,83 | 0,981 | 0,867 à 1,109 |
| VehPower | 12 | 252 | 1 824,99 | 1,139 | 0,951 à 1,363 |
| VehPower | 13 | 102 | 1 749,89 | 1,077 | 0,815 à 1,423 |
| VehPower | 15 | 79 | 1 396,74 | 0,892 | 0,653 à 1,217 |
| VehPower | autres | 86 | 1 458,47 | 0,906 | 0,672 à 1,222 |
| VehGas | Diesel | 10 840 | 1 567,80 | 0,999 | 0,959 à 1,041 |
| VehGas | Regular | 10 397 | 1 560,27 | 1,000 | référence |
| VehBrand | B1 | 5 553 | 1 512,96 | 1,000 | référence |
| VehBrand | B2 | 5 475 | 1 564,77 | 1,029 | 0,977 à 1,084 |
| VehBrand | B3 | 1 991 | 1 548,92 | 0,995 | 0,926 à 1,069 |
| VehBrand | B4 | 892 | 1 516,37 | 0,979 | 0,887 à 1,081 |
| VehBrand | B5 | 1 321 | 1 523,32 | 1,000 | 0,919 à 1,088 |
| VehBrand | B6 | 961 | 1 426,78 | 0,924 | 0,839 à 1,016 |
| VehBrand | B10 | 616 | 1 631,70 | 1,047 | 0,928 à 1,182 |
| VehBrand | B11 | 534 | 1 695,47 | 1,092 | 0,961 à 1,242 |
| VehBrand | B12 | 3 360 | 1 683,77 | 1,050 | 0,980 à 1,124 |
| VehBrand | B13 | 425 | 1 615,07 | 1,035 | 0,901 à 1,189 |
| VehBrand | B14 | 109 | 1 598,29 | 1,045 | 0,802 à 1,361 |
| Region | R11 | 2 040 | 1 462,91 | 0,919 | 0,845 à 0,998 |
| Region | R22 | 258 | 1 654,40 | 1,061 | 0,891 à 1,263 |
| Region | R23 | 173 | 1 512,86 | 0,992 | 0,803 à 1,225 |
| Region | R24 | 5 203 | 1 501,25 | 1,000 | référence |
| Region | R25 | 363 | 1 496,46 | 0,982 | 0,847 à 1,139 |
| Region | R26 | 278 | 1 532,16 | 0,993 | 0,840 à 1,175 |
| Region | R31 | 772 | 1 614,10 | 1,052 | 0,944 à 1,171 |
| Region | R41 | 386 | 1 741,05 | 1,166 | 1,009 à 1,348 |
| Region | R52 | 1 275 | 1 448,16 | 0,958 | 0,879 à 1,044 |
| Region | R53 | 1 506 | 1 550,08 | 1,028 | 0,949 à 1,114 |
| Region | R54 | 636 | 1 498,92 | 0,985 | 0,878 à 1,104 |
| Region | R72 | 855 | 1 574,85 | 1,027 | 0,928 à 1,137 |
| Region | R73 | 298 | 1 416,40 | 0,918 | 0,779 à 1,081 |
| Region | R74 | 162 | 1 375,98 | 0,911 | 0,733 à 1,132 |
| Region | R82 | 3 408 | 1 540,33 | 1,008 | 0,946 à 1,075 |
| Region | R83 | 113 | 1 317,50 | 0,831 | 0,641 à 1,078 |
| Region | R91 | 872 | 1 695,68 | 1,118 | 1,010 à 1,237 |
| Region | R93 | 2 377 | 1 851,49 | 1,207 | 1,123 à 1,297 |
| Region | R94 | 101 | 1 964,92 | 1,211 | 0,919 à 1,595 |
| Region | autres | 161 | 1 514,90 | 0,962 | 0,773 à 1,197 |
| log(Density) | par unité | 21 237 | 1 564,11 | 1,002 | 0,990 à 1,014 |
