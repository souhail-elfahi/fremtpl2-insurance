# Logit : à quoi tient l'absence de montant ?

Fichier produit par `modeling/missing_logit.py`. Contrats avec au moins un sinistre déclaré.
Variable expliquée : aucun montant enregistré (`has_amount` faux). Variables de la fréquence, plus `Area`.

## Conclusion

- **Établi :** le manque dépend des variables observées (chi2 = 8 941,4, 57 degrés de liberté, p inférieure à 1e-300) : l'hypothèse MCAR est rejetée.
- **Portée :** ces variables repèrent les contrats sans montant avec une AUC de 0,833 sur le test (0,5 correspond au hasard).
- **Non établi :** le lien entre le manque et le montant inconnu ; MAR et MNAR restent indiscernables, donc aucune hypothèse sur le coût des sinistres manquants n'est démontrée.

## Résumé

| Mesure | Valeur |
| --- | ---: |
| Contrats sinistrés (train / test) | 27 355 / 6 705 |
| Sans aucun montant (train / test) | 26,8 % / 26,6 % |
| AUC sur le test | 0,833 |
| AUC sur le train | 0,834 |
| Test du rapport de vraisemblance : chi2 | 8 941,4 |
| Degrés de liberté | 57 |
| Valeur p | inférieure à 1e-300 |
| Pseudo R2 de McFadden | 0,281 |

## Rapports de cotes

Au-dessus de 1, le montant manque plus souvent qu'à la modalité de référence, à variables égales.
`Area` et `log(Density)` sont très corrélées : leurs effets ne s'interprètent pas séparément.

