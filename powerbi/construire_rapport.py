"""Construit les quatre pages du rapport Power BI (PBIR) : Synthèse, Segments, GLM ou LightGBM, Qualité des données.

Tout est généré : on relance le script, on ne retouche pas les JSON à la main.
    .venv\\Scripts\\python.exe powerbi\\construire_rapport.py            (depuis la racine du dépôt)
Écrit : thème, fonds (SVG + PNG 2x via Edge), pages, visuels, report.json. Les conventions communes sont dans gabarit.py.
Puis, dans Power BI Desktop : fermer le rapport, le rouvrir, et Actualiser (nouvelle colonne et nouvelles tables du modèle).
"""
import json, shutil, subprocess, sys
from pathlib import Path
from gabarit import *

THEME_FICHIER = "freMTPL2_sombre.json"
OUT = RAC / "maquette" / "v3"          # SVG des fonds, spécifications Deneb, éléments natifs (pour le contrôle local)

PAGES = []

def page(nom, onglet, rails, halo=None, lueur=None, jauges=()):
    p = Page(nom, onglet, f"fond_{nom}.png", rails); p.jauges = jauges; PAGES.append((p, halo, lueur)); return p

# ---------- aides de composition ----------
def rail_zone(p, x=802, w=222):
    """Rail « ZONE » : mot + liste déroulante, même ligne (y=52) et même hauteur (40) que les autres rails."""
    p.liste_deroulante("filtre_zone", "dim_zone", "zone", x + 62, 55, w - 66)
    return [(x + 17, 77, "ZONE")]

def kpis(p, defs):
    for i, d in enumerate(defs):
        kpi_cellule(p, d["nom"], i, d["lib"], d.get("cn", INK3), d.get("on", 1), d["champs"], d["val"], d.get("fill", INK), d["sens"], d["mention"], d.get("jauge"), d.get("att"))

