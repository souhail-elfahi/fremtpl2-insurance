<img src="assets/header.svg" width="100%" alt="freMTPL2. Que vaut un sinistre dont personne n'a noté le montant ? 678 013 contrats auto. Prime pure : 167 ou 228, deux hypothèses, un écart assumé.">

Plus d'un sinistre auto sur quatre n'a aucun montant enregistré. Combien doit coûter l'assurance, alors ? Ce projet répond : **167 ou 228, selon ce qu'on suppose**, et il montre les deux au lieu d'en cacher un.

<p align="center">
  <a href="https://souhail-elfahi.github.io/fremtpl2-insurance/"><img src="https://img.shields.io/badge/Voir_le_site_interactif-0D1117?style=for-the-badge&logo=threedotjs&logoColor=7EE787&labelColor=161B22" alt="Voir le site interactif"></a>
  <a href="assets/powerbi/freMTPL2-rapport.pdf"><img src="https://img.shields.io/badge/Voir_le_rapport_Power_BI_(PDF)-0D1117?style=for-the-badge&logo=powerbi&logoColor=79C0FF&labelColor=161B22" alt="Voir le rapport Power BI, en PDF"></a>
</p>

<img src="assets/site-surface-3d.gif" width="100%" alt="La surface 3D du site : la fréquence de sinistres selon l'âge du conducteur et le bonus-malus. Le relief monte avec le bonus-malus.">

<img src="assets/h-30s.svg" width="100%" alt="En 30 secondes">

La **prime pure** est le prix de revient d'un contrat sur un an : ce que les sinistres coûtent en moyenne à l'assureur, avant frais et marge. Les montants sont dans l'unité de la source, qui ne la précise pas.

<table>
<tr>
<td width="33%" valign="top">

**26,8 %** des sinistres n'ont pas de montant<br>
<sub>9 658 sur 36 102</sub>

Le fichier dit qu'ils ont eu lieu, pas ce qu'ils ont coûté. Si on les compte pour zéro, la prime pure vaut **167**. Si on suppose qu'ils coûtent comme les autres, elle vaut **228**. Rien dans les données ne permet de trancher.

</td>
<td width="33%" valign="top">

**×1,7** pour les 18-25 ans<br>
<sub>et **×4,4** pour les véhicules neufs</sub>

Les 18-25 ans déclarent 1,7 fois plus de sinistres que la moyenne. Pour les véhicules neufs, les deux hypothèses donnent des prix 4,4 fois différents (173 contre 761), parce que 77 % de leurs sinistres n'ont pas de montant.

</td>
<td width="33%" valign="top">

**0,323 contre 0,260**<br>
<sub>LightGBM contre GLM, score de Gini</sub>

LightGBM classe mieux les risques. Je garde pourtant le GLM pour fixer le tarif : on lit le poids de chaque critère, on peut l'expliquer à un client et le corriger variable par variable. LightGBM sert de contrôle.

</td>
</tr>
</table>

<img src="assets/h-rapport.svg" width="100%" alt="Le rapport Power BI">

Quatre pages, un thème sombre, les mêmes chiffres que le site. Chaque graphique sur mesure indique si ses montants sont bruts ou plafonnés au p99.

<table>
<tr>
<td width="50%" valign="top">

<img src="assets/powerbi/synthese.png" alt="Page Synthèse : prime pure A et B, fréquence par âge du conducteur, écart A vers B par âge du véhicule.">

**Synthèse.** Le 167 et le 228, la fréquence par âge du conducteur, et l'écart entre les deux hypothèses selon l'âge du véhicule. Les tuiles A et B mettent une hypothèse en avant.

</td>
<td width="50%" valign="top">

<img src="assets/powerbi/segments.png" alt="Page Segments : carte de chaleur et écarts A vers B par segment, filtres zone, région et marque.">

**Segments.** Où le risque se concentre : carte de chaleur âge × bonus-malus, écarts entre hypothèses par segment, filtres par zone, région et marque.

</td>
</tr>
<tr>
<td width="50%" valign="top">

<img src="assets/powerbi/modeles.png" alt="Page GLM ou LightGBM : Gini et rapport prédit sur observé pour les trois modèles.">

**GLM ou LightGBM.** Les trois modèles face à face sur le jeu de test : score de Gini, prime prédite contre prime observée.

</td>
<td width="50%" valign="top">

<img src="assets/powerbi/qualite.png" alt="Page Qualité des données : sinistres sans montant, expositions plafonnées, lignes orphelines.">

**Qualité des données.** Ce qui manque et ce qui a été corrigé : sinistres sans montant, expositions plafonnées à 1, lignes de sinistres sans contrat.

</td>
</tr>
</table>

Les mesures qui portent le rapport, dans [`measures.dax`](powerbi/measures.dax) :

```dax
Prime pure A = DIVIDE ( [Montant observé], [Exposition] )              -- manquants à 0
Prime pure B = [Fréquence] * [Coût moyen]                              -- manquants comme les autres
Fréquence relative = DIVIDE ( [Fréquence], CALCULATE ( [Fréquence], REMOVEFILTERS () ) )
Coût plafonné = SUM ( faits_contrats[montant_ecrete] ) + [Charge de mutualisation] * [Sinistres chiffrés]
Hypothèse active = SELECTEDVALUE ( Hypothese[Hypothese], "" )          -- pilote les tuiles A | B
```

`Coût plafonné` reprend la règle du site : les gros montants sont coupés au p99, puis l'excédent est redistribué à parts égales entre les sinistres chiffrés. Les chiffres du rapport ont été recalculés hors Power BI par [`outils/verifier_pages.py`](powerbi/outils/verifier_pages.py) et comparés à ceux du site.

