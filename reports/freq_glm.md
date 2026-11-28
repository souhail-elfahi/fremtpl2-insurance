# GLM de fréquence

Fichier produit par `modeling/freq_glm.py`. Train : 542 388 contrats ; test : 135 625 contrats.
Découpage par profil tarifaire (graine 42). Offset : log de l'exposition plafonnée.

Modalités sous 1 000 années d'exposition dans le train, regroupées dans « autres » : VehPower : 14 ; Region : R21, R42, R43.

## Surdispersion

Pearson chi2 / degrés de liberté = **2,414** (seuil retenu : 1,2).
Les 100 plus grands résidus du train portent 25,0 % du chi2.
Quasi-Poisson : mêmes coefficients, erreurs types multipliées par 1,554. Binomiale négative (NB2) : alpha = 0,944.

## Comparaison sur le test

| Modèle | Déviance Poisson moyenne | Gain face à la baseline | Sinistres prédits | Relativité 18-25 (IC 95 %) | AIC (train) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline (fréquence moyenne du train) | 0,326054 | référence | 7 245 |  |  |
| GLM Poisson | 0,310886 | 4,65 % | 7 233 | 0,971 (0,922 à 1,023) | 227 291 |
| GLM quasi-Poisson | 0,310886 | 4,65 % | 7 233 | 0,971 (0,896 à 1,052) | non définie |
| GLM binomiale négative | 0,310968 | 4,63 % | 7 343 | 0,979 (0,927 à 1,034) | 226 604 |

Sinistres observés sur le test : 7 093.

## Effet de l'âge

18-25 ans contre 36-50 ans : GLM 0,971 (IC Poisson 0,922 à 1,023), univarié 1,761 (1,74 par rapport au portefeuille) ; GLM sans BonusMalus : 1,807.

À variables égales, je ne détecte pas de surrisque des 18-25 ans (IC 0,92 à 1,02) ; le modèle ne sépare pas l'effet de l'âge de celui que porte déjà le BonusMalus. Cet intervalle est celui de Poisson ; avec l'intervalle quasi-Poisson, retenu pour ce modèle : 0,90 à 1,05.

## Calibration par décile (GLM Poisson, test)

![Calibration](freq_calibration.png)

| Décile | Contrats | Exposition | Observés | Prédits | Fréquence observée | Fréquence prédite | Observé / prédit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 11 516 | 7 161 | 364 | 371 | 0,0508 | 0,0518 | 0,982 |
| 2 | 11 512 | 7 161 | 467 | 445 | 0,0652 | 0,0621 | 1,050 |
| 3 | 11 794 | 7 162 | 478 | 487 | 0,0667 | 0,0680 | 0,982 |
| 4 | 12 015 | 7 161 | 490 | 523 | 0,0684 | 0,0730 | 0,938 |
| 5 | 12 220 | 7 161 | 521 | 559 | 0,0728 | 0,0781 | 0,932 |
| 6 | 12 432 | 7 161 | 643 | 603 | 0,0898 | 0,0841 | 1,067 |
| 7 | 13 307 | 7 161 | 604 | 665 | 0,0843 | 0,0928 | 0,908 |
| 8 | 14 829 | 7 162 | 793 | 778 | 0,1107 | 0,1086 | 1,020 |
| 9 | 15 609 | 7 161 | 938 | 967 | 0,1310 | 0,1350 | 0,970 |
| 10 | 20 391 | 7 161 | 1 795 | 1 837 | 0,2507 | 0,2565 | 0,977 |

Sans `Area`, l'écart de calibration par décile du test est plus grand (écart moyen à 1 du rapport observé / prédit : de 0,033 à 0,045), mais l'intervalle bootstrap à 95 % de la différence contient 0 : le test ne permet pas de dire que le retrait d'`Area` dégrade la calibration ([évaluation](evaluate.md)).

## Area et densité

`Area` découpe `Density` en classes. Mesures sur le train :

| Mesure | Valeur |
| --- | ---: |
| Corrélation entre `Area` (classes A à F codées de 0 à 5) et log(Density) | 0,971 |
| VIF de log(Density), variables avec `Area` | 19,95 |
| VIF de log(Density), variables sans `Area` | 1,43 |

## Relativités

Références : la modalité la plus exposée du train. `Area`, découpage de `Density` en classes, n'entre pas
dans le modèle. Les intervalles supposent des contrats indépendants.