# =====================================================================================================================
# 1. SYNTHÈSE
# =====================================================================================================================
def synthese():
    p = page("synthese", "Synthèse", [(802, 170), (988, 252)], halo=2, lueur=(0, 394), jauges=(3, 4))
    # rails resserrés : la liste de zone tient dans 104 px ; les deux tuiles A et B ont 146 px (une tuile ~54 px + marges)
    etiq = rail_zone(p, 802, 170) + [(1002, 77, "HYPOTHÈSE")]
    p.tuiles_hypothese("choix_hypothese", 1090, 55, 146)
    titre = f"(abs(datum.part-0.25)<0.03?'Un sinistre sur quatre n\\'a pas de montant.':{e_pct('datum.part')}+' des sinistres n\\'ont pas de montant.')"
    sous = f"'Prime pure par contrat, montants bruts : '+{e_int('datum.pa')}+' si les manquants valent 0 (A), '+{e_int('datum.pb')}+' s\\'ils coûtent comme les autres (B).'"
    entete(p, "SYNTHÈSE · FREMTPL2", titre, sous, [mesure("Part des sinistres sans montant", "part"), mesure("Prime pure A", "pa"), mesure("Prime pure B", "pb")], etiq)
    h = mesure("Hypothèse active", "h")
    kpis(p, [
        dict(nom="kpi_contrats", lib="CONTRATS", champs=[mesure("Contrats", "v")], val=e_int("datum.v"), sens=["contrats d'assurance auto"], mention=M_SANS),
        dict(nom="kpi_frequence", lib="FRÉQUENCE", champs=[mesure("Fréquence", "v")], val=e_pct("datum.v"), sens=["sinistres par année", "d'exposition"], mention=M_SANS),
        dict(nom="kpi_sans_montant", lib="SANS MONTANT", cn=INK, on=.8, champs=[mesure("Part des sinistres sans montant", "v")], val=e_pct("datum.v"), fill=CYAN,
             sens=["des sinistres,", "coût inconnu"], mention=M_SANS),
        dict(nom="kpi_prime_a", lib="PRIME PURE A", cn=A, on=.8, champs=[mesure("Prime pure A", "v"), mesure("Prime pure B", "pb"), h], val=e_int("datum.v"), fill=A,
             sens=["si les manquants", "valent 0"], mention=M_BRUT, jauge="datum.v/datum.pb", att="datum.h=='B'?0.3:1"),
        dict(nom="kpi_prime_b", lib="PRIME PURE B", cn=B, on=.8, champs=[mesure("Prime pure B", "v"), mesure("Prime pure A", "pa"), h], val=e_int("datum.v"), fill=B,
             sens=["s'ils coûtent comme les", "=" + f"'autres, +'+{e_int('datum.v-datum.pa')}"], mention=M_BRUT, jauge="1", att="datum.h=='A'?0.3:1"),
    ])
    cible = {"name": "cible", "source": "dataset", "transform": [{"type": "filter", "expr": "datum.age=='18-25'"}]}
    rel = "data('cible')[0].rel"
    titre_carte(p, "titre_gauche", 0, "ÂGE DU CONDUCTEUR",
                f"=({rel}>=1.05?'Les 18-25 ans sinistrent '+{e_d1(rel)}:'Les 18-25 ans sinistrent')",
                f"=({rel}>=1.05?'fois plus que la moyenne.':'autant que la moyenne.')",
                [colonne("dim_age_conducteur", "tranche_age", "age"), mesure("Fréquence relative", "rel")], [{"name": "dataset"}, cible], mention_txt="Fréquence : montants sans objet")
    barres(p, "barres_age", 0, [colonne("dim_age_conducteur", "tranche_age", "k"), mesure("Fréquence", "v"), mesure("Fréquence relative", "rel")],
           e_pct("datum.v"), "datum.k=='18-25'", M_SANS, texte_barre=e_fois("datum.rel"))
    neuf = "(data('neuf').length>0&&data('neuf')[0].r>=ext[1])"
    donnees = [{"name": "dataset"}, {"name": "rat", "source": "dataset", "transform": [{"type": "formula", "as": "r", "expr": "datum.pb/datum.pa"}, {"type": "extent", "field": "r", "signal": "ext"}]},
               {"name": "neuf", "source": "rat", "transform": [{"type": "filter", "expr": "datum.k=='0'"}]}]
    titre_carte(p, "titre_droite", 1, "LE DOUTE SUR LES MONTANTS", f"=({neuf}?'Le doute se concentre sur':'Le doute varie selon')",
                f"=({neuf}?'les véhicules neufs.':'l\\'âge du véhicule.')",
                [colonne("dim_age_vehicule", "tranche_age_vehicule", "k"), mesure("Prime pure A plafonnée", "pa"), mesure("Prime pure B plafonnée", "pb")], donnees, mention_txt=M_PLAFONNE)
    dumbbell(p, "dumbbell", 1, [colonne("dim_age_vehicule", "tranche_age_vehicule", "k"), mesure("Prime pure A plafonnée", "pa"), mesure("Prime pure B plafonnée", "pb"), h],
             "(datum.k=='0'?'Neuf':datum.k+' ans')", "datum.k=='0'", M_PLAFONNE, att_a="datum.h=='B'?0.28:1", att_b="datum.h=='A'?0.28:1")
    p.note_source("Source : freMTPL2 (OpenML) · prime pure hors chargements, unité monétaire de la source. Montants bruts (KPI, sous-titre), plafonnés au p99 (graphique A → B).")

