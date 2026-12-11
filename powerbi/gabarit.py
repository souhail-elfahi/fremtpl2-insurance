"""Bibliothèque commune du générateur de rapport : tokens du site, aides PBIR, aides Vega (Deneb), fond SVG, thème.

Les pages (construire_rapport.py) n'écrivent aucun JSON à la main : elles appellent les fonctions d'ici.
Conventions héritées par toutes les pages :
  - segments (zone, région, marque) = liste déroulante dans le rail du bandeau ;
  - choix d'hypothèse A | B = segment natif sur la table Hypothese ; aucune sélection = vue neutre ; la mesure
    « Hypothèse active » est lue par les visuels Deneb qui atténuent l'hypothèse non choisie ;
  - chaque visuel Deneb porte une mention : « Montants plafonnés (p99) », « Montants bruts » ou « sans objet » ;
  - les chiffres viennent des mesures DAX (_Mesures) : le seul texte saisi est du vocabulaire, jamais un chiffre.
"""
import json
from pathlib import Path

RAC = Path(__file__).resolve().parent
RAP = RAC / "freMTPL2.Report"
DEF = RAP / "definition"
RES = RAP / "StaticResources" / "RegisteredResources"
SCHEMA_VISUEL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.8.0/schema.json"
DENEB = "deneb7E15AEF80B9E4D4F8E12924291ECE89A"

# ---------- tokens (site/style.css) ----------
BG, INK, INK2, INK3 = "#0B0E13", "#EEF2F7", "#A3ADBD", "#6B7588"
CYAN, A, B = "#36C5F0", "#4C7DFF", "#FF4D4D"
LIGNE = "rgba(255,255,255,.08)"
VERRE = "rgba(15,19,26,.62)"
# Familles EXACTES exposées par Windows pour les .ttf statiques installés (InstalledFontCollection)
SORA6, INTER4, INTER5, INTER6 = "Sora SemiBold", "Inter", "Inter Medium", "Inter SemiBold"
REPLI = "Segoe UI, sans-serif"
def fam(nom): return f"{nom}, {REPLI}"
# Sans interlettrage négatif (absent de Vega et de Power BI), Sora SemiBold est ~6 % plus large que sur le site
TITRE_PAGE, TITRE_CARTE = 35.2, 30
PX_PT = 0.75      # Power BI mesure les polices en points

# ---------- mentions (« plafonné / non plafonné » sur chaque visuel) ----------
M_PLAFONNE = "Montants plafonnés (p99)"
M_BRUT = "Montants bruts"
M_SANS = "Montants : sans objet"

# ---------- géométrie commune (px, page 1280x720), identique à la maquette validée ----------
STRIP = dict(x=40, y=132, w=1200, h=190)
CELL_W, CELL_H, CELL_X0, CELL_Y = 236.8, 174, 48, 140
CARD_Y, CARD_H, CARD_W = 338, 352, 588
CARDS_X = (40, 652)
CT_Y, CT_H, CH_Y = 370, 105, 489
CONT_W = 524

# ---------- aides PBIR ----------
def L(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return f"{v}D"
    return "'" + str(v).replace("'", "''") + "'"
def lit(v): return {"expr": {"Literal": {"Value": L(v)}}}
def solid(hexa): return {"solid": {"color": lit(hexa)}}
def props(**kw): return [{"properties": kw}]

CONTENEUR = {   # transparent, sans bordure, ombre, en-tête, marge ni titre : seul le fond dessine le « verre »
    "border": props(show=lit(False)), "dropShadow": props(show=lit(False)), "background": props(show=lit(False)),
    "visualHeader": props(show=lit(False)), "title": props(show=lit(False)),
    "padding": props(top=lit(0), bottom=lit(0), left=lit(0), right=lit(0)),
}
def mesure(nom, alias):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Mesures"}}, "Property": nom}},
            "queryRef": f"_Mesures.{nom}", "nativeQueryRef": nom, "displayName": alias}
def colonne(entite, prop, alias, actif=True):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entite}}, "Property": prop}},
         "queryRef": f"{entite}.{prop}", "nativeQueryRef": prop, "displayName": alias}
    if actif: p["active"] = True
    return p

