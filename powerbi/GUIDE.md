# Construire le rapport Power BI

> **Le rapport existe déjà** : ouvrez [`freMTPL2.pbip`](freMTPL2.pbip) dans Power BI Desktop (voir le README à la racine).
> Il est généré par [`construire_rapport.py`](construire_rapport.py) à partir de [`gabarit.py`](gabarit.py). Le visuel
> Deneb est installé automatiquement depuis AppSource à l'ouverture (connexion requise) ; il n'est pas embarqué.
> Les étapes ci-dessous décrivent le modèle de données et restent utiles pour le refaire à la main ; les mesures à jour
> (plafonnement, scores, hypothèse active) sont dans [`measures.dax`](measures.dax).

Ce dossier contient l'export et les mesures. Compter environ une heure pour refaire le modèle à la main dans Power BI
Desktop (Windows), en suivant les étapes ci-dessous.

## 0. Produire les données

Dans PowerShell, depuis la racine du projet, base DuckDB déjà construite (`ingest.py` puis `dbt run`) :

```powershell
.venv\Scripts\python.exe powerbi\export.py
```

Le script réajuste le GLM et LightGBM (quelques minutes), puis écrit dans `powerbi/data/` :

| Fichier | Contenu |
|---|---|
| `faits_contrats.parquet` | une ligne par contrat : exposition, sinistres, montant (vide = coût inconnu), tranches, primes prédites GLM et LightGBM (test seulement, par année d'exposition) |
| `dim_age_conducteur.parquet` | tranches d'âge du conducteur et leur ordre |
| `dim_age_vehicule.parquet` | tranches d'âge du véhicule |
| `dim_bonusmalus.parquet` | tranches de BonusMalus |
| `dim_region.parquet`, `dim_marque.parquet`, `dim_zone.parquet` | régions, marques, zones (`Area`) |
| `qualite_donnees.parquet` | orphelins, expositions supérieures à 1, montants manquants |

## 1. Charger les fichiers

1. Ouvrir Power BI Desktop, **Nouveau rapport**.
2. **Accueil > Obtenir les données > Plus… > Fichier > Parquet > Se connecter.**
3. Coller le chemin complet de `powerbi\data\faits_contrats.parquet`, **OK**, puis **Charger**.
4. Recommencer pour les six fichiers `dim_*.parquet` et pour `qualite_donnees.parquet`.

## 2. Le modèle en étoile

1. Ouvrir la **vue Modèle** (troisième icône à gauche).
2. Glisser chaque clé de dimension sur la colonne de même nom dans `faits_contrats` :
   `dim_age_conducteur[tranche_age]`, `dim_age_vehicule[tranche_age_vehicule]`, `dim_bonusmalus[tranche_bonusmalus]`,
   `dim_region[region]`, `dim_marque[marque]`, `dim_zone[zone]`.
3. Vérifier chaque relation (double-clic) : **Un à plusieurs (1:*)**, filtre croisé **Unique**, de la dimension vers les faits.
4. `qualite_donnees` reste seule : elle ne se relie à rien.
5. Pour chaque dimension : sélectionner la colonne de libellé, **Outils de colonne > Trier par colonne > ordre**,
   sinon « 18-25 » et « 66+ » se rangent dans l'ordre alphabétique. Masquer ensuite la colonne `ordre`
   (clic droit > **Masquer dans la vue rapport**).
6. Dans `faits_contrats`, masquer les colonnes de clé (`tranche_age`, `region`…) : on filtre par les dimensions.

## 3. Les mesures

1. Sélectionner la table `faits_contrats` dans le volet **Données**.
2. Pour chaque bloc de [`measures.dax`](measures.dax) : **Accueil > Nouvelle mesure**, coller la ligne
   `Nom = expression`, valider.
3. Formats (**Outils de mesure**) : `Fréquence` en nombre décimal à 4 décimales ; primes et coût à 2 décimales ;
   les parts en pourcentage à 1 décimale ; `Prédit / observé` à 3 décimales.
4. Contrôle : sur le portefeuille entier, sans filtre, `Prime pure A (manquants à 0)` doit afficher **167,18**
   et `Prime pure B (au hasard)` **228,23** (voir [`reports/pure_premium.md`](../reports/pure_premium.md)).
   Sur le test, `Prime prédite GLM` doit afficher **234,80** et `Prime observée test (au hasard)` **205,20**.
   Un autre chiffre signale une relation ou une mesure mal saisie.

## 4. Le thème

**Affichage > Thèmes > Parcourir les thèmes**, choisir [`theme.json`](theme.json) : bleu #1F4E9C pour les données,
texte #1C1C1C, rouge #B3261E et ocre #C29200 en accents, comme les graphiques du README. Police par défaut (Segoe UI).
Pas de dégradés, pas d'ombres : **Format > Effets** désactivés sur chaque visuel.

## 5. Page « Synthèse »

Renommer la page (double-clic sur l'onglet en bas).

1. **Titre** : **Insérer > Zone de texte**, « Portefeuille freMTPL2 : synthèse ».
2. **Six cartes** (**Visualisations > Carte**), en ligne en haut : `Contrats`, `Exposition`, `Sinistres`, `Fréquence`,
   `Prime pure A (manquants à 0)`, `Prime pure B (au hasard)`. Elles donnent l'ordre de grandeur et la fourchette A / B.
3. **Histogramme groupé** : axe X `dim_age_conducteur[tranche_age]`, valeur `Fréquence`. Montre le pic des 18-25 ans
   (constat descriptif, sans isoler l'effet de l'âge).
4. **Graphique en courbes et histogramme groupé** : axe X `dim_bonusmalus[tranche_bonusmalus]`, colonnes `Exposition`,
   ligne `Fréquence`. Montre que la fréquence monte avec le BonusMalus et que la tranche > 100 pèse peu en exposition.
5. **Tableau** : `Prime observée test (au hasard)`, `Prime prédite GLM`, `Prime prédite LightGBM Tweedie`,
   `Prédit / observé GLM`, `Prédit / observé LightGBM Tweedie`. Niveau des modèles sur le test.
6. Zone de texte en bas : « Montants dans l'unité de la source. A : manquants à 0 (plancher). B : manquants au hasard (non démontrée). »

## 6. Page « Segments »

1. **Trois segments** (**Visualisations > Segment**) en haut : `dim_zone[zone]`, `dim_region[region]`, `dim_marque[marque]`.
2. **Matrice** : lignes `dim_bonusmalus[tranche_bonusmalus]`, colonnes `dim_age_conducteur[tranche_age]`,
   valeur `Fréquence`. **Format > Éléments de cellule > Couleur d'arrière-plan** activé, du blanc au #1F4E9C.
   Croise les deux variables les plus liées du tarif.
3. **Histogramme groupé** : axe X `dim_age_vehicule[tranche_age_vehicule]`, valeurs `Prime pure A (manquants à 0)` et
   `Prime pure B (au hasard)`. L'écart A / B est le plus fort pour les véhicules neufs, où la plupart des montants manquent.
4. **Histogramme groupé** (filtre de visuel `faits_contrats[jeu]` = test) : axe X `dim_age_conducteur[tranche_age]`,
   valeurs `Prime observée test (au hasard)`, `Prime prédite GLM`, `Prime prédite LightGBM Tweedie`.
   Montre où le modèle sous-estime ou surestime ; sur une petite tranche, l'observé est très bruité.
5. **Tableau** : `dim_region[region]`, `Exposition`, `Fréquence`, `Coût moyen`, trié par exposition décroissante.

## 7. Page « Qualité des données »

1. **Tableau** : `qualite_donnees[sujet]`, `qualite_donnees[mesure]`, `qualite_donnees[valeur]`
   (dans le volet des valeurs, choisir **Ne pas résumer** pour `valeur`). Ce sont les constats du registre de décisions du README.
2. **Deux cartes** : `Part des sinistres sans montant`, `Part des contrats sinistrés sans montant`.
3. **Graphique à barres groupées** : axe Y `dim_age_vehicule[tranche_age_vehicule]`, valeur `Part des sinistres chiffrés`.
   Le manque dépend du segment (bien plus fort pour les véhicules neufs) : c'est ce qui rend l'hypothèse « au hasard » fragile.
4. **Graphique à barres groupées** : axe Y `dim_bonusmalus[tranche_bonusmalus]`, valeur `Part des sinistres chiffrés`.
5. **Carte** : `Contrats à exposition plafonnée`.

## 8. Exporter

1. Enregistrer : **Fichier > Enregistrer sous**, `powerbi/freMTPL2.pbix`.
2. PDF : **Fichier > Exporter > Exporter au format PDF**. Power BI exporte toutes les pages visibles ;
   enregistrer le fichier sous `assets/powerbi_rapport.pdf`.
3. Captures, une par page : afficher la page en plein écran (**Affichage > Plein écran**), `Windows + Maj + S`,
   capture rectangulaire, puis enregistrer dans `assets/` sous `powerbi_synthese.png`, `powerbi_segments.png`
   et `powerbi_qualite.png`.
4. Vérifier que les chiffres des captures sont ceux du contrôle de l'étape 3 avant de les citer dans le README.