**Ouvrir le rapport sans rien installer :** le [PDF](assets/powerbi/freMTPL2-rapport.pdf) et les captures ci-dessus montrent les quatre pages telles quelles.
**L'ouvrir dans Power BI Desktop :** le visuel Deneb (les graphiques sur mesure) est installé automatiquement depuis AppSource à l'ouverture (connexion requise). Il n'est pas embarqué dans le dépôt.

<img src="assets/h-construit.svg" width="100%" alt="Comment c'est construit">

```mermaid
flowchart LR
    A[(OpenML<br/>678 013 contrats)] --> B[ingest.py]
    B --> C[(DuckDB)]
    C --> D[dbt<br/>staging + marts<br/>14 tests]
    D --> E[Modèles Python<br/>GLM · LightGBM]
    E --> F[export.py<br/>fichiers Parquet]
    D --> F
    F --> G[Power BI<br/>modèle en étoile + DAX]
    D --> H[site/export.py<br/>surface.json]
    H --> I[Site Three.js<br/>surface 3D]

    classDef donnees fill:#161B22,stroke:#30363D,color:#E6EDF3
    classDef calcul fill:#0D1117,stroke:#7EE787,color:#E6EDF3
    classDef rendu fill:#0D1117,stroke:#79C0FF,color:#E6EDF3
    class A,C donnees
    class B,D,E,F,H calcul
    class G,I rendu
```

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-0D1117?style=for-the-badge&logo=python&logoColor=79C0FF&labelColor=161B22">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-0D1117?style=for-the-badge&logo=duckdb&logoColor=79C0FF&labelColor=161B22">
  <img alt="dbt" src="https://img.shields.io/badge/dbt-0D1117?style=for-the-badge&logo=dbt&logoColor=79C0FF&labelColor=161B22">
  <img alt="GLM avec statsmodels" src="https://img.shields.io/badge/GLM_%C2%B7_statsmodels-0D1117?style=for-the-badge&labelColor=161B22">
  <img alt="LightGBM" src="https://img.shields.io/badge/LightGBM-0D1117?style=for-the-badge&labelColor=161B22">
  <img alt="Power BI et DAX" src="https://img.shields.io/badge/Power_BI_%C2%B7_DAX-0D1117?style=for-the-badge&logo=powerbi&logoColor=79C0FF&labelColor=161B22">
  <img alt="Three.js" src="https://img.shields.io/badge/Three.js-0D1117?style=for-the-badge&logo=threedotjs&logoColor=79C0FF&labelColor=161B22">
  <a href="https://github.com/souhail-elfahi/fremtpl2-insurance/actions/workflows/ci.yml"><img alt="CI GitHub Actions" src="https://img.shields.io/badge/CI-GitHub_Actions-0D1117?style=for-the-badge&logo=githubactions&logoColor=7EE787&labelColor=161B22"></a>
</p>

Chaque étape lit la précédente, rien n'est saisi à la main. Les chiffres du site et du rapport viennent des mêmes Parquet, et les 14 tests dbt signalent toute dérive des données.

<img src="assets/h-plus.svg" width="100%" alt="Pour aller plus loin">

**Lire.** La [note tarifaire](reports/note_tarifaire.md) tient en une page : le tarif proposé et ses limites. L'[analyse détaillée](docs/analyse_detaillee.md) reprend le procès des hypothèses, l'écrêtement des gros sinistres, les limites et le registre des décisions. Les rapports de modélisation sont dans [`reports/`](reports) : [fréquence](reports/freq_glm.md), [coût](reports/sev_glm.md), [prime pure](reports/pure_premium.md), [évaluation](reports/evaluate.md), [LightGBM](reports/lgbm.md).

**Ouvrir le rapport Power BI.** Il faut Power BI Desktop (Windows) avec les aperçus « Power BI Project (.pbip) » et « PBIR » activés. Ouvrez [`powerbi/freMTPL2.pbip`](powerbi/freMTPL2.pbip). Si les tables restent vides, pointez le paramètre `DossierDonnees` vers votre dossier `powerbi\data\` (Accueil > Transformer les données > Modifier les paramètres), puis cliquez sur Actualiser. Le détail du modèle est dans le [guide](powerbi/GUIDE.md).

**Relancer le site.** Son code est dans [`site/`](site) et un workflow GitHub Pages ([`pages.yml`](.github/workflows/pages.yml)) le publie à chaque fusion sur `main`. Il n'a rien à compiler :

```powershell
.venv\Scripts\python.exe -m http.server 8000 --directory site
```

Ouvrez ensuite <http://localhost:8000>. Pour régénérer ses données : `.venv\Scripts\python.exe site\export.py`.

**Tout reproduire.** Dans PowerShell, depuis la racine. Le chargement demande internet.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe ingest.py
.venv\Scripts\dbt.exe run
.venv\Scripts\dbt.exe test
.venv\Scripts\python.exe powerbi\export.py
.venv\Scripts\python.exe powerbi\export_scores.py
```

Les modèles ont chacun leur script dans [`modeling/`](modeling) ; la liste complète des commandes est dans l'[analyse détaillée](docs/analyse_detaillee.md#reproduire).

| Dossier | Contenu |
|---|---|
| [`models/`](models) · [`tests/`](tests) | transformations dbt (staging, marts) et leurs tests |
| [`analyses/`](analyses) · [`checks.py`](checks.py) | indicateurs SQL et audit qualité en lecture seule |
| [`modeling/`](modeling) · [`reports/`](reports) | GLM, LightGBM, évaluation et leurs rapports |
| [`powerbi/`](powerbi) | export Parquet, modèle sémantique, rapport `.pbip`, générateur des pages |
| [`docs/`](docs) | analyse détaillée et registre de décisions |