def ecrire(chemin, contenu):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# ---------- Vega : formats français indépendants de la locale du poste ----------
NB = " "
def e_int(x):
    return f"(round({x})>=1000?floor(round({x})/1000)+'{NB}'+pad(''+(round({x})%1000),3,'0','left'):''+round({x}))"
def e_d1(x): return f"(floor(round(({x})*10)/10)+','+(round(({x})*10)%10))"
def e_d3(x): return f"(floor(round(({x})*1000)/1000)+','+pad(''+(round(({x})*1000)%1000),3,'0','left'))"
def e_pct(x): return f"({e_d1(f'({x})*100')}+'{NB}%')"
def e_fois(x): return f"('×'+{e_d1(x)})"

def txt(x, y, contenu, police, taille, couleur, align="left", opacite=1, source="dataset", poids="normal", litteral=False):
    enc = {"x": {"value": x}, "y": {"value": y}, "fill": {"value": couleur}, "font": {"value": fam(police)}, "fontSize": {"value": taille},
           "fontWeight": {"value": poids}, "align": {"value": align}, "baseline": {"value": "alphabetic"},
           "fillOpacity": opacite if isinstance(opacite, dict) else {"value": opacite}}
    enc["text"] = {"value": contenu} if litteral else {"signal": contenu}
    return {"type": "text", "from": {"data": source}, "encode": {"update": enc}}

def mention(x, y, texte, align="left", source="dataset"):
    """Mention « plafonné / brut / sans objet » : micro-texte discret, même style sur tous les visuels."""
    return txt(x, y, texte, INTER4, 10.5, INK3, align=align, litteral=True, source=source)

def spec_vega(w, h, donnees, marks, scales=None, signals=None):
    s = {"$schema": "https://vega.github.io/schema/vega/v5.json", "width": w, "height": h, "padding": 0, "autosize": "none",
         "background": "transparent", "data": donnees, "marks": marks}
    if scales: s["scales"] = scales
    if signals: s["signals"] = signals
    return s


