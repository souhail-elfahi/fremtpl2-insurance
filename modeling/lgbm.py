"""LightGBM face au GLM, sur le même découpage train / test.

Deux variantes :
  (a) Tweedie sur la prime par année d'exposition (montant écrêté + charge de mutualisation), poids = exposition ;
  (b) Poisson sur le nombre de sinistres, log(exposition) en score initial, multiplié par le coût Gamma + charge.
Réglage léger avec arrêt précoce sur une tranche de validation prise dans le train, par profil (le test n'y sert pas).
Écrit reports/lgbm.md, reports/lorenz_glm_lgbm.png, reports/lgbm_importance.png et reports/lgbm_dependance.png.
"""
import re
import sys
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter
from sklearn.metrics import mean_poisson_deviance, mean_tweedie_deviance
from sklearn.model_selection import GroupShuffleSplit

from data import GRAINE, PROFIL, ROOT, TRANCHES, Jeu, construire
from evaluate import ajuster
from freq_glm import EXCLUES, ajuster_poisson, deciles_exposition, fr, matrice, tableau
from pure_premium import courbe_lorenz, gini, intervalle, primes_observees, tirer_profils
from sev_glm import ajuster_gamma, predire_cout

PUISSANCE = 1.5          # puissance de variance Tweedie, pour l'ajustement et la déviance
PUISSANCES_CONTROLE = (1.2, 1.8)  # déviance seulement, pour voir si le verdict tient
PART_VALIDATION = 0.2
GRAINES_STABILITE = range(1, 6)  # 5 des 20 découpages d'evaluate.py, réglages fixés sur la référence
TIRAGES = 1000
TAUX = 0.05
ARRET = 100              # tours sans progrès avant l'arrêt précoce
TOURS_MAX = 5000
GRILLE = [{"num_leaves": f, "min_child_samples": m} for f in (7, 15, 31, 63) for m in (100, 500)]
# Area découpe Density en classes : comme dans les GLM, seule la densité entre
NUMERIQUES = ["VehPower", "VehAge", "DrivAge", "BonusMalus", "log_density"]
CATEGORIES = ["VehBrand", "VehGas", "Region"]
ECHANTILLON_PD = 20000
GRILLES_PD = {"DrivAge": np.arange(18, 91), "BonusMalus": np.arange(50, 151)}

RAPPORT = ROOT / "reports" / "lgbm.md"
LORENZ = ROOT / "reports" / "lorenz_glm_lgbm.png"
IMPORTANCE = ROOT / "reports" / "lgbm_importance.png"
DEPENDANCE = ROOT / "reports" / "lgbm_dependance.png"
BLEU, ROUGE, OCRE, NOIR = "#1F4E9C", "#B3261E", "#C29200", "#1C1C1C"
MODELES = ["GLM", "LightGBM Tweedie (a)", "LightGBM Poisson x Gamma (b)"]


@dataclass
class Resultats:
    jeu: Jeu
    charge: float
    gamma: object
    tweedie: lgb.Booster
    poisson: lgb.Booster
    reglages: dict            # variante -> lignes du tableau de réglage
    choix: dict               # variante -> (paramètres, tours, déviance de validation)
    freq_glm: np.ndarray      # sinistres par année, test
    freq_lgbm: np.ndarray
    primes: dict              # modèle -> prime par année d'exposition, test
    cible_test: np.ndarray    # charge par année d'exposition du test, manquants imputés


def variables(contrats: pd.DataFrame, x: pd.DataFrame, categories: dict) -> pd.DataFrame:
    """Variables brutes (non découpées en tranches) ; catégories figées sur le train."""
    v = contrats[["VehPower", "VehAge", "DrivAge", "BonusMalus"]].astype(float).copy()
    v["log_density"] = x["log_density"].to_numpy()
    for nom in CATEGORIES:
        v[nom] = pd.Categorical(contrats[nom], categories=categories[nom])
    return v[NUMERIQUES + CATEGORIES]


def charge_totale(contrats, x, jeu, gamma, charge) -> np.ndarray:
    """Montant écrêté + charge par sinistre chiffré ; chaque sinistre sans montant vaut le coût Gamma prédit + charge.

    C'est l'hypothèse « au hasard » du GLM : à variables égales, un sinistre sans montant coûte
    comme un sinistre chiffré. Elle n'est pas démontrée.
    """
    manquants = (contrats["ClaimNb"] - contrats["n_amount_lines"]).clip(lower=0).to_numpy(float)
    chiffre = contrats["total_ecrete_train"].fillna(0).to_numpy() + charge * contrats["n_amount_lines"].to_numpy(float)
    return chiffre + manquants * (predire_cout(gamma, jeu, x) + charge)


def parametres(base: dict, objectif: dict) -> dict:
    return {"learning_rate": TAUX, "feature_fraction": 0.9, "lambda_l2": 1.0, "verbosity": -1,
            "seed": GRAINE, "deterministic": True, "force_row_wise": True, "num_threads": 4,
            **objectif, **base}


