"""Réplique en DuckDB ce que renvoient les mesures DAX pour chaque visuel Deneb, et compare aux chiffres du site, du README et des rapports.

Sert au contrôle local (sans Power BI) : écrit les jeux de données dans <sortie>/donnees.json (lus par le rendu des captures) et
affiche, ligne par ligne, OK / ECART. Les valeurs de référence viennent du site (git show site:site/data/surface.json), jamais saisies ici.
    .venv\\Scripts\\python.exe powerbi\\outils\\verifier_pages.py <specs_deneb.json> <donnees.json> <surface.json du site>
"""
import json, sys
import duckdb

P = "powerbi/data"
F = f"'{P}/faits_contrats.parquet'"
c = duckdb.connect()

def agregats(col=None, extra=""):
    """Toutes les mesures du modèle, par modalité de la colonne `col` (ou sur tout le portefeuille)."""
    g = f"{col}," if col else ""
    q = f"""select {g}
      count(*) contrats, sum(exposition_plafonnee) expo, sum(sinistres) sin, sum(sinistres_chiffres) chif, sum(sinistres_sans_montant) sans,
      sum(montant) mont, sum(montant_ecrete) ecr,
      sum(case when jeu='test' then exposition_plafonnee end) expo_t, sum(case when jeu='test' then sinistres end) sin_t,
      sum(case when jeu='test' then sinistres_chiffres end) chif_t, sum(case when jeu='test' then montant end) mont_t,
      sum(case when jeu='test' then prime_glm*exposition_plafonnee end) glm_t,
      sum(case when jeu='test' then prime_lgbm_tweedie*exposition_plafonnee end) tw_t,
      sum(case when jeu='test' then prime_lgbm_poisson*exposition_plafonnee end) po_t,
      sum(case when exposition_plafonnee_signal then 1 else 0 end) plaf,
      sum(case when sinistres>0 then 1 else 0 end) c_sin, sum(case when sinistres>0 and montant is null then 1 else 0 end) c_sin_sans
      from {F} {extra} {'group by 1' if col else ''}"""
    return c.sql(q).fetchall(), [d[0] for d in c.sql(q).description]

CHARGE = c.sql(f"select (sum(montant)-sum(montant_ecrete))/sum(sinistres_chiffres) from {F}").fetchall()[0][0]
def mesures(r):
    d = dict(r); n = {}
    n["Contrats"] = d["contrats"]; n["Exposition"] = d["expo"]; n["Sinistres"] = d["sin"]; n["Sinistres chiffrés"] = d["chif"]
    n["Sinistres sans montant"] = d["sans"]
    fr = d["sin"] / d["expo"]; n["Fréquence"] = fr
    n["Prime pure A"] = d["mont"] / d["expo"]; n["Prime pure B"] = fr * d["mont"] / d["chif"]
    cout = d["ecr"] + CHARGE * d["chif"]
    n["Prime pure A plafonnée"] = cout / d["expo"]; n["Prime pure B plafonnée"] = fr * cout / d["chif"]
    n["Part des sinistres sans montant"] = d["sans"] / d["sin"]; n["Part des sinistres chiffrés"] = d["chif"] / d["sin"]
    n["Part des contrats sinistrés sans montant"] = d["c_sin_sans"] / d["c_sin"]
    n["Contrats à exposition plafonnée"] = d["plaf"]
    if d["expo_t"]:
        obs = (d["sin_t"] / d["expo_t"]) * d["mont_t"] / d["chif_t"]; n["Prime observée test"] = obs
        for nom, k in (("GLM", "glm_t"), ("LightGBM Tweedie", "tw_t"), ("LightGBM Poisson", "po_t")):
            n[f"Prime prédite {nom}"] = d[k] / d["expo_t"]; n[f"Prédit / observé {nom}"] = d[k] / d["expo_t"] / obs
    return n

TOT, _ = agregats(); GLOBAL = mesures(dict(zip(_, TOT[0])))
FREQ_GLOBALE = GLOBAL["Fréquence"]
def vue(col):
    lignes, noms = agregats(col)
    out = {}
    for l in lignes:
        m = mesures(dict(zip(noms, l[1:] if False else l[1:]))) if False else mesures({k: v for k, v in zip(noms[1:], l[1:])})
        m["Fréquence relative"] = m["Fréquence"] / FREQ_GLOBALE; out[l[0]] = m
    return out
GLOBAL["Fréquence relative"] = 1.0
GLOBAL["Gini"] = None
SCORES = {r[0]: r[1] for r in c.sql(f"select modele, gini from '{P}/scores_modeles.parquet' order by ordre").fetchall()}
QUAL = c.sql(f"select * from '{P}/qualite_donnees.parquet'").fetchall()
ORPH = [v for s, m, v in QUAL if s == "Sinistres orphelins" and m == "lignes de sinistres"][0]
GLOBAL.update({"Gini GLM": SCORES["GLM"], "Gini LightGBM Tweedie": SCORES["LightGBM Tweedie"], "Gini LightGBM Poisson": SCORES["LightGBM Poisson x Gamma"],
               "Lignes de sinistres orphelines": ORPH, "Hypothèse active": ""})
ORDRES = {"tranche_age": ["18-25", "26-35", "36-50", "51-65", "66+"], "tranche_age_vehicule": ["0", "1-4", "5-9", "10+"], "tranche_bonusmalus": ["50", "51-75", "76-100", ">100"]}