class Page:
    """Une page du rapport : enregistre ses visuels, ses éléments natifs (pour la simulation) et ses rails."""
    def __init__(self, nom, titre_onglet, fond_fichier, rails):
        self.nom, self.titre, self.fond, self.rails = nom, titre_onglet, fond_fichier, rails
        self.dir = DEF / "pages" / nom
        self.visuels, self.specs, self.natifs = {}, {}, []
        self.z = 0

    def poser(self, nom, x, y, w, h, visuel, conteneur=CONTENEUR):
        self.z += 1
        visuel = dict(visuel)
        visuel["visualContainerObjects"] = {**conteneur, **visuel.get("visualContainerObjects", {})}
        c = {"$schema": SCHEMA_VISUEL, "name": nom, "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z}, "visual": visuel}
        ecrire(self.dir / "visuals" / nom / "visual.json", c)
        self.visuels[nom] = c

    def deneb(self, nom, x, y, w, h, champs, spec):
        visuel = {"visualType": DENEB, "query": {"queryState": {"dataset": {"projections": champs}}},
                  "objects": {"vega": props(provider=lit("vega"), renderMode=lit("svg"),
                                            jsonSpec=lit(json.dumps(spec, ensure_ascii=False, separators=(",", ":"))),
                                            jsonConfig=lit("{}"), enableTooltips=lit(False), enableContextMenu=lit(False))}}
        self.poser(nom, x, y, w, h, visuel)
        self.specs[nom] = {"spec": spec, "x": x, "y": y, "w": w, "h": h, "champs": champs}

    # ----- natifs -----
    def liste_deroulante(self, nom, entite, colonne_, x, y, w, h=34):
        """Segment en liste déroulante, aucune sélection = toutes les valeurs (« Tout » : libellé natif de Power BI)."""
        police = props(fontFamily=lit(INTER5), fontSize=lit(round(14 * PX_PT, 2)), fontColor=solid(INK2), background=solid(BG))
        visuel = {"visualType": "slicer",
                  "query": {"queryState": {"Values": {"projections": [colonne(entite, colonne_, colonne_)]}}},
                  "objects": {"data": props(mode=lit("Dropdown")),
                              "selection": props(singleSelect=lit(False), selectAllCheckboxEnabled=lit(True)),
                              "header": props(show=lit(False)), "items": police,
                              "dropdown": props(borderColor=solid(BG), borderRadius=lit(17), accentBarShow=lit(False))},
                  "drillFilterOtherVisuals": True}
        self.poser(nom, x, y, w, h, visuel)
        self.natifs.append({"type": "liste", "nom": nom, "x": x, "y": y, "w": w, "h": h})

    def tuiles_hypothese(self, nom, x, y, w, h=34):
        """Choix A | B : deux tuiles. Aucune sélection = neutre ; cliquer la tuile active la désélectionne (retour au neutre)."""
        items = props(fontFamily=lit(INTER5), fontSize=lit(round(14 * PX_PT, 2)), fontColor=solid(INK2), background=solid(BG), outline=lit("None"))
        visuel = {"visualType": "slicer",
                  "query": {"queryState": {"Values": {"projections": [colonne("Hypothese", "Hypothese", "Hypothese")]}}},
                  "objects": {"data": props(mode=lit("Basic")), "general": props(orientation=lit(1)),
                              "selection": props(singleSelect=lit(False), selectAllCheckboxEnabled=lit(False)),
                              "header": props(show=lit(False)), "items": items},
                  "drillFilterOtherVisuals": True}
        self.poser(nom, x, y, w, h, visuel)
        self.natifs.append({"type": "tuiles", "nom": nom, "x": x, "y": y, "w": w, "h": h})

    def note_source(self, texte):
        para = {"textRuns": [{"value": texte, "textStyle": {"fontFamily": INTER4, "fontSize": f"{round(11.52 * PX_PT, 2)}pt", "color": INK3}}],
                "horizontalTextAlignment": "left"}
        self.poser("source", 40, 694, 1200, 20, {"visualType": "textbox", "objects": {"general": props(paragraphs=[para])}})


# ---------- visuels Deneb communs ----------
def kpi_cellule(page, nom, i, libelle, couleur_nom, opac_nom, champs, val_expr, val_fill, sens, mention_txt, jauge=None, att=None):
    """Une cellule de la bande KPI. att = expression Vega (sur datum) d'opacité pour atténuer l'hypothèse non choisie."""
    op = {"signal": att} if att else 1
    m = [txt(26, 40, libelle, INTER5, 11.52, couleur_nom, opacite={"signal": f"({att})*{opac_nom}"} if att else opac_nom, litteral=True),
         txt(26, 92, val_expr, INTER6, 46, val_fill, opacite=op)]
    for k, ligne in enumerate(sens):
        lit_ = not ligne.startswith("=")
        m.append(txt(26, 120 + 19 * k, ligne if lit_ else ligne[1:], INTER4, 13, INK2, litteral=lit_, opacite=op))
    if jauge:
        m.append({"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": 26}, "y": {"value": 150}, "height": {"value": 3}, "cornerRadius": {"value": 3}, "fill": {"value": val_fill},
            "fillOpacity": op if att else {"value": 1}, "width": {"signal": f"{CELL_W - 52}*({jauge})"}}}})
    m.append(mention(26, 168, mention_txt))
    page.deneb(nom, round(CELL_X0 + CELL_W * i, 1), CELL_Y, CELL_W, CELL_H, champs, spec_vega(CELL_W, CELL_H, [{"name": "dataset"}], m))


def entete(page, eyebrow, titre_expr, sous_expr, champs, etiquettes_rail):
    """Bandeau : étiquette, titre (Sora), sous-titre, mots des rails. etiquettes_rail = [(x_page, y_page, texte)]."""
    m = [txt(20, 20.5, eyebrow, INTER5, 11.52, CYAN, litteral=True),
         txt(0, 68, titre_expr, SORA6, TITRE_PAGE, INK),
         txt(0, 96, sous_expr, INTER4, 16, INK2)]
    for (x, y, t) in etiquettes_rail:
        m.append(txt(x - 40, y - 24, t, INTER5, 11.52, INK3, litteral=True))
    page.deneb("titres", 40, 24, 1200, 100, champs, spec_vega(1200, 100, [{"name": "dataset"}], m))