def regler(nom, objectif, v_train, y, poids, init, entree, validation):
    """Grille légère, arrêt précoce sur la validation, puis réajustement sur tout le train au nombre de tours retenu."""
    lignes, meilleur = [], None
    a, b = ~validation, validation
    for base in GRILLE:
        p = parametres(base, objectif)
        jeu_a = lgb.Dataset(v_train[a], y[a], weight=None if poids is None else poids[a],
                            init_score=None if init is None else init[a], free_raw_data=False)
        jeu_b = lgb.Dataset(v_train[b], y[b], weight=None if poids is None else poids[b],
                            init_score=None if init is None else init[b], reference=jeu_a)
        modele = lgb.train(p, jeu_a, TOURS_MAX, valid_sets=[jeu_b],
                           callbacks=[lgb.early_stopping(ARRET, verbose=False)])
        score = modele.best_score["valid_0"][objectif["metric"]]
        lignes.append([base["num_leaves"], base["min_child_samples"], modele.best_iteration, fr(score, 6)])
        if meilleur is None or score < meilleur[2]:
            meilleur = (base, modele.best_iteration, score)
        print(f"{nom} {base} : {modele.best_iteration} tours, validation {score:.6f}", flush=True)
    base, tours, _ = meilleur
    complet = lgb.Dataset(v_train, y, weight=poids, init_score=init, **entree)
    return lgb.train(parametres(base, objectif), complet, tours), lignes, meilleur


def ajuster_tout() -> Resultats:
    """Ajuste GLM et LightGBM sur le découpage de référence ; prédictions sur le test."""
    glm = ajuster(GRAINE)
    jeu = glm.jeu
    train, test = jeu.train, jeu.test
    e_train, e_test = train["exposure_capped"].to_numpy(), test["exposure_capped"].to_numpy()
    _, _, gamma, charge, _ = ajuster_gamma(jeu, jeu.seuil)

    categories = {nom: sorted(train[nom].unique()) for nom in CATEGORIES}
    v_train, v_test = variables(train, jeu.x_train, categories), variables(test, jeu.x_test, categories)

    # validation : 20 % des profils du train, jamais le test
    groupes = train.groupby(PROFIL, sort=True).ngroup().to_numpy()
    separateur = GroupShuffleSplit(n_splits=1, test_size=PART_VALIDATION, random_state=GRAINE)
    _, i_val = next(separateur.split(train, groups=groupes))
    validation = np.zeros(len(train), dtype=bool)
    validation[i_val] = True

    entree = {"categorical_feature": CATEGORIES, "free_raw_data": False}
    cible_train = charge_totale(train, jeu.x_train, jeu, gamma, charge) / e_train
    tweedie, l_tw, c_tw = regler("Tweedie", {"objective": "tweedie", "tweedie_variance_power": PUISSANCE,
                                             "metric": "tweedie"},
                                 v_train, cible_train, e_train, None, entree, validation)
    poisson, l_po, c_po = regler("Poisson", {"objective": "poisson", "metric": "poisson"},
                                 v_train, train["ClaimNb"].to_numpy(float), None, np.log(e_train), entree, validation)

    freq_glm = glm.sinistres_attendus / e_test
    freq_lgbm = poisson.predict(v_test)  # sans le score initial : sinistres par année d'exposition
    cout = predire_cout(gamma, jeu, jeu.x_test) + charge
    if not np.allclose(freq_glm * cout, glm.prime_hasard):
        raise AssertionError("La prime GLM recomposée diffère de celle d'evaluate.py.")
    primes = {MODELES[0]: glm.prime_hasard, MODELES[1]: tweedie.predict(v_test), MODELES[2]: freq_lgbm * cout}
    return Resultats(jeu, charge, gamma, tweedie, poisson, {"a": l_tw, "b": l_po}, {"a": c_tw, "b": c_po},
                     freq_glm, freq_lgbm, primes, charge_totale(test, jeu.x_test, jeu, gamma, charge) / e_test)


def stabilite(r: Resultats) -> list:
    """Autres découpages : mêmes réglages, GLM et LightGBM réajustés sur chaque train, mesurés sur chaque test."""
    lignes = []
    for graine in GRAINES_STABILITE:
        glm = ajuster(graine)
        jeu = glm.jeu
        train, test = jeu.train, jeu.test
        e_train, e_test = train["exposure_capped"].to_numpy(), test["exposure_capped"].to_numpy()
        _, _, gamma, charge, _ = ajuster_gamma(jeu, jeu.seuil)
        categories = {nom: sorted(train[nom].unique()) for nom in CATEGORIES}
        v_train, v_test = variables(train, jeu.x_train, categories), variables(test, jeu.x_test, categories)
        entree = {"categorical_feature": CATEGORIES}
        (b_a, t_a, _), (b_b, t_b, _) = r.choix["a"], r.choix["b"]
        cible = charge_totale(train, jeu.x_train, jeu, gamma, charge) / e_train
        tweedie = lgb.train(parametres(b_a, {"objective": "tweedie", "tweedie_variance_power": PUISSANCE}),
                            lgb.Dataset(v_train, cible, weight=e_train, **entree), t_a)
        poisson = lgb.train(parametres(b_b, {"objective": "poisson"}),
                            lgb.Dataset(v_train, train["ClaimNb"].to_numpy(float), init_score=np.log(e_train), **entree), t_b)
        cout = predire_cout(gamma, jeu, jeu.x_test) + charge
        primes = [glm.prime_hasard, tweedie.predict(v_test), poisson.predict(v_test) * cout]
        montant = test["total_amount"].fillna(0).to_numpy()
        un = np.ones(len(test))
        g = [gini(np.argsort(p, kind="stable"), e_test, montant, un) for p in primes]
        y = test["ClaimNb"].to_numpy(float)
        d_glm = mean_poisson_deviance(y, glm.sinistres_attendus)
        d_lgbm = mean_poisson_deviance(y, poisson.predict(v_test) * e_test)
        lignes.append((graine, *g, d_glm, d_lgbm))
        print(f"Stabilité, graine {graine} : fait", flush=True)
    return lignes