# =====================================================================================================================
# 2. SEGMENTS
# =====================================================================================================================
def segments():
    rails = [(646, 172), (830, 196), (1038, 202)]
    p = page("segments", "Segments", rails)
    p.liste_deroulante("filtre_zone", "dim_zone", "zone", 702, 55, 112)
    p.liste_deroulante("filtre_region", "dim_region", "region", 902, 55, 118)
    p.liste_deroulante("filtre_marque", "dim_marque", "marque", 1116, 55, 116)
    etiq = [(660, 77, "ZONE"), (844, 77, "RÉGION"), (1052, 77, "MARQUE")]
    sous = f"{e_int('datum.n')}+' contrats dans la sélection, fréquence '+{e_pct('datum.f')}+' par année d\\'exposition.'"
    entete(p, "SEGMENTS · FREMTPL2", "'Où le risque se concentre.'", sous, [mesure("Contrats", "n"), mesure("Fréquence", "f")], etiq)
    kpis(p, [
        dict(nom="kpi_contrats", lib="CONTRATS", champs=[mesure("Contrats", "v")], val=e_int("datum.v"), sens=["contrats dans", "la sélection"], mention=M_SANS),
        dict(nom="kpi_exposition", lib="EXPOSITION", champs=[mesure("Exposition", "v")], val=e_int("datum.v"), sens=["années d'exposition,", "plafonnées à 1 par contrat"], mention=M_SANS),
        dict(nom="kpi_sinistres", lib="SINISTRES", champs=[mesure("Sinistres", "v")], val=e_int("datum.v"), sens=["sinistres déclarés"], mention=M_SANS),
        dict(nom="kpi_frequence", lib="FRÉQUENCE", champs=[mesure("Fréquence", "v")], val=e_pct("datum.v"), sens=["sinistres par année", "d'exposition"], mention=M_SANS),
        dict(nom="kpi_relative", lib="VS PORTEFEUILLE", cn=INK, on=.8, champs=[mesure("Fréquence relative", "v")], val=e_fois("datum.v"), fill=CYAN,
             sens=["fréquence rapportée", "au portefeuille entier"], mention=M_SANS),
    ])
    titre_carte(p, "titre_gauche", 0, "BONUS-MALUS × ÂGE", "Âge et bonus-malus,", "où la fréquence grimpe.",
                [colonne("dim_age_conducteur", "tranche_age", "k", actif=False), mesure("Fréquence", "v")], mention_txt=M_SANS)
    carte_chaleur(p, "chaleur", 0, [colonne("dim_bonusmalus", "tranche_bonusmalus", "r"), colonne("dim_age_conducteur", "tranche_age", "c"), mesure("Fréquence", "v")], M_SANS,
                   lignes=["50", "51-75", "76-100", ">100"], colonnes=["18-25", "26-35", "36-50", "51-65", "66+"])
    haut = {"name": "haut", "source": "dataset", "transform": [{"type": "joinaggregate", "fields": ["pb"], "ops": ["max"], "as": ["mx"]}, {"type": "filter", "expr": "datum.pb==datum.mx"}]}
    titre_carte(p, "titre_droite", 1, "PRIME PURE PAR ÂGE", "Le coût se concentre", "=data('haut').length>0?'chez les '+data('haut')[0].k+' ans.':''",
                [colonne("dim_age_conducteur", "tranche_age", "k"), mesure("Prime pure A plafonnée", "pa"), mesure("Prime pure B plafonnée", "pb")],
                [{"name": "dataset"}, haut], droite=("HYPOTHÈSE", 376), mention_txt=M_PLAFONNE)
    p.tuiles_hypothese("choix_hypothese", 1068, 368, 140, 30)
    h = mesure("Hypothèse active", "h")
    dumbbell(p, "dumbbell", 1, [colonne("dim_age_conducteur", "tranche_age", "k"), mesure("Prime pure A plafonnée", "pa"), mesure("Prime pure B plafonnée", "pb"), h],
             "datum.k+' ans'", "datum.k=='18-25'", M_PLAFONNE, h=190, pas=30, att_a="datum.h=='B'?0.28:1", att_b="datum.h=='A'?0.28:1")
    p.note_source("Source : freMTPL2 (OpenML) · fréquences, KPI et carte de chaleur : montants sans objet ; prime pure par âge : montants plafonnés au p99, comme le site.")

# =====================================================================================================================
# 3. GLM OU LIGHTGBM
# =====================================================================================================================
def modeles():
    p = page("modeles", "GLM ou LightGBM", [(802, 222)])
    etiq = rail_zone(p)
    titre = "(datum.b>datum.g?'LightGBM classe mieux que le GLM.':'Le GLM classe aussi bien que LightGBM.')"
    sous = f"'Gini sur le test : GLM '+{e_d3('datum.g')}+', LightGBM '+{e_d3('datum.b')}+'. Un seul découpage train / test : l\\'écart reste fragile.'"
    entete(p, "GLM OU LIGHTGBM · FREMTPL2", titre, sous, [mesure("Gini GLM", "g"), mesure("Gini LightGBM Poisson", "b")], etiq)
    kpis(p, [
        dict(nom="kpi_observee", lib="PRIME OBSERVÉE", champs=[mesure("Prime observée test", "v")], val=e_int("datum.v"), sens=["hypothèse B (au hasard),", "jeu de test"], mention=M_BRUT),
        dict(nom="kpi_glm", lib="PRIME PRÉDITE GLM", champs=[mesure("Prime prédite GLM", "v")], val=e_int("datum.v"), sens=["moyenne pondérée", "par l'exposition"], mention=M_BRUT),
        dict(nom="kpi_lgbm", lib="PRÉDITE LIGHTGBM", cn=INK, on=.8, champs=[mesure("Prime prédite LightGBM Poisson", "v")], val=e_int("datum.v"), fill=CYAN,
             sens=["Poisson × Gamma,", "jeu de test"], mention=M_BRUT),
        dict(nom="kpi_gini_glm", lib="GINI GLM", champs=[mesure("Gini GLM", "v")], val=e_d3("datum.v"), sens=["montants observés,", "manquants à 0"], mention=M_BRUT),
        dict(nom="kpi_gini_lgbm", lib="GINI LIGHTGBM", cn=INK, on=.8, champs=[mesure("Gini LightGBM Poisson", "v")], val=e_d3("datum.v"), fill=CYAN,
             sens=["Poisson × Gamma,", "jeu de test"], mention=M_BRUT),
    ])
    titre_carte(p, "titre_gauche", 0, "CLASSEMENT DES CONTRATS", "Qui classe le mieux", "les contrats ?", [colonne("scores_modeles", "modele", "k"), mesure("Gini", "v")], mention_txt=M_BRUT)
    barres(p, "barres_gini", 0, [colonne("scores_modeles", "modele", "k"), mesure("Gini", "v")], e_d3("datum.v"), "max", M_BRUT, label_w=172)
    titre_carte(p, "titre_droite", 1, "PRÉDIT ÷ OBSERVÉ PAR ÂGE", "Où les modèles", "se trompent-ils ?",
                [colonne("dim_age_conducteur", "tranche_age", "k", actif=False), mesure("Prédit / observé GLM", "r1")], mention_txt=M_BRUT)
    ecarts_modeles(p, "ecarts", 1, [colonne("dim_age_conducteur", "tranche_age", "k"), mesure("Prédit / observé GLM", "r1"), mesure("Prédit / observé LightGBM Poisson", "r2")], M_BRUT)
    p.note_source("Source : freMTPL2 (OpenML), jeu de test · primes et Gini : montants bruts, observé au hasard (B) ; le Gini est calculé sur tout le test, il ignore les filtres.")