def titre_carte(page, nom, carte, etiquette, ligne1, ligne2, champs, donnees=None, droite=None, mention_txt=None):
    """Étiquette cyan + titre sur 2 lignes (Sora) d'une carte. ligne1/ligne2 : expressions Vega ou textes (préfixe « = » : expression).
    droite = (texte, x_relatif) : petit mot aligné à droite sur la ligne de l'étiquette (ex. « HYPOTHÈSE » devant les tuiles A|B)."""
    donnees = donnees or [{"name": "dataset"}]
    src = donnees[-1]["name"] if len(donnees) > 1 else "dataset"
    m = [txt(0, 13, etiquette, INTER5, 11.52, CYAN, litteral=True, source=src)]
    for k, l in enumerate((ligne1, ligne2)):
        lit_ = not l.startswith("=")
        m.append(txt(0, 60 + 36 * k, l if lit_ else l[1:], SORA6, TITRE_CARTE, INK, litteral=lit_, source=src))
    if droite: m.append(txt(droite[1], 13, droite[0], INTER5, 11.52, INK3, align="right", litteral=True, source=src))
    if mention_txt and not droite: m.append(txt(CONT_W, 13, mention_txt, INTER4, 10.5, INK3, align="right", litteral=True, source=src))
    page.deneb(nom, CARDS_X[carte] + 32, CT_Y, CONT_W, CT_H, champs, spec_vega(CONT_W, CT_H, donnees, m))


def barres(page, nom, carte, champs, v_fmt, cible, mention_txt, label_w=52, h=166, label_expr="datum.k", texte_barre=None):
    """Barres horizontales (style du site) ; champs = [clé « k », valeur « v »] ; cible = expression Vega sur datum, ou « max »."""
    X0 = label_w + 12
    WMAX = CONT_W - X0 - 54 - 12
    donnees = [{"name": "dataset", "transform": [{"type": "extent", "field": "v", "signal": "ext"}]}]
    cond = "datum.v==ext[1]" if cible == "max" else cible
    scales = [{"name": "y", "type": "band", "domain": {"data": "dataset", "field": "k"}, "range": [0, h - 16], "paddingInner": 10 / 32},
              {"name": "x", "type": "linear", "domain": {"data": "dataset", "field": "v"}, "range": [0, WMAX], "zero": True}]
    grad = {"gradient": "linear", "x1": 0, "y1": 0, "x2": 1, "y2": 0, "stops": [{"offset": 0, "color": "rgba(54,197,240,0.55)"}, {"offset": 1, "color": CYAN}]}
    yb = {"scale": "y", "field": "k", "band": 0.5, "offset": 0.5}
    def t(x, expr, police, taille, fill, align="left"):
        return {"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": x}, "y": yb, "baseline": {"value": "middle"}, "align": {"value": align}, "text": {"signal": expr},
            "font": {"value": fam(police)}, "fontSize": {"value": taille}, "fill": [{"test": cond, "value": fill[0]}, {"value": fill[1]}]}}}
    marks = [{"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
                 "x": {"value": X0}, "y": {"scale": "y", "field": "k"}, "height": {"scale": "y", "band": 1}, "width": {"scale": "x", "field": "v"},
                 "cornerRadius": {"value": 5}, "fill": [{"test": cond, "value": grad}, {"value": "rgba(255,255,255,0.14)"}]}}},
             t(0, label_expr, INTER4, 13, (INK, INK2)), t(CONT_W, v_fmt, INTER5, 13, (INK, INK), "right"),
             mention(0, h - 3, mention_txt)]
    if texte_barre:   # ex. « ×1,7 » écrit sur la barre cible, en couleur de fond
        marks.append({"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": X0 + 10}, "y": yb, "baseline": {"value": "middle"}, "text": {"signal": f"({cond}?{texte_barre}:'')"},
            "font": {"value": fam(INTER4)}, "fontWeight": {"value": "bold"}, "fontSize": {"value": 13}, "fill": {"value": BG}}}})
    page.deneb(nom, CARDS_X[carte] + 32, CH_Y, CONT_W, h, champs, spec_vega(CONT_W, h, donnees, marks, scales))