def deviance_poisson(y, mu):
    terme = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0.0)
    return 2 * (terme - (y - mu))


def deviance_tweedie(y, mu, p):
    return 2 * (np.power(y, 2 - p) / ((1 - p) * (2 - p)) - y * np.power(mu, 1 - p) / (1 - p)
                + np.power(mu, 2 - p) / (2 - p))


def lire(fichier: str, motif: str) -> tuple:
    trouve = re.search(motif, (ROOT / "reports" / fichier).read_text(encoding="utf-8"), re.MULTILINE)
    if trouve is None:
        raise AssertionError(f"Valeur introuvable dans {fichier} : {motif}")
    return trouve.groups()


def figer(x: pd.DataFrame, nom: str, valeur: float) -> pd.DataFrame:
    """Copie des variables préparées du GLM avec `nom` fixé à `valeur` (passée dans sa tranche)."""
    x = x.copy()
    bornes, libelles = TRANCHES[nom]
    x[nom] = str(pd.cut([valeur], bins=bornes, labels=libelles)[0])
    return x


def dependances(r: Resultats) -> dict:
    """Dépendance partielle : prédiction moyenne d'un échantillon du train quand une variable est fixée,
    divisée par la prédiction moyenne du même échantillon sans modification. Même calcul pour le GLM."""
    jeu = r.jeu
    rng = np.random.default_rng(GRAINE)
    lignes = np.sort(rng.choice(len(jeu.train), ECHANTILLON_PD, replace=False))
    contrats, x = jeu.train.iloc[lignes], jeu.x_train.iloc[lignes]
    categories = {nom: sorted(jeu.train[nom].unique()) for nom in CATEGORIES}
    v = variables(contrats, x, categories)
    freq_params = ajuster_poisson(matrice(jeu.x_train, jeu, sans=EXCLUES), jeu.train["ClaimNb"].to_numpy(float),
                                  jeu.train["exposure_capped"].to_numpy()).params.to_numpy()

    def glm_freq(xx):
        return np.exp(matrice(xx, jeu, sans=EXCLUES).to_numpy() @ freq_params)

    def glm_prime(xx):
        return glm_freq(xx) * (predire_cout(r.gamma, jeu, xx) + r.charge)

    base = {"freq_glm": glm_freq(x).mean(), "freq_lgbm": r.poisson.predict(v).mean(),
            "prime_glm": glm_prime(x).mean(), "prime_lgbm": r.tweedie.predict(v).mean()}
    sorties = {}
    for nom, grille in GRILLES_PD.items():
        courbes = {k: [] for k in base}
        for valeur in grille:
            xx, vv = figer(x, nom, valeur), v.copy()
            vv[nom] = float(valeur)
            courbes["freq_glm"].append(glm_freq(xx).mean())
            courbes["freq_lgbm"].append(r.poisson.predict(vv).mean())
            courbes["prime_glm"].append(glm_prime(xx).mean())
            courbes["prime_lgbm"].append(r.tweedie.predict(vv).mean())
        sorties[nom] = {k: np.array(c) / base[k] for k, c in courbes.items()}
    return sorties


def graphique_dependance(pd_: dict):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex="col")
    titres = {"freq": "Fréquence", "prime": "Prime pure"}
    etiquettes = {"freq": ("GLM Poisson", "LightGBM Poisson (b)"), "prime": ("GLM fréquence x coût", "LightGBM Tweedie (a)")}
    for j, nom in enumerate(GRILLES_PD):
        for i, cle in enumerate(("freq", "prime")):
            ax = axes[i, j]
            g = GRILLES_PD[nom]
            ax.step(g, pd_[nom][f"{cle}_glm"], where="mid", color=BLEU, linewidth=1.6, label=etiquettes[cle][0])
            ax.plot(g, pd_[nom][f"{cle}_lgbm"], color=ROUGE, linewidth=1.4, label=etiquettes[cle][1])
            ax.axhline(1, color=NOIR, linestyle="--", linewidth=0.8)
            ax.set_title(f"{titres[cle]} selon {nom}")
            ax.yaxis.set_major_formatter(FuncFormatter(lambda val, _: fr(val, 1)))
            ax.spines[["top", "right"]].set_visible(False)
            if j == 0:
                ax.set_ylabel("Rapport à la moyenne de l'échantillon")
            if i == 1:
                ax.set_xlabel(nom)
            ax.legend(frameon=False, fontsize=8.5)
    fig.suptitle("Dépendance partielle (20 000 contrats du train)", y=0.995)
    fig.tight_layout()
    fig.savefig(DEPENDANCE, dpi=140)
    plt.close(fig)