# =====================================================================================================================
# 4. QUALITÉ DES DONNÉES
# =====================================================================================================================
def qualite():
    p = page("qualite", "Qualité des données", [(802, 222)])
    etiq = rail_zone(p)
    sous = f"{e_int('datum.sm')}+' sinistres sur '+{e_int('datum.s')}+' n\\'ont pas de montant.'"
    entete(p, "QUALITÉ DES DONNÉES · FREMTPL2", "'Ce que les données ne disent pas.'", sous, [mesure("Sinistres sans montant", "sm"), mesure("Sinistres", "s")], etiq)
    kpis(p, [
        dict(nom="kpi_sans_montant", lib="SANS MONTANT", champs=[mesure("Sinistres sans montant", "v")], val=e_int("datum.v"), sens=["sinistres déclarés", "sans coût connu"], mention=M_SANS),
        dict(nom="kpi_part", lib="PART DES SINISTRES", cn=INK, on=.8, champs=[mesure("Part des sinistres sans montant", "v")], val=e_pct("datum.v"), fill=CYAN,
             sens=["des sinistres,", "coût inconnu"], mention=M_SANS),
        dict(nom="kpi_contrats", lib="CONTRATS SINISTRÉS", champs=[mesure("Part des contrats sinistrés sans montant", "v")], val=e_pct("datum.v"), sens=["des contrats sinistrés,", "sans montant"], mention=M_SANS),
        dict(nom="kpi_plafonnee", lib="EXPOSITION PLAFONNÉE", champs=[mesure("Contrats à exposition plafonnée", "v")], val=e_int("datum.v"), sens=["contrats dont l'exposition", "dépassait 1 an"], mention=M_SANS),
        dict(nom="kpi_orphelins", lib="SINISTRES ORPHELINS", champs=[mesure("Lignes de sinistres orphelines", "v")], val=e_int("datum.v"), sens=["lignes de sinistres", "sans contrat"], mention=M_SANS),
    ])
    neuf = {"name": "neuf", "source": "dataset", "transform": [{"type": "filter", "expr": "datum.k=='0'"}]}
    titre_carte(p, "titre_gauche", 0, "ÂGE DU VÉHICULE", "Pour les véhicules neufs,", "=data('neuf').length>0?" + e_pct("1-data('neuf')[0].v") + "+' des montants manquent.':''",
                [colonne("dim_age_vehicule", "tranche_age_vehicule", "k"), mesure("Part des sinistres chiffrés", "v")], [{"name": "dataset"}, neuf], mention_txt="Part de sinistres : montants sans objet")
    barres(p, "barres_chiffres", 0, [colonne("dim_age_vehicule", "tranche_age_vehicule", "k"), mesure("Part des sinistres chiffrés", "v")], e_pct("datum.v"), "datum.k=='0'",
           "Part de sinistres chiffrés : montants sans objet", label_expr="(datum.k=='0'?'Neuf':datum.k+' ans')")
    titre_carte(p, "titre_droite", 1, "REGISTRE DE QUALITÉ", "Ce que le registre", "de qualité signale.",
                [colonne("qualite_donnees", "sujet", "s"), colonne("qualite_donnees", "mesure", "m"), colonne("qualite_donnees", "valeur", "v")], mention_txt="Comptages et parts : montants sans objet")
    liste_texte(p, "registre", 1, [colonne("qualite_donnees", "sujet", "s"), colonne("qualite_donnees", "mesure", "m"), colonne("qualite_donnees", "valeur", "v")],
                "Comptages et parts du registre : montants sans objet")
    p.note_source("Source : freMTPL2 (OpenML) · registre de qualité du dépôt · aucun montant plafonné sur cette page : comptages et parts.")