| Variable | Modalité | Exposition train | Sinistres train | Relativité | IC 95 % Poisson | IC 95 % quasi-Poisson | Relativité binomiale négative | IC 95 % binomiale négative |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DrivAge | 18-25 | 13 005 | 2 302 | 0,971 | 0,922 à 1,023 | 0,896 à 1,052 | 0,979 | 0,927 à 1,034 |
| DrivAge | 26-35 | 55 365 | 5 349 | 0,715 | 0,690 à 0,741 | 0,677 à 0,755 | 0,711 | 0,685 à 0,738 |
| DrivAge | 36-50 | 105 484 | 10 478 | 1,000 | référence | référence | 1,000 | référence |
| DrivAge | 51-65 | 77 431 | 7 499 | 1,049 | 1,018 à 1,081 | 1,001 à 1,099 | 1,048 | 1,016 à 1,081 |
| DrivAge | 66+ | 35 461 | 3 381 | 1,073 | 1,031 à 1,117 | 1,009 à 1,142 | 1,070 | 1,027 à 1,115 |
| VehAge | 0 | 13 371 | 4 203 | 3,710 | 3,558 à 3,868 | 3,476 à 3,959 | 3,924 | 3,752 à 4,105 |
| VehAge | 1-4 | 89 971 | 8 275 | 1,110 | 1,074 à 1,148 | 1,055 à 1,169 | 1,109 | 1,072 à 1,148 |
| VehAge | 5-9 | 80 233 | 7 948 | 1,202 | 1,166 à 1,240 | 1,146 à 1,262 | 1,203 | 1,165 à 1,243 |
| VehAge | 10+ | 103 173 | 8 583 | 1,000 | référence | référence | 1,000 | référence |
| BonusMalus | 50 | 180 235 | 14 485 | 1,000 | référence | référence | 1,000 | référence |
| BonusMalus | 51-75 | 67 828 | 7 707 | 1,591 | 1,544 à 1,640 | 1,519 à 1,667 | 1,593 | 1,544 à 1,644 |
| BonusMalus | 76-100 | 35 813 | 5 747 | 2,245 | 2,163 à 2,330 | 2,119 à 2,378 | 2,268 | 2,181 à 2,358 |
| BonusMalus | >100 | 2 870 | 1 070 | 5,215 | 4,880 à 5,572 | 4,705 à 5,780 | 5,255 | 4,882 à 5,655 |
| VehPower | 4 | 48 055 | 4 560 | 0,812 | 0,781 à 0,845 | 0,764 à 0,864 | 0,810 | 0,777 à 0,844 |
| VehPower | 5 | 54 712 | 5 890 | 0,984 | 0,949 à 1,019 | 0,930 à 1,040 | 0,981 | 0,945 à 1,018 |
| VehPower | 6 | 65 928 | 6 716 | 1,000 | référence | référence | 1,000 | référence |
| VehPower | 7 | 62 306 | 6 111 | 0,915 | 0,883 à 0,948 | 0,866 à 0,967 | 0,914 | 0,881 à 0,948 |
| VehPower | 8 | 18 121 | 1 553 | 0,752 | 0,711 à 0,796 | 0,689 à 0,821 | 0,747 | 0,704 à 0,792 |
| VehPower | 9 | 12 293 | 1 419 | 1,083 | 1,021 à 1,149 | 0,988 à 1,187 | 1,077 | 1,012 à 1,146 |
| VehPower | 10 | 12 219 | 1 425 | 1,037 | 0,977 à 1,100 | 0,946 à 1,136 | 1,037 | 0,975 à 1,103 |
| VehPower | 11 | 6 776 | 719 | 0,933 | 0,863 à 1,010 | 0,826 à 1,054 | 0,932 | 0,859 à 1,011 |
| VehPower | 12 | 3 051 | 300 | 0,819 | 0,728 à 0,922 | 0,682 à 0,984 | 0,821 | 0,727 à 0,929 |
| VehPower | 13 | 1 330 | 111 | 0,731 | 0,603 à 0,886 | 0,542 à 0,985 | 0,724 | 0,594 à 0,883 |
| VehPower | 15 | 1 005 | 105 | 0,744 | 0,613 à 0,903 | 0,550 à 1,006 | 0,750 | 0,612 à 0,918 |
| VehPower | autres | 951 | 100 | 0,988 | 0,809 à 1,206 | 0,725 à 1,347 | 0,985 | 0,800 à 1,212 |
| VehGas | Diesel | 136 602 | 13 387 | 0,931 | 0,908 à 0,954 | 0,895 à 0,968 | 0,929 | 0,905 à 0,953 |
| VehGas | Regular | 150 144 | 15 622 | 1,000 | référence | référence | 1,000 | référence |
| VehBrand | B1 | 76 297 | 6 964 | 1,000 | référence | référence | 1,000 | référence |
| VehBrand | B2 | 75 759 | 6 907 | 1,005 | 0,971 à 1,039 | 0,954 à 1,058 | 1,005 | 0,970 à 1,041 |
| VehBrand | B3 | 23 010 | 2 302 | 1,010 | 0,963 à 1,059 | 0,938 à 1,088 | 1,008 | 0,960 à 1,060 |
| VehBrand | B4 | 11 068 | 1 058 | 0,997 | 0,934 à 1,064 | 0,901 à 1,104 | 0,998 | 0,932 à 1,068 |
| VehBrand | B5 | 16 017 | 1 616 | 1,066 | 1,009 à 1,126 | 0,979 à 1,160 | 1,069 | 1,010 à 1,132 |
| VehBrand | B6 | 12 568 | 1 137 | 0,973 | 0,914 à 1,037 | 0,882 à 1,073 | 0,976 | 0,914 à 1,042 |
| VehBrand | B10 | 7 606 | 678 | 1,005 | 0,926 à 1,091 | 0,885 à 1,142 | 1,004 | 0,922 à 1,093 |
| VehBrand | B11 | 5 539 | 583 | 1,149 | 1,053 à 1,254 | 1,003 à 1,316 | 1,149 | 1,049 à 1,259 |
| VehBrand | B12 | 51 760 | 7 117 | 1,175 | 1,129 à 1,222 | 1,105 à 1,250 | 1,178 | 1,130 à 1,228 |
| VehBrand | B13 | 5 332 | 510 | 1,049 | 0,958 à 1,149 | 0,911 à 1,208 | 1,047 | 0,952 à 1,150 |
| VehBrand | B14 | 1 791 | 137 | 0,901 | 0,760 à 1,068 | 0,692 à 1,173 | 0,898 | 0,754 à 1,070 |
| Region | R11 | 24 059 | 3 150 | 0,883 | 0,839 à 0,930 | 0,816 à 0,957 | 0,884 | 0,838 à 0,933 |
| Region | R22 | 2 878 | 370 | 1,043 | 0,939 à 1,159 | 0,885 à 1,229 | 1,047 | 0,937 à 1,170 |
| Region | R23 | 2 532 | 249 | 0,886 | 0,780 à 1,006 | 0,727 à 1,079 | 0,891 | 0,781 à 1,016 |
| Region | R24 | 82 085 | 7 376 | 1,000 | référence | référence | 1,000 | référence |
| Region | R25 | 5 355 | 517 | 0,956 | 0,874 à 1,046 | 0,832 à 1,099 | 0,952 | 0,867 à 1,045 |
| Region | R26 | 4 018 | 420 | 0,959 | 0,869 à 1,059 | 0,823 à 1,118 | 0,956 | 0,863 à 1,060 |
| Region | R31 | 9 218 | 968 | 0,862 | 0,804 à 0,924 | 0,774 à 0,960 | 0,862 | 0,802 à 0,927 |
| Region | R41 | 6 527 | 503 | 0,764 | 0,697 à 0,837 | 0,663 à 0,880 | 0,759 | 0,690 à 0,834 |
| Region | R52 | 17 515 | 1 617 | 0,924 | 0,875 à 0,976 | 0,849 à 1,006 | 0,920 | 0,869 à 0,974 |
| Region | R53 | 22 218 | 2 178 | 1,023 | 0,975 à 1,074 | 0,949 à 1,103 | 1,023 | 0,973 à 1,076 |
| Region | R54 | 8 910 | 765 | 0,871 | 0,808 à 0,939 | 0,776 à 0,978 | 0,868 | 0,804 à 0,938 |
| Region | R72 | 11 456 | 1 090 | 0,864 | 0,810 à 0,922 | 0,781 à 0,956 | 0,859 | 0,803 à 0,919 |
| Region | R73 | 5 599 | 542 | 0,814 | 0,744 à 0,889 | 0,709 à 0,934 | 0,809 | 0,738 à 0,888 |
| Region | R74 | 1 935 | 216 | 1,138 | 0,994 à 1,304 | 0,922 à 1,406 | 1,135 | 0,985 à 1,308 |
| Region | R82 | 36 382 | 4 055 | 1,000 | 0,960 à 1,042 | 0,938 à 1,066 | 0,999 | 0,957 à 1,043 |
| Region | R83 | 1 848 | 157 | 0,706 | 0,603 à 0,828 | 0,552 à 0,904 | 0,704 | 0,597 à 0,830 |
| Region | R91 | 11 812 | 1 260 | 0,912 | 0,858 à 0,970 | 0,829 à 1,003 | 0,914 | 0,858 à 0,975 |
| Region | R93 | 28 610 | 3 121 | 0,914 | 0,874 à 0,957 | 0,852 à 0,981 | 0,912 | 0,870 à 0,956 |
| Region | R94 | 1 405 | 190 | 1,017 | 0,879 à 1,177 | 0,811 à 1,276 | 1,019 | 0,875 à 1,188 |
| Region | autres | 2 384 | 265 | 0,914 | 0,807 à 1,034 | 0,754 à 1,107 | 0,913 | 0,802 à 1,039 |
| log(Density) | par unité | 286 747 | 29 009 | 1,042 | 1,035 à 1,050 | 1,030 à 1,054 | 1,043 | 1,035 à 1,051 |