def graphique_importance(r: Resultats) -> list:
    noms = NUMERIQUES + CATEGORIES
    parts = {}
    for cle, modele in (("Tweedie (a)", r.tweedie), ("Poisson (b)", r.poisson)):
        gain = modele.feature_importance("gain")
        parts[cle] = 100 * gain / gain.sum()
    ordre = np.argsort(parts["Tweedie (a)"])
    fig, ax = plt.subplots(figsize=(8, 5))
    y = np.arange(len(noms))
    ax.barh(y + 0.2, parts["Tweedie (a)"][ordre], height=0.4, color=BLEU, label="LightGBM Tweedie (a)")
    ax.barh(y - 0.2, parts["Poisson (b)"][ordre], height=0.4, color=OCRE, label="LightGBM Poisson (b)")
    ax.set_yticks(y, [noms[i] for i in ordre])
    ax.set_xlabel("Part du gain total (%)")
    ax.set_title("Importance des variables (gain)", pad=12)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda val, _: fr(val, 0)))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(IMPORTANCE, dpi=140)
    plt.close(fig)
    return [[noms[i], f"{fr(parts['Tweedie (a)'][i], 1)} %", f"{fr(parts['Poisson (b)'][i], 1)} %"]
            for i in ordre[::-1]]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    r = ajuster_tout()
    jeu, test = r.jeu, r.jeu.test
    e = test["exposure_capped"].to_numpy()
    sinistres = test["ClaimNb"].to_numpy(float)
    montant = test["total_amount"].fillna(0).to_numpy()
    obs_zero, obs_hasard = primes_observees(test)
    un = np.ones(len(test))

    # 1. mesures ponctuelles sur le test
    dev_freq = {MODELES[0]: mean_poisson_deviance(sinistres, r.freq_glm * e),
                MODELES[2]: mean_poisson_deviance(sinistres, r.freq_lgbm * e)}
    base_freq = mean_poisson_deviance(sinistres, jeu.baseline["frequence"] * e)
    ordres = {nom: np.argsort(p, kind="stable") for nom, p in r.primes.items()}
    ginis = {nom: gini(ordres[nom], e, montant, un) for nom in MODELES}
    niveaux = {nom: float(np.average(p, weights=e)) for nom, p in r.primes.items()}
    puissances = (PUISSANCE,) + PUISSANCES_CONTROLE
    dev_tw = {(nom, p): mean_tweedie_deviance(r.cible_test, r.primes[nom], sample_weight=e, power=p)
              for nom in MODELES for p in puissances}
    base_tw = {p: mean_tweedie_deviance(r.cible_test, np.full(len(e), jeu.baseline["prime_pure"]),
                                        sample_weight=e, power=p) for p in puissances}

    # 2. recoupement du GLM avec les rapports déjà écrits
    controles = [
        ["Prime GLM prédite, au hasard", fr(niveaux[MODELES[0]], 2), lire("pure_premium.md", r"^\| Manquants au hasard \| ([\d,]+) \|")[0], "pure_premium.md"],
        ["Prime observée, au hasard", fr(obs_hasard, 2), lire("pure_premium.md", r"^\| Manquants au hasard \| [\d,]+ \| ([\d,]+) \|")[0], "pure_premium.md"],
        ["Gini GLM, montants observés", fr(ginis[MODELES[0]], 3), lire("pure_premium.md", r"^\| Montants observés \(manquants à 0\) \| ([\d,]+) \|")[0], "pure_premium.md"],
        ["Déviance Poisson GLM", fr(dev_freq[MODELES[0]], 6), lire("freq_glm.md", r"^\| GLM Poisson \| ([\d,]+) \|")[0], "freq_glm.md"],
    ]
    if any(c[1] != c[2] for c in controles):
        raise AssertionError(f"Recoupement en échec : {controles}")
    print("Recoupement avec reports/ : réussi", flush=True)

    # 3. bootstrap par profil du test, mêmes tirages que pure_premium.py et evaluate.py
    groupes = test.groupby(PROFIL, sort=True).ngroup().to_numpy()
    n = groupes.max() + 1
    u_freq = {nom: deviance_poisson(sinistres, f * e) for nom, f in ((MODELES[0], r.freq_glm), (MODELES[2], r.freq_lgbm))}
    u_tw = {nom: deviance_tweedie(r.cible_test, r.primes[nom], PUISSANCE) for nom in MODELES}
    for nom in u_tw:  # les déviances unitaires redonnent celles de sklearn
        if not np.isclose(np.average(u_tw[nom], weights=e), dev_tw[(nom, PUISSANCE)]):
            raise AssertionError("Déviance Tweedie unitaire incohérente.")
    rng = np.random.default_rng(GRAINE)
    t_gini = {nom: np.empty(TIRAGES) for nom in MODELES}
    t_tw = {nom: np.empty(TIRAGES) for nom in MODELES}
    t_freq = {nom: np.empty(TIRAGES) for nom in u_freq}
    t_niv = {nom: np.empty(TIRAGES) for nom in MODELES}
    t_obs = np.empty(TIRAGES)
    for t in range(TIRAGES):
        w = tirer_profils(n, rng)[groupes]
        for nom in MODELES:
            t_gini[nom][t] = gini(ordres[nom], e, montant, w)
            t_tw[nom][t] = np.average(u_tw[nom], weights=e * w)
            t_niv[nom][t] = np.average(r.primes[nom], weights=e * w)
        for nom in u_freq:
            t_freq[nom][t] = np.average(u_freq[nom], weights=w)
        t_obs[t] = (w @ sinistres) / (w @ e) * (w @ montant) / (w @ test["n_amount_lines"].to_numpy(float))
        if (t + 1) % 200 == 0:
            print(f"Bootstrap : {t + 1}/{TIRAGES}", flush=True)
    bas_glm, haut_glm = intervalle(t_gini[MODELES[0]])
    attendu = lire("pure_premium.md", r"^\| Montants observés \(manquants à 0\) \| [\d,]+ \| ([\d,]+) à ([\d,]+) \|")
    if (fr(bas_glm, 3), fr(haut_glm, 3)) != attendu:
        raise AssertionError("L'IC du Gini GLM diffère de pure_premium.md : les tirages ne sont plus les mêmes.")

    def difference(tirages, nom, plus_haut_meilleur):
        d = tirages[nom] - tirages[MODELES[0]]
        bas, haut = intervalle(d)
        mieux = float((d > 0).mean() if plus_haut_meilleur else (d < 0).mean())
        return d, bas, haut, mieux

    lignes_comp, verdicts = [], {}
    for nom in MODELES:
        b, h = intervalle(t_gini[nom])
        ligne = [nom, fr(ginis[nom], 3), f"{fr(b, 3)} à {fr(h, 3)}",
                 fr(dev_tw[(nom, PUISSANCE)], 4), fr(dev_freq[nom], 6) if nom in dev_freq else "sans objet",
                 fr(niveaux[nom], 2), fr(niveaux[nom] / obs_hasard, 3)]
        lignes_comp.append(ligne)
    lignes_diff = []
    for nom in MODELES[1:]:
        for mesure, tirages, ponctuel, haut_mieux, dec in (
                ("Gini, montants observés", t_gini, ginis, True, 3),
                (f"Déviance Tweedie (p = {fr(PUISSANCE, 1)})", t_tw, {m: dev_tw[(m, PUISSANCE)] for m in MODELES}, False, 4),
                ("Déviance Poisson (fréquence)", t_freq, dev_freq, False, 6)):
            if nom not in tirages:
                continue
            _, bas, haut, mieux = difference(tirages, nom, haut_mieux)
            ecart = ponctuel[nom] - ponctuel[MODELES[0]]
            hors_zero = not (bas <= 0 <= haut)
            meilleur = (ecart > 0) == haut_mieux
            verdicts[(nom, mesure)] = (hors_zero, meilleur)
            lecture = ("LightGBM meilleur, au-delà du bruit" if hors_zero and meilleur else
                       "GLM meilleur, au-delà du bruit" if hors_zero else "non distinguable du bruit")
            lignes_diff.append([nom, mesure, fr(ecart, dec), f"{fr(bas, dec)} à {fr(haut, dec)}",
                                f"{fr(100 * mieux, 1)} %", lecture])

    lignes_controle = [[f"p = {fr(p, 1)}", fr(base_tw[p], 4)] + [fr(dev_tw[(nom, p)], 4) for nom in MODELES]
                       for p in puissances]

    # 4. niveau : intervalle de l'observé et des prédits sur les mêmes tirages
    b_obs, h_obs = intervalle(t_obs)
    lignes_niveau = [["Observé, au hasard", fr(obs_hasard, 2), f"{fr(b_obs, 2)} à {fr(h_obs, 2)}", ""]]
    for nom in MODELES:
        b, h = intervalle(t_niv[nom] / t_obs)
        lignes_niveau.append([nom, fr(niveaux[nom], 2), "", f"{fr(niveaux[nom] / obs_hasard, 3)} ({fr(b, 3)} à {fr(h, 3)})"])

    # 5. calibration par décile de prime prédite (exposition égale), observé au hasard
    lignes_cal, ecarts = [], {}
    deciles = {nom: deciles_exposition(r.primes[nom] * e, e) for nom in MODELES}
    for d in range(1, 11):
        ligne = [d]
        for nom in MODELES:
            s = deciles[nom] == d
            ligne += [fr(np.average(r.primes[nom][s], weights=e[s]), 1), fr(primes_observees(test[s])[1], 1)]
        lignes_cal.append(ligne)
    for nom in MODELES:
        ecarts[nom] = np.mean([abs(np.average(r.primes[nom][deciles[nom] == d], weights=e[deciles[nom] == d])
                                   - primes_observees(test[deciles[nom] == d])[1]) for d in range(1, 11)])
    ecart_glm_rapport = lire("pure_premium.md", r"^\| Manquants au hasard \| ([\d,]+) \| [\d,]+ \| [\d,]+ \|")[0]
    if fr(ecarts[MODELES[0]], 1) != ecart_glm_rapport:
        raise AssertionError("L'écart par décile du GLM diffère de pure_premium.md.")
    lignes_ecart = [[nom, fr(ecarts[nom], 1)] for nom in MODELES]

    # segments à surveiller : niveau prédit et observé (test)
    segments = [("Conducteurs 18-25 ans", jeu.x_test["DrivAge"] == "18-25"),
                ("BonusMalus > 100", jeu.x_test["BonusMalus"] == ">100"),
                ("Véhicules neufs (VehAge 0)", jeu.x_test["VehAge"] == "0")]
    lignes_seg = []
    for nom_seg, masque in segments:
        s = masque.to_numpy()
        o_zero, o_hasard = primes_observees(test[s])
        lignes_seg.append([nom_seg, fr(s.sum()), fr(e[s].sum(), 1), fr(sinistres[s].sum()),
                           fr(test.loc[s, "n_amount_lines"].sum()), fr(o_zero, 2), fr(o_hasard, 2)]
                          + [fr(np.average(r.primes[nom][s], weights=e[s]), 2) for nom in MODELES])

    # 6. Lorenz
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    ax.plot([0, 1], [0, 1], color=NOIR, linestyle="--", linewidth=1, label="Prime identique : Gini 0")
    for nom, couleur in zip(MODELES, [BLEU, ROUGE, OCRE]):
        x, y = courbe_lorenz(ordres[nom], e, montant, un)
        ax.plot(x, y, color=couleur, linewidth=1.4, label=f"{nom} : Gini {fr(ginis[nom], 3)}")
    virgule = FuncFormatter(lambda v, _: fr(v, 1))
    ax.xaxis.set_major_formatter(virgule)
    ax.yaxis.set_major_formatter(virgule)
    ax.set_title("Courbes de Lorenz sur le test : GLM et LightGBM", pad=12)
    ax.set_xlabel("Part cumulée de l'exposition (primes croissantes)")
    ax.set_ylabel("Part cumulée des montants observés")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(LORENZ, dpi=150)
    plt.close(fig)

    # 7. importance et dépendance partielle
    lignes_imp = graphique_importance(r)
    pd_ = dependances(r)
    graphique_dependance(pd_)
    # exposition du train derrière les valeurs où la courbe LightGBM est irrégulière
    e_tr, brut = jeu.train["exposure_capped"], jeu.train
    part_vieux = e_tr[brut["DrivAge"] >= 85].sum() / e_tr.sum()
    bm = e_tr[(brut["BonusMalus"] > 50) & (brut["BonusMalus"] <= 100)].groupby(brut["BonusMalus"]).sum()
    multiples = bm[bm.index % 4 == 0].sum() / bm.sum()
    lignes_pd = []
    for nom, valeurs in (("DrivAge", (18, 22, 30, 45, 60, 75, 90)), ("BonusMalus", (50, 60, 80, 100, 125, 150))):
        g = list(GRILLES_PD[nom])
        for v in valeurs:
            i = g.index(v)
            c = pd_[nom]
            lignes_pd.append([nom, v, fr(c["freq_glm"][i], 2), fr(c["freq_lgbm"][i], 2),
                              fr(c["prime_glm"][i], 2), fr(c["prime_lgbm"][i], 2)])

    # 8. stabilité sur d'autres découpages (GLM recoupé avec evaluate.md)
    lignes_stab, ecarts_stab = [], []
    for graine, g_glm, g_a, g_b, d_glm, d_lgbm in stabilite(r):
        attendu = lire("evaluate.md", rf"^\| {graine} \| [\d,]+ \| [\d,]+ \| [\d,]+ \| [\d,]+ \| ([\d,]+) \|")[0]
        if fr(g_glm, 3) != attendu:
            raise AssertionError(f"Graine {graine} : Gini GLM {fr(g_glm, 3)} au lieu de {attendu} (evaluate.md).")
        ecarts_stab.append((g_a - g_glm, g_b - g_glm, d_lgbm - d_glm))
        lignes_stab.append([graine, fr(g_glm, 3), fr(g_a, 3), fr(g_b, 3), fr(g_b - g_glm, 3),
                            fr(d_glm, 6), fr(d_lgbm, 6)])
    ecarts_stab = np.array(ecarts_stab)
    n_stab = len(ecarts_stab)
    b_gagne = int((ecarts_stab[:, 1] > 0).sum())
    a_gagne = int((ecarts_stab[:, 0] > 0).sum())
    dev_gagne = int((ecarts_stab[:, 2] < 0).sum())

    # 9. verdict, écrit selon les résultats
    def libelle(cle):
        nom, mesure = cle
        return f"{nom}, {mesure[0].lower()}{mesure[1:]}" if not mesure.startswith("Gini") else f"{nom}, {mesure}"

    gagne = [k for k, (hors, mieux) in verdicts.items() if hors and mieux]
    perd = [k for k, (hors, mieux) in verdicts.items() if hors and not mieux]
    if not gagne:
        verdict = ("**Aucune variante de LightGBM ne fait mieux que le GLM au-delà du bruit d'échantillonnage** "
                   "sur le Gini ni sur les déviances (intervalles bootstrap des différences).")
    else:
        verdict = ("**Sur le découpage de référence, LightGBM fait mieux que le GLM au-delà du bruit sur : "
                   + " ; ".join(libelle(k) for k in gagne) + ".**")
    sans_effet = [k for k, (hors, _) in verdicts.items() if not hors]
    if sans_effet:
        verdict += " Non distinguable du bruit : " + " ; ".join(libelle(k) for k in sans_effet) + "."
    if perd:
        verdict += " Le GLM fait mieux au-delà du bruit sur : " + " ; ".join(libelle(k) for k in perd) + "."
    verdict += (f"\n\nSur {n_stab} autres découpages, la variante (b) a un Gini plus élevé que le GLM {b_gagne} fois sur "
                f"{n_stab} (écart de {fr(ecarts_stab[:, 1].min(), 3)} à {fr(ecarts_stab[:, 1].max(), 3)}), la variante (a) "
                f"{a_gagne} fois sur {n_stab}, et la déviance Poisson de (b) est plus basse {dev_gagne} fois sur {n_stab}. "
                f"Le niveau ne s'améliore pas : (b) reste à {fr(niveaux[MODELES[2]] / obs_hasard, 3)} fois l'observé "
                f"(GLM {fr(niveaux[MODELES[0]] / obs_hasard, 3)}), et l'écart moyen par décile est de "
                f"{fr(ecarts[MODELES[2]], 1)} contre {fr(ecarts[MODELES[0]], 1)}.")
    if any(k[1].startswith("Gini") for k in gagne):
        tarif = ("**Le GLM reste la structure tarifaire recommandée.** LightGBM classe mieux les risques, mais un tarif "
                 "doit se lire, se justifier et s'ajuster variable par variable : les relativités du GLM le permettent, "
                 "pas un ensemble de centaines d'arbres. La dépendance partielle montre où les deux modèles divergent : "
                 f"à 18 ans, la fréquence LightGBM vaut {fr(pd_['DrivAge']['freq_lgbm'][0], 2)} fois la moyenne contre "
                 f"{fr(pd_['DrivAge']['freq_glm'][0], 2)} pour le GLM, dont la tranche 18-25 est uniforme ; à BonusMalus 100, "
                 f"{fr(pd_['BonusMalus']['freq_lgbm'][50], 2)} contre {fr(pd_['BonusMalus']['freq_glm'][50], 2)}, la tranche "
                 "76-100 du GLM étant elle aussi uniforme. Piste, non testée ici : affiner ces tranches dans le GLM, "
                 "et garder LightGBM comme modèle de contrôle pour repérer les segments mal classés.")
    else:
        tarif = ("**Le GLM reste le tarif** : à pouvoir de classement non distinguable, il donne des relativités "
                 "lisibles, explicables et ajustables variable par variable. LightGBM sert de modèle de contrôle.")

    c_a, c_b = r.choix["a"], r.choix["b"]
    lignes_choix = [
        ["(a) Tweedie, prime par année", c_a[0]["num_leaves"], c_a[0]["min_child_samples"], c_a[1], fr(c_a[2], 6)],
        ["(b) Poisson, fréquence", c_b[0]["num_leaves"], c_b[0]["min_child_samples"], c_b[1], fr(c_b[2], 6)],
    ]
    validation = int(round(PART_VALIDATION * 100))

    rapport = f"""# GLM ou LightGBM ?

Fichier produit par `modeling/lgbm.py`. Même découpage que les GLM (par profil tarifaire, graine {GRAINE}),
même seuil p99 appris sur le train ({fr(jeu.seuil, 2)}) et même charge de mutualisation ({fr(r.charge, 2)} par sinistre).
Primes par année d'exposition, sur le test. Montants dans l'unité monétaire de la source.

## Les modèles comparés

- **GLM :** fréquence Poisson x (coût Gamma + charge), celui de [la prime pure](pure_premium.md), hypothèse « au hasard ».
- **LightGBM Tweedie (a) :** cible = charge du contrat / exposition, poids = exposition, puissance de variance {fr(PUISSANCE, 1)}.
  Charge du contrat = montants écrêtés au seuil + charge de mutualisation par sinistre chiffré.
- **LightGBM Poisson x Gamma (b) :** fréquence LightGBM (nombre de sinistres, log de l'exposition en score initial),
  multipliée par le même coût Gamma + charge que le GLM. Seule la fréquence change.

Variables : `VehPower`, `VehAge`, `DrivAge`, `BonusMalus` et log(`Density`) en valeurs brutes (sans tranches),
`VehBrand`, `VehGas` et `Region` en catégories. `Area` est écartée, comme dans les GLM.

**Montants manquants, hypothèse « au hasard » (non démontrée) :** dans la cible de (a), chaque sinistre sans montant
vaut le coût Gamma prédit pour son contrat + la charge. C'est l'hypothèse du GLM : à variables égales, un sinistre
sans montant coûte comme un sinistre chiffré. La cible de (a) emprunte donc le modèle de coût du GLM pour ces sinistres.

## Réglage (train seulement)

Validation : {validation} % des profils du train, tirés par profil (graine {GRAINE}) ; le test n'y sert pas.
Taux d'apprentissage {fr(TAUX, 2)}, arrêt après {ARRET} tours sans progrès. Grille : nombre de feuilles x effectif minimal par feuille.
Le modèle retenu est réajusté sur tout le train avec le nombre de tours trouvé.

{tableau(["Variante", "Feuilles", "Effectif minimal", "Tours", "Déviance de validation"], lignes_choix)}

<details>
<summary>Grille complète</summary>

(a) Tweedie :

{tableau(["Feuilles", "Effectif minimal", "Tours", "Déviance de validation"], r.reglages["a"], texte=0)}

(b) Poisson :

{tableau(["Feuilles", "Effectif minimal", "Tours", "Déviance de validation"], r.reglages["b"], texte=0)}

</details>

## Recoupement du GLM avec les autres rapports

{tableau(["Mesure", "Ce script", "Rapport", "Source"], controles)}

## Comparaison sur le test

{tableau(["Modèle", "Gini, montants observés", "IC 95 % (bootstrap par profil)", f"Déviance Tweedie (p = {fr(PUISSANCE, 1)})",
          "Déviance Poisson (fréquence)", "Prime moyenne prédite", "Prédit / observé"], lignes_comp)}

- Gini : montants observés, manquants à 0, contrats rangés par prime prédite (comme dans [la prime pure](pure_premium.md)).
- Déviance Tweedie : sur la cible de (a), pondérée par l'exposition. Prime unique du train ({fr(jeu.baseline["prime_pure"], 2)}) : {fr(base_tw[PUISSANCE], 4)}.
- Déviance Poisson : moyenne par contrat, en nombres de sinistres. Fréquence unique du train : {fr(base_freq, 6)}.
- Prédit / observé : prime observée au hasard sur le test = {fr(obs_hasard, 2)}.

![Lorenz](lorenz_glm_lgbm.png)

## Les écarts dépassent-ils le bruit ?

{fr(TIRAGES)} tirages avec remise des profils du test (graine {GRAINE}, les mêmes que [la prime pure](pure_premium.md)),
modèles fixés. Pour chaque tirage, la mesure de LightGBM moins celle du GLM.

{tableau(["Variante", "Mesure", "Écart (LightGBM moins GLM)", "IC 95 % de l'écart", "Tirages où LightGBM fait mieux", "Lecture"], lignes_diff, texte=2)}

Contrôle de la puissance Tweedie (déviance seulement, modèles inchangés) :

{tableau(["Puissance", "Prime unique du train"] + MODELES, lignes_controle)}

## Stabilité sur {n_stab} autres découpages

Graines {GRAINES_STABILITE[0]} à {GRAINES_STABILITE[-1]} d'[`evaluate.py`](evaluate.md) : nouveau découpage, GLM et LightGBM
réajustés sur chaque train avec les réglages retenus ci-dessus (sans nouveau réglage), mesurés sur chaque test.
Le Gini du GLM est recoupé avec `evaluate.md`.

{tableau(["Graine", "Gini GLM", "Gini (a)", "Gini (b)", "Gini (b) moins GLM", "Déviance Poisson GLM", "Déviance Poisson (b)"], lignes_stab, texte=0)}

Les découpages se recouvrent : ce n'est pas un intervalle de confiance, mais un contrôle que l'écart ne tient pas
à un seul tirage.

## Niveau

{tableau(["", "Prime par année", "IC 95 % de l'observé", "Prédit / observé (IC 95 %)"], lignes_niveau)}

Les intervalles du rapport prédit / observé tiennent les modèles fixes : ils mesurent l'aléa du test seulement.

## Calibration par décile de prime prédite (test)

Dix groupes d'exposition égale, rangés par la prime de chaque modèle. Observé au hasard = fréquence observée du
décile x coût moyen observé du décile.

{tableau(["Décile", "GLM prédit", "GLM observé", "(a) prédit", "(a) observé", "(b) prédit", "(b) observé"], lignes_cal, texte=0)}

{tableau(["Modèle", "Écart absolu moyen prédit / observé"], lignes_ecart)}

## Trois segments à surveiller (test)

Primes par année d'exposition. Sur ces petits segments, quelques gros sinistres font varier l'observé : l'écart
entre prédit et observé n'est pas testé ici.

{tableau(["Segment", "Contrats", "Exposition", "Sinistres", "Sinistres chiffrés", "Observée, à 0", "Observée, au hasard"]
         + MODELES, lignes_seg)}

## Ce que LightGBM regarde

![Importance](lgbm_importance.png)

{tableau(["Variable", "Gain, Tweedie (a)", "Gain, Poisson (b)"], lignes_imp)}

Le gain mesure la baisse de perte apportée par les coupures sur chaque variable ; il ne dit pas le sens de l'effet.

### Âge du conducteur et BonusMalus

![Dépendance partielle](lgbm_dependance.png)

Pour {fr(ECHANTILLON_PD)} contrats tirés dans le train, la variable est fixée à chaque valeur, et la prédiction moyenne
est divisée par celle des mêmes contrats non modifiés. Même calcul pour le GLM (marches : ses tranches).
BonusMalus est tracé de 50 à 150 : au-delà, l'exposition est très faible.

{tableau(["Variable", "Valeur", "Fréquence GLM", "Fréquence LightGBM (b)", "Prime GLM", "Prime LightGBM (a)"], lignes_pd)}

La dépendance partielle fait varier une variable en gardant les autres : pour des variables liées (âge et BonusMalus),
elle crée des profils rares, et sa lecture reste descriptive.

Les irrégularités de LightGBM tombent sur des valeurs peu exposées : les 85 ans et plus font {fr(100 * part_vieux, 2)} %
de l'exposition du train, et entre 51 et 100, {fr(100 * multiples, 1)} % de l'exposition de BonusMalus est sur les multiples
de 4. Ailleurs, LightGBM suit en partie le bruit du train ; un tarif ne reprendrait pas ces pics tels quels.

## Verdict

{verdict}

{tarif}

## Limites

- Un seul découpage train / test ; [l'évaluation](evaluate.md) montre que le Gini du GLM varie de 0,180 à 0,430 selon le découpage.
- Les bootstraps tiennent les modèles fixes : l'incertitude d'ajustement n'y est pas.
- Réglage volontairement léger ({len(GRILLE)} combinaisons par variante) : un réglage plus poussé pourrait changer les écarts.
- La cible de (a) et le coût de (b) reposent sur le Gamma du GLM pour les sinistres sans montant : la comparaison
  ne teste pas l'hypothèse « au hasard », elle la suppose.
"""
    RAPPORT.write_text(rapport, encoding="utf-8", newline="\n")
    print(rapport)
    print(f"Écrit : {RAPPORT.relative_to(ROOT)}, {LORENZ.relative_to(ROOT)}, {IMPORTANCE.relative_to(ROOT)}, {DEPENDANCE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