def dumbbell(page, nom, carte, champs, label_expr, emph, mention_txt, h=166, att_a=None, att_b=None, pas=34):
    """Haltères A -> B (styles du site). champs = [clé « k », « pa », « pb », (« h » = Hypothèse active)].
    att_a / att_b : expressions Vega d'opacité de chaque extrémité (atténuation de l'hypothèse non choisie)."""
    X0, WP = 64, 392
    donnees = [{"name": "dataset", "transform": [{"type": "window", "ops": ["row_number"], "as": ["i"]}]}]
    scales = [{"name": "x", "type": "linear", "domain": {"data": "dataset", "field": "pb"}, "range": [0, WP * 0.92], "zero": True}]
    cy = f"(26+(datum.i-1)*{pas}+13)"
    oa = {"signal": att_a or "1"}; ob = {"signal": att_b or "1"}
    def halo(champ, c, op):
        return {"type": "symbol", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"signal": f"{X0}+scale('x',datum.{champ})"}, "y": {"signal": cy}, "size": {"value": 1024}, "shape": {"value": "circle"}, "fillOpacity": op,
            "fill": {"value": {"gradient": "radial", "x1": .5, "y1": .5, "r1": 0, "x2": .5, "y2": .5, "r2": .5,
                               "stops": [{"offset": 0, "color": c + "CC"}, {"offset": .4, "color": c + "40"}, {"offset": 1, "color": c + "00"}]}}}}}
    def point(champ, c, op):
        return {"type": "symbol", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"signal": f"{X0}+scale('x',datum.{champ})"}, "y": {"signal": cy}, "size": {"value": 144}, "shape": {"value": "circle"}, "fill": {"value": c}, "fillOpacity": op}}}
    lien = {"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
        "x": {"signal": f"{X0}+scale('x',datum.pa)"}, "x2": {"signal": f"{X0}+scale('x',datum.pb)"},
        "y": {"signal": f"{cy}-({emph}?1.5:1)"}, "height": {"signal": f"({emph})?3:2"}, "cornerRadius": {"value": 1},
        "fill": [{"test": emph, "value": INK}, {"value": "rgba(255,255,255,0.22)"}],
        "fillOpacity": {"signal": f"({att_a or '1'})*0.5+({att_b or '1'})*0.5" if (att_a or att_b) else "1"}}}}
    def t(x, expr, police, taille, fill, align="left"):
        return {"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": x}, "y": {"signal": cy}, "baseline": {"value": "middle"}, "align": {"value": align}, "text": {"signal": expr},
            "font": {"value": fam(police)}, "fontSize": {"value": taille}, "fill": fill}}}
    def ent(x, texte, fill, align="left", poids="normal", police=INTER5):
        return {"type": "text", "encode": {"update": {"x": {"value": x}, "y": {"value": 6}, "baseline": {"value": "middle"}, "align": {"value": align},
                "text": {"value": texte}, "font": {"value": fam(police)}, "fontSize": {"value": 11.52}, "fontWeight": {"value": poids}, "fill": {"value": fill}}}}
    marks = [lien, halo("pa", A, oa), halo("pb", B, ob), point("pa", A, oa), point("pb", B, ob),
             t(0, label_expr, INTER4, 13, [{"test": emph, "value": INK}, {"value": INK2}]),
             t(CONT_W, e_fois("datum.pb/datum.pa"), INTER5, 13, [{"test": emph, "value": INK}, {"value": INK2}], "right"),
             ent(X0, "A", A, poids="bold", police=INTER6), ent(X0 + 12, "MANQUANTS À 0", INK3), ent(X0 + 118, "B", B, poids="bold", police=INTER6),
             ent(X0 + 130, "AU HASARD", INK3), ent(CONT_W, "B ÷ A", INK3, "right"), mention(0, h - 3, mention_txt)]
    page.deneb(nom, CARDS_X[carte] + 32, CH_Y, CONT_W, h, champs, spec_vega(CONT_W, h, donnees, marks, scales))