# =====================================================================================================================
# écriture
# =====================================================================================================================
def ecrire_page(p, halo, lueur):
    (OUT).mkdir(parents=True, exist_ok=True)
    (OUT / f"fond_{p.nom}.svg").write_text(fond_svg(p.rails, halo, lueur, p.jauges), encoding="utf-8")
    pj = DEF / "pages" / p.nom / "page.json"
    d = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.5.0/schema.json",
        "name": p.nom, "displayName": p.titre, "displayOption": "FitToPage", "height": 720, "width": 1280}
    nom_img = f"fond_{p.nom}.png"
    d["objects"] = {"background": props(image={"image": {"name": lit(nom_img), "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": nom_img}}},
                                                          "scaling": lit("Fit")}}, transparency=lit(0)),
                    "outspace": props(color=solid(BG))}
    ecrire(pj, d)

def main():
    for f in (synthese, segments, modeles, qualite):
        f()
    # l'ancien contenu des pages est remplacé
    for p, halo, lueur in PAGES:
        if (p.dir / "visuals").exists(): pass
    ecrire(RES / THEME_FICHIER, theme()); ecrire(RAC / "theme_sombre.json", theme())
    for p, halo, lueur in PAGES: ecrire_page(p, halo, lueur)
    # PNG 2x des fonds (Edge headless) : Power BI prend l'image, le SVG reste la source
    noms = ",".join(f"fond_{p.nom}" for p, _, _ in PAGES)
    r = subprocess.run(["node", str(RAC / "outils" / "svg_vers_png.mjs"), str(OUT), str(RES), "2", noms], capture_output=True, text=True)
    if r.returncode: print("PNG non produits :", r.stderr.strip() or r.stdout.strip()); sys.exit(1)
    for p, _, _ in PAGES: (RES / f"fond_{p.nom}@2x.png").replace(RES / f"fond_{p.nom}.png")
    # report.json : thème et images
    pr = DEF / "report.json"; rep = json.loads(pr.read_text(encoding="utf-8"))
    rep["themeCollection"]["customTheme"]["name"] = THEME_FICHIER
    items = [i for i in rep["resourcePackages"] if i["name"] == "RegisteredResources"][0]["items"]
    items[:] = [{"name": THEME_FICHIER, "path": THEME_FICHIER, "type": "CustomTheme"}] + [{"name": f"fond_{p.nom}.png", "path": f"fond_{p.nom}.png", "type": "Image"} for p, _, _ in PAGES]
    ecrire(pr, rep)
    for ancien in list(RES.glob("freMTPL2_sobre.json")) + list(RES.glob("fond_synthese.png.bak")): ancien.unlink()
    # export pour le contrôle local (specs Deneb, éléments natifs)
    OUT.mkdir(parents=True, exist_ok=True)
    export = {p.nom: {"specs": p.specs, "natifs": p.natifs} for p, _, _ in PAGES}
    (OUT / "specs_deneb.json").write_text(json.dumps(export, ensure_ascii=False), encoding="utf-8")
    for p, _, _ in PAGES: print(f"{p.nom:10} {len(p.visuels):2} visuels : {', '.join(p.visuels)}")

if __name__ == "__main__":
    # on prépare les dossiers : suppression des anciens visuels et signets (remplacés)
    for nom in ("synthese", "segments", "modeles", "qualite"):
        v = DEF / "pages" / nom / "visuals"
        if v.exists(): shutil.rmtree(v)
    if (DEF / "bookmarks").exists(): shutil.rmtree(DEF / "bookmarks")
    sys.path.insert(0, str(RAC))
    main()