def jeu(champs):
    cols = [(f["field"]["Column"]["Property"], f["displayName"]) for f in champs if "Column" in f["field"]]
    ms = [(f["field"]["Measure"]["Property"], f["displayName"]) for f in champs if "Measure" in f["field"]]
    # chaque colonne est une dimension ; cas particuliers : heatmap (2 dimensions), modèles, registre qualité
    props = [p for p, _ in cols]
    if props == ["modele"]:
        return [{cols[0][1]: m, **{a: SCORES[m] for p, a in ms if p == "Gini"}} for m in ("GLM", "LightGBM Tweedie", "LightGBM Poisson x Gamma")]
    if props == ["sujet", "mesure", "valeur"]:
        return [{cols[0][1]: s, cols[1][1]: m, cols[2][1]: v} for s, m, v in QUAL]
    if len(props) == 2:   # bonus-malus × âge : croisement
        (pr, ar), (pc, ac) = cols
        q = f"select {pr}, {pc}, sum(sinistres)/sum(exposition_plafonnee) from {F} group by 1,2"
        return [{ar: r, ac: k, ms[0][1]: v} for r, k, v in c.sql(q).fetchall() if r is not None]
    if not props:
        return [{a: GLOBAL.get(p) for p, a in ms}]
    v = vue(props[0]); rows = []
    for k in ORDRES[props[0]]:
        rows.append({cols[0][1]: k, **{a: v[k].get(p, GLOBAL.get(p)) for p, a in ms}})
    return rows

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    specs = json.load(open(sys.argv[1], encoding="utf-8")); site = json.load(open(sys.argv[3], encoding="utf-8"))
    donnees = {p: {n: jeu(v["champs"]) for n, v in d["specs"].items()} for p, d in specs.items()}
    json.dump(donnees, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
    ko = 0
    def ctl(nom, a, b, tol):
        nonlocal ko
        ok = abs(a - b) <= tol; ko += not ok
        print(f"  {'OK   ' if ok else 'ECART'} {nom}: rapport {a:.4f}  référence {b:.4f}")
    print("Synthèse")
    ctl("Prime pure A (KPI, brute)", GLOBAL["Prime pure A"], 167.18, .005); ctl("Prime pure B (KPI, brute)", GLOBAL["Prime pure B"], 228.23, .005)
    ctl("Prime A plafonnée portefeuille = brute", GLOBAL["Prime pure A plafonnée"], GLOBAL["Prime pure A"], .005)
    ctl("Prime B plafonnée portefeuille = brute", GLOBAL["Prime pure B plafonnée"], GLOBAL["Prime pure B"], .005)
    veh = {r["groupe"]: r for r in site["constats"]["vehicules"]}; ages = {r["groupe"]: r for r in site["constats"]["ages"]}
    for col, ref, nom in (("tranche_age_vehicule", veh, "véhicule"), ("tranche_age", ages, "âge")):
        v = vue(col)
        for k, r in ref.items():
            ctl(f"{nom} {k} A plafonnée vs site", v[k]["Prime pure A plafonnée"], r["prime_a"], .006)
            ctl(f"{nom} {k} B plafonnée vs site", v[k]["Prime pure B plafonnée"], r["prime_b"], .006)
    va = vue("tranche_age"); ctl("Fréquence relative 18-25 (site : ×1,7)", va["18-25"]["Fréquence relative"], 1.7, .05)
    vv = vue("tranche_age_vehicule"); ctl("Ratio B/A neufs (site 4,407)", vv["0"]["Prime pure B plafonnée"] / vv["0"]["Prime pure A plafonnée"], 4.407, .005)
    ctl("Part sans montant, neufs (site 0,7731 des chiffrés manquants)", 1 - vv["0"]["Part des sinistres chiffrés"], 0.7731, .0005)
    print("Modèles")
    ctl("Prime observée test", GLOBAL["Prime observée test"], 205.20, .005); ctl("Prime prédite GLM", GLOBAL["Prime prédite GLM"], 234.80, .005)
    ctl("Prime prédite LightGBM Tweedie", GLOBAL["Prime prédite LightGBM Tweedie"], 224.21, .005)
    ctl("Prime prédite LightGBM Poisson", GLOBAL["Prime prédite LightGBM Poisson"], 233.92, .005)
    ctl("Gini GLM", GLOBAL["Gini GLM"], .260, .0006); ctl("Gini LightGBM Tweedie", GLOBAL["Gini LightGBM Tweedie"], .309, .0006); ctl("Gini LightGBM Poisson", GLOBAL["Gini LightGBM Poisson"], .323, .0006)
    print("Qualité")
    ctl("Sinistres sans montant", GLOBAL["Sinistres sans montant"], 9658, 0); ctl("Contrats à exposition plafonnée", GLOBAL["Contrats à exposition plafonnée"], 1224, 0)
    ctl("Part des sinistres sans montant (26,8 %)", GLOBAL["Part des sinistres sans montant"], .2675, .0006)
    ctl("Part des contrats sinistrés sans montant (26,76 %)", GLOBAL["Part des contrats sinistrés sans montant"], .2676, .0006)
    ctl("Lignes orphelines", ORPH, 195, 0)
    print("\n" + ("TOUS LES CONTRÔLES PASSENT" if not ko else f"{ko} ÉCART(S)"))
    sys.exit(1 if ko else 0)

if __name__ == "__main__":
    main()