def ecarts_modeles(page, nom, carte, champs, mention_txt, h=190, pas=30):
    """Prédit / observé par tranche : deux points (GLM en encre, LightGBM en cyan) sur un axe centré sur 1 (calibration parfaite)."""
    X0, WP = 64, 392
    donnees = [{"name": "dataset", "transform": [{"type": "window", "ops": ["row_number"], "as": ["i"]}]}]
    scales = [{"name": "x", "type": "linear", "domain": [0.6, 1.6], "range": [0, WP]}]
    cy = f"(26+(datum.i-1)*{pas}+13)"
    def pt(champ, c, rayon_aire):
        return {"type": "symbol", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"signal": f"{X0}+scale('x',datum.{champ})"}, "y": {"signal": cy}, "size": {"value": rayon_aire}, "shape": {"value": "circle"}, "fill": {"value": c}}}}
    halo = {"type": "symbol", "from": {"data": "dataset"}, "encode": {"update": {
        "x": {"signal": f"{X0}+scale('x',datum.r2)"}, "y": {"signal": cy}, "size": {"value": 1024}, "shape": {"value": "circle"},
        "fill": {"value": {"gradient": "radial", "x1": .5, "y1": .5, "r1": 0, "x2": .5, "y2": .5, "r2": .5,
                           "stops": [{"offset": 0, "color": CYAN + "CC"}, {"offset": .4, "color": CYAN + "40"}, {"offset": 1, "color": CYAN + "00"}]}}}}}
    lien = {"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
        "x": {"signal": f"{X0}+scale('x',min(datum.r1,datum.r2))"}, "x2": {"signal": f"{X0}+scale('x',max(datum.r1,datum.r2))"},
        "y": {"signal": f"{cy}-1"}, "height": {"value": 2}, "fill": {"value": "rgba(255,255,255,0.22)"}}}}
    ref = {"type": "rule", "encode": {"update": {"x": {"signal": f"{X0}+scale('x',1)"}, "y": {"value": 22}, "y2": {"value": h - 24},
           "stroke": {"value": "rgba(255,255,255,0.22)"}, "strokeDash": {"value": [3, 3]}}}}
    def t(x, expr, police, taille, fill, align="left"):
        return {"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": x}, "y": {"signal": cy}, "baseline": {"value": "middle"}, "align": {"value": align}, "text": {"signal": expr},
            "font": {"value": fam(police)}, "fontSize": {"value": taille}, "fill": {"value": fill}}}}
    def ent(x, texte, fill, align="left", police=INTER5):
        return {"type": "text", "encode": {"update": {"x": {"value": x}, "y": {"value": 6}, "baseline": {"value": "middle"}, "align": {"value": align},
                "text": {"value": texte}, "font": {"value": fam(police)}, "fontSize": {"value": 11.52}, "fill": {"value": fill}}}}
    marks = [ref, lien, halo, pt("r1", INK, 144), pt("r2", CYAN, 144),
             t(0, "datum.k", INTER4, 13, INK2), t(CONT_W, e_d3("datum.r2"), INTER5, 13, CYAN, "right"),
             ent(X0, "GLM", INK, police=INTER6), ent(X0 + 44, "LIGHTGBM", CYAN, police=INTER6), ent(X0 + WP * 0.4 + 40, "1 = PRÉDIT ÉGAL À L'OBSERVÉ", INK3),
             ent(CONT_W, "LIGHTGBM", INK3, "right"), mention(0, h - 3, mention_txt)]
    page.deneb(nom, CARDS_X[carte] + 32, CH_Y, CONT_W, h, champs, spec_vega(CONT_W, h, donnees, marks, scales))


def carte_chaleur(page, nom, carte, champs, mention_txt, lignes, colonnes, h=166):
    """Carte de chaleur lignes x colonnes ; champs = [ligne « r », colonne « c », valeur « v »] ; couleur = du fond vers le cyan."""
    LAB, HEAD, GAP = 64, 18, 4
    W = CONT_W
    donnees = [{"name": "dataset", "transform": [{"type": "extent", "field": "v", "signal": "ext"}]}]
    scales = [{"name": "x", "type": "band", "domain": colonnes, "range": [LAB, W], "paddingInner": GAP / ((W - LAB) / 5)},
              {"name": "y", "type": "band", "domain": lignes, "range": [HEAD, h - 20], "paddingInner": 0.12},
              {"name": "couleur", "type": "linear", "domain": [0, {"signal": "ext[1]"}], "range": ["#161D27", CYAN], "interpolate": "rgb", "clamp": True}]
    cell = {"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
        "x": {"scale": "x", "field": "c"}, "y": {"scale": "y", "field": "r"}, "width": {"scale": "x", "band": 1}, "height": {"scale": "y", "band": 1},
        "cornerRadius": {"value": 5}, "fill": {"scale": "couleur", "field": "v"}}}}
    def t(x, y, expr, police, taille, fill, align="center"):
        return {"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": x, "y": y, "baseline": {"value": "middle"}, "align": {"value": align}, "text": {"signal": expr},
            "font": {"value": fam(police)}, "fontSize": {"value": taille}, "fill": fill}}}
    marks = [cell,
             t({"scale": "x", "field": "c", "band": 0.5}, {"scale": "y", "field": "r", "band": 0.5}, e_pct("datum.v"), INTER5, 13,
               [{"test": "datum.v>0.55*ext[1]", "value": BG}, {"value": INK}]),
             t({"scale": "x", "field": "c", "band": 0.5}, {"value": 6}, "datum.c", INTER5, 11.52, {"value": INK3}),
             t({"value": 0}, {"scale": "y", "field": "r", "band": 0.5}, "datum.r", INTER4, 13, {"value": INK2}, "left"),
             mention(0, h - 3, mention_txt)]
    page.deneb(nom, CARDS_X[carte] + 32, CH_Y, W, h, champs, spec_vega(W, h, donnees, marks, scales))