| Variable | Modalité | Contrats sinistrés (train) | Sans montant | Rapport de cotes | IC 95 % |
| --- | --- | ---: | ---: | ---: | ---: |
| DrivAge | 18-25 | 2 126 | 15,9 % | 1,151 | 0,970 à 1,366 |
| DrivAge | 26-35 | 5 077 | 22,3 % | 1,261 | 1,132 à 1,406 |
| DrivAge | 36-50 | 9 947 | 26,1 % | 1,000 | référence |
| DrivAge | 51-65 | 7 024 | 29,3 % | 1,071 | 0,985 à 1,164 |
| DrivAge | 66+ | 3 181 | 37,9 % | 1,488 | 1,343 à 1,649 |
| VehAge | 0 | 3 979 | 77,5 % | 15,220 | 13,423 à 17,258 |
| VehAge | 1-4 | 7 752 | 20,4 % | 1,217 | 1,107 à 1,336 |
| VehAge | 5-9 | 7 504 | 18,5 % | 1,250 | 1,141 à 1,369 |
| VehAge | 10+ | 8 120 | 15,8 % | 1,000 | référence |
| BonusMalus | 50 | 13 722 | 35,6 % | 1,000 | référence |
| BonusMalus | 51-75 | 7 301 | 18,4 % | 0,374 | 0,342 à 0,409 |
| BonusMalus | 76-100 | 5 364 | 19,3 % | 0,421 | 0,375 à 0,473 |
| BonusMalus | >100 | 968 | 7,0 % | 0,159 | 0,119 à 0,212 |
| VehPower | 4 | 4 255 | 30,6 % | 0,701 | 0,626 à 0,784 |
| VehPower | 5 | 5 570 | 30,0 % | 0,866 | 0,782 à 0,959 |
| VehPower | 6 | 6 347 | 24,4 % | 1,000 | référence |
| VehPower | 7 | 5 779 | 26,1 % | 0,868 | 0,787 à 0,957 |
| VehPower | 8 | 1 458 | 14,3 % | 0,397 | 0,330 à 0,477 |
| VehPower | 9 | 1 340 | 30,4 % | 0,717 | 0,606 à 0,849 |
| VehPower | 10 | 1 344 | 33,3 % | 0,873 | 0,743 à 1,027 |
| VehPower | 11 | 680 | 20,9 % | 0,545 | 0,433 à 0,685 |
| VehPower | 12 | 284 | 16,5 % | 0,440 | 0,304 à 0,638 |
| VehPower | 13 | 107 | 7,5 % | 0,303 | 0,137 à 0,666 |
| VehPower | 15 | 101 | 24,8 % | 0,286 | 0,166 à 0,494 |
| VehPower | autres | 90 | 13,3 % | 0,526 | 0,260 à 1,061 |
| Area | A | 3 912 | 33,2 % | 1,040 | 0,854 à 1,267 |
| Area | B | 2 894 | 30,0 % | 1,048 | 0,909 à 1,207 |
| Area | C | 7 536 | 28,3 % | 1,000 | référence |
| Area | D | 6 321 | 23,1 % | 0,906 | 0,782 à 1,051 |
| Area | E | 5 836 | 22,2 % | 0,889 | 0,698 à 1,132 |
| Area | F | 856 | 33,5 % | 0,812 | 0,539 à 1,224 |
| VehGas | Diesel | 12 614 | 18,9 % | 0,475 | 0,441 à 0,511 |
| VehGas | Regular | 14 741 | 33,5 % | 1,000 | référence |
| VehBrand | B1 | 6 563 | 20,1 % | 1,000 | référence |
| VehBrand | B2 | 6 553 | 20,3 % | 1,033 | 0,941 à 1,135 |
| VehBrand | B3 | 2 180 | 13,5 % | 0,758 | 0,651 à 0,883 |
| VehBrand | B4 | 1 010 | 15,3 % | 0,820 | 0,671 à 1,003 |
| VehBrand | B5 | 1 535 | 18,0 % | 1,064 | 0,910 à 1,245 |
| VehBrand | B6 | 1 086 | 15,3 % | 0,867 | 0,713 à 1,056 |
| VehBrand | B10 | 647 | 8,8 % | 0,598 | 0,440 à 0,814 |
| VehBrand | B11 | 548 | 8,6 % | 0,498 | 0,357 à 0,695 |
| VehBrand | B12 | 6 621 | 54,0 % | 2,831 | 2,523 à 3,177 |
| VehBrand | B13 | 479 | 16,3 % | 1,082 | 0,824 à 1,421 |
| VehBrand | B14 | 133 | 21,1 % | 1,344 | 0,846 à 2,136 |
| Region | R11 | 2 942 | 35,9 % | 0,607 | 0,521 à 0,708 |
| Region | R22 | 353 | 30,0 % | 0,492 | 0,358 à 0,676 |
| Region | R23 | 233 | 29,2 % | 0,632 | 0,441 à 0,907 |
| Region | R24 | 7 048 | 28,7 % | 1,000 | référence |
| Region | R25 | 495 | 30,1 % | 0,914 | 0,728 à 1,148 |
| Region | R26 | 402 | 34,1 % | 0,678 | 0,522 à 0,881 |
| Region | R31 | 896 | 20,8 % | 0,327 | 0,261 à 0,410 |
| Region | R41 | 488 | 23,2 % | 0,253 | 0,190 à 0,337 |
| Region | R52 | 1 532 | 21,0 % | 0,530 | 0,451 à 0,623 |
| Region | R53 | 2 072 | 30,4 % | 1,113 | 0,986 à 1,257 |
| Region | R54 | 726 | 16,4 % | 0,327 | 0,255 à 0,419 |
| Region | R72 | 1 024 | 21,8 % | 0,261 | 0,212 à 0,323 |
| Region | R73 | 512 | 44,9 % | 0,606 | 0,472 à 0,777 |
| Region | R74 | 200 | 25,5 % | 0,342 | 0,221 à 0,530 |
| Region | R82 | 3 850 | 16,1 % | 0,324 | 0,284 à 0,368 |
| Region | R83 | 151 | 27,8 % | 0,292 | 0,184 à 0,466 |
| Region | R91 | 1 120 | 32,8 % | 0,355 | 0,294 à 0,429 |
| Region | R93 | 2 891 | 24,4 % | 0,285 | 0,247 à 0,329 |
| Region | R94 | 171 | 49,7 % | 0,806 | 0,543 à 1,197 |
| Region | autres | 249 | 41,0 % | 0,705 | 0,505 à 0,984 |
| log(Density) | par unité | 27 355 | 26,8 % | 0,901 | 0,835 à 0,973 |