def liste_texte(page, nom, carte, champs, mention_txt, h=166, lignes=9):
    """Liste « libellé ... valeur » (registre qualité) ; champs = [sujet « s », mesure « m », valeur « v »]."""
    pas = (h - 18) / lignes
    donnees = [{"name": "dataset", "transform": [{"type": "window", "ops": ["row_number"], "as": ["i"]}]}]
    y = f"({pas}*(datum.i-1)+11)"
    lib = "slice(datum.s+' · '+datum.m,0,56)+(length(datum.s+' · '+datum.m)>56?'…':'')"
    valeur = f"(indexof(datum.m,'(%)')>=0?{e_d1('datum.v')}+'{NB}%':{e_int('datum.v')})"
    def t(x, expr, fill, align="left", police=INTER4):
        return {"type": "text", "from": {"data": "dataset"}, "encode": {"update": {
            "x": {"value": x}, "y": {"signal": y}, "baseline": {"value": "middle"}, "align": {"value": align}, "text": {"signal": expr},
            "font": {"value": fam(police)}, "fontSize": {"value": 12}, "fill": {"value": fill}}}}
    sep = {"type": "rect", "from": {"data": "dataset"}, "encode": {"update": {
        "x": {"value": 0}, "x2": {"value": CONT_W}, "y": {"signal": f"{y}+{pas / 2 - 0.5}"}, "height": {"value": 1}, "fill": {"value": LIGNE}}}}
    marks = [sep, t(0, lib, INK2), t(CONT_W, valeur, INK, "right", INTER5), mention(0, h - 3, mention_txt)]
    page.deneb(nom, CARDS_X[carte] + 32, CH_Y, CONT_W, h, champs, spec_vega(CONT_W, h, donnees, marks))


# ---------- fond SVG (halos, verre, ombres, lueur) ----------
def fond_svg(rails, halo_kpi=None, lueur_barre=None, jauges=()):
    """Fond d'une page 1280x720 : fond + halos du site, bandeau KPI et deux cartes en verre avec ombre, rails des contrôles.
    rails = [(x, largeur)] ; halo_kpi = indice de la cellule KPI clé ; lueur_barre = (carte, largeur) sous la 1re barre."""
    W, H = 1280, 720
    def carte(x, y, w, h, r):
        return (f'<rect x="{x+10}" y="{y+30}" width="{w-20}" height="{h-20}" rx="{max(r-10,4)}" fill="#000" fill-opacity=".7" filter="url(#f-ombre)"/>'
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{VERRE}"/>'
                f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r-.5}" fill="none" stroke="{LIGNE}"/>')
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>'
         f'<radialGradient id="g-cyan" gradientUnits="userSpaceOnUse" cx="{.78*W}" cy="{.52*H}" r="1" gradientTransform="translate({.78*W} {.52*H}) scale({.60*W} {.50*W}) translate({-.78*W} {-.52*H})"><stop offset="0" stop-color="{CYAN}" stop-opacity=".10"/><stop offset=".7" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="g-bleu" gradientUnits="userSpaceOnUse" cx="{.10*W}" cy="{1.05*H}" r="1" gradientTransform="translate({.10*W} {1.05*H}) scale({.50*W} {.40*W}) translate({-.10*W} {-1.05*H})"><stop offset="0" stop-color="{A}" stop-opacity=".09"/><stop offset=".7" stop-color="{A}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="g-halo" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{CYAN}" stop-opacity=".12"/><stop offset=".6" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>'
         '<filter id="f-ombre" x="-20%" y="-30%" width="140%" height="170%"><feGaussianBlur stdDeviation="30"/></filter>'
         '<filter id="f-lueur" x="-20%" y="-200%" width="140%" height="500%"><feGaussianBlur stdDeviation="12"/></filter>'
         f'<clipPath id="c-strip"><rect x="{STRIP["x"]}" y="{STRIP["y"]}" width="{STRIP["w"]}" height="{STRIP["h"]}" rx="24"/></clipPath></defs>',
         f'<rect width="{W}" height="{H}" fill="{BG}"/><rect width="{W}" height="{H}" fill="url(#g-cyan)"/><rect width="{W}" height="{H}" fill="url(#g-bleu)"/>',
         carte(STRIP["x"], STRIP["y"], STRIP["w"], STRIP["h"], 24)]
    if halo_kpi is not None:
        kx = CELL_X0 + CELL_W * halo_kpi + CELL_W / 2
        s.append(f'<g clip-path="url(#c-strip)"><circle cx="{kx}" cy="{CELL_Y + 60}" r="260" fill="url(#g-halo)"/></g>')
    for i in range(1, 5):
        s.append(f'<rect x="{CELL_X0 + CELL_W*i:.1f}" y="{CELL_Y+24}" width="1" height="{CELL_H-48}" fill="{LIGNE}"/>')
    for i in jauges:   # rails des jauges (le remplissage est un visuel)
        s.append(f'<rect x="{CELL_X0 + CELL_W*i + 26:.1f}" y="290" width="{CELL_W-52:.1f}" height="3" rx="3" fill="rgba(255,255,255,.08)"/>')
    for cx in CARDS_X: s.append(carte(cx, CARD_Y, CARD_W, CARD_H, 22))
    if lueur_barre:
        c, wmax = lueur_barre
        s.append(f'<rect x="{CARDS_X[c] + 32 + 64 + 4}" y="{CH_Y + 4}" width="{wmax - 8}" height="14" rx="3" fill="{CYAN}" fill-opacity=".6" filter="url(#f-lueur)"/>')
    for (x, w) in rails:
        s.append(f'<rect x="{x}" y="52" width="{w}" height="40" rx="20" fill="rgba(255,255,255,.05)"/>')
    s.append(f'<circle cx="47.5" cy="40.5" r="12.5" fill="{CYAN}" fill-opacity=".14"/><circle cx="47.5" cy="40.5" r="3.5" fill="{CYAN}"/></svg>')
    return "\n".join(s)


# ---------- thème ----------
def theme():
    pt = lambda px: round(px * PX_PT, 2)
    classes = {"callout": {"fontSize": pt(46), "fontFace": fam(INTER6), "color": INK},
               "title": {"fontSize": pt(TITRE_CARTE), "fontFace": fam(SORA6), "color": INK},
               "header": {"fontSize": pt(16), "fontFace": fam(INTER5), "color": INK2},
               "label": {"fontSize": pt(13), "fontFace": fam(INTER4), "color": INK2},
               "largeTitle": {"fontSize": pt(TITRE_PAGE), "fontFace": fam(SORA6), "color": INK},
               "smallLabel": {"fontSize": pt(11.52), "fontFace": fam(INTER5), "color": INK3}}
    transparent = {"background": [{"show": False}], "border": [{"show": False}], "dropShadow": [{"show": False}],
                   "visualHeader": [{"show": False}], "title": [{"show": False}]}
    return {"name": "freMTPL2 sombre", "dataColors": [CYAN, A, B, "#8FB4FF", INK2, INK3, "#2F3849", "#222A38"],
            "background": BG, "foreground": INK, "tableAccent": CYAN, "good": CYAN, "bad": B, "neutral": INK3,
            "foregroundNeutralSecondary": INK2, "foregroundNeutralTertiary": INK3, "backgroundLight": "#0F131A", "backgroundNeutral": BG,
            "textClasses": classes,
            "visualStyles": {
                "*": {"*": {**transparent, "fontFamily": [{"fontFamily": INTER4}]}},
                "slicer": {"*": {"dropdown": [{"borderColor": {"solid": {"color": BG}}, "borderRadius": 17, "accentBarShow": False}],
                                 "items": [{"fontColor": {"solid": {"color": INK2}}, "fontFamily": INTER5}]}},
                "page": {"*": {"background": [{"color": {"solid": {"color": BG}}, "transparency": 0}], "outspace": [{"color": {"solid": {"color": BG}}}]}}}}
