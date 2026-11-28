"""GLM de sévérité (Gamma, lien log) sur les montants écrêtés, et mutualisation de l'excédent.

Une observation par sinistre chiffré. Écrit reports/sev_glm.md et reports/sev_residuals.png.
"""
import sys

import matplotlib

matplotlib.use("Agg")

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.metrics import mean_gamma_deviance

from data import CATEGORIELLES, DB_PATH, ROOT, Jeu, construire
from freq_glm import fr, matrice, ordonner, relativite, tableau, texte_rel

EXCLUES = ("Area",)  # corrélée à 0,97 avec log(Density)
RAPPORT = ROOT / "reports" / "sev_glm.md"
GRAPHIQUE = ROOT / "reports" / "sev_residuals.png"


def lignes_sinistres(jeu: Jeu, contrats: pd.DataFrame, x: pd.DataFrame, seuil: float) -> pd.DataFrame:
    """Une ligne par sinistre chiffré des contrats donnés, avec leurs variables et le montant écrêté."""
    cles = contrats[["IDpol"]].join(x)
    lignes = jeu.sinistres.merge(cles, on="IDpol", how="inner", validate="many_to_one")
    if len(lignes) != contrats["n_amount_lines"].sum():
        raise AssertionError("Le nombre de sinistres chiffrés diffère de celui du mart.")
    lignes["montant"] = lignes["ClaimAmount"].clip(upper=seuil)
    return lignes


def ajuster_gamma(jeu: Jeu, seuil: float):
    """Ajuste le Gamma sur le train écrêté à `seuil`.

    Mutualisation au prorata des sinistres : l'excédent écrêté du train, divisé par le nombre
    de sinistres chiffrés du train, devient un montant fixe ajouté au coût de chaque sinistre.
    """
    train = lignes_sinistres(jeu, jeu.train, jeu.x_train, seuil)
    m = matrice(train, jeu, sans=EXCLUES)
    famille = sm.families.Gamma(link=sm.families.links.Log())
    modele = sm.GLM(train["montant"].to_numpy(), m, family=famille).fit(maxiter=200)
    if not modele.converged:
        raise RuntimeError("Le GLM Gamma n'a pas convergé.")
    excedent = float((train["ClaimAmount"] - train["montant"]).sum())
    return train, m, modele, excedent / len(train), excedent


def predire_cout(modele, jeu: Jeu, x: pd.DataFrame) -> np.ndarray:
    """Coût écrêté prédit, avant charge de mutualisation."""
    return np.exp(matrice(x, jeu, sans=EXCLUES).to_numpy() @ modele.params.to_numpy())


def graphique_residus(residus: np.ndarray, prediction: np.ndarray, montants: pd.Series, echelle: float):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
    bleu, rouge = "#1F4E9C", "#B3261E"

    axes[0].scatter(prediction, residus, s=3, alpha=0.15, color=bleu, rasterized=True)
    axes[0].axhline(0, color=rouge, linewidth=1)
    axes[0].set_xscale("log")
    axes[0].set_title("Résidus de déviance selon le coût prédit")
    axes[0].set_xlabel("Coût prédit (échelle log)")
    axes[0].set_ylabel("Résidu de déviance")

    (theoriques, ordonnes), _ = stats.probplot(residus / np.sqrt(echelle), dist="norm")
    axes[1].plot(theoriques, ordonnes, ".", markersize=3, color=bleu, rasterized=True)
    bornes = [theoriques.min(), theoriques.max()]
    axes[1].plot(bornes, bornes, color=rouge, linewidth=1)
    axes[1].set_title("Quantiles des résidus réduits")
    axes[1].set_xlabel("Loi normale")
    axes[1].set_ylabel("Observés")

    axes[2].hist(montants, bins=np.logspace(0, np.log10(montants.max()), 160), color=bleu)
    axes[2].set_xscale("log")
    axes[2].set_title("Montants écrêtés du train")
    axes[2].set_xlabel("Montant (échelle log, unité de la source)")
    axes[2].set_ylabel("Sinistres")

    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(GRAPHIQUE, dpi=130)
    plt.close(fig)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jeu = construire()
    train, m_train, gamma, charge, excedent = ajuster_gamma(jeu, jeu.seuil)
    test = lignes_sinistres(jeu, jeu.test, jeu.x_test, jeu.seuil)
    y_train, y_test = train["montant"].to_numpy(), test["montant"].to_numpy()

    pred_train = np.asarray(gamma.mu)
    pred_test = predire_cout(gamma, jeu, test)
    moyenne = y_train.mean()
    dev_modele = mean_gamma_deviance(y_test, pred_test)
    dev_base = mean_gamma_deviance(y_test, np.full(len(y_test), moyenne))
    graphique_residus(np.asarray(gamma.resid_deviance), pred_train, train["montant"], gamma.scale)

    frequents = train["ClaimAmount"].value_counts().head(4)
    part_frequents = 100 * frequents.sum() / len(train)
    total_brut = float(train["ClaimAmount"].sum())

    # coûts bruts observés, portefeuille entier (train et test)
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        cout_jeunes = con.execute(
            "SELECT cout_moyen_observe FROM mart_segments WHERE variable = 'DrivAge' AND modalite = '18-25'"
        ).fetchone()[0]
        cout_tous = con.execute(
            "SELECT SUM(total_amount) / SUM(n_amount_lines) FROM mart_policy_claims").fetchone()[0]

    # contrôle de l'hypothèse de mutualisation, sur le train
    depassement = train.assign(au_dessus=train["ClaimAmount"] > jeu.seuil, exces=train["ClaimAmount"] - train["montant"])
    par_age = depassement.groupby("DrivAge").agg(
        n=("au_dessus", "size"), au_dessus=("au_dessus", "sum"), exces=("exces", "mean"))
    lignes_age = [[age, fr(l.n), fr(l.au_dessus), f"{fr(100 * l.au_dessus / l.n, 2)} %", fr(l.exces, 2)]
                  for age in ordonner("DrivAge", list(par_age.index)) for l in [par_age.loc[age]]]
    lignes_age.append(["Tous", fr(len(train)), fr(depassement["au_dessus"].sum()),
                       f"{fr(100 * depassement['au_dessus'].mean(), 2)} %", fr(charge, 2)])

    lignes_rel = []
    for nom in CATEGORIELLES:
        if nom in EXCLUES:
            continue
        for modalite in ordonner(nom, jeu.niveaux[nom]):
            masque = (train[nom] == modalite).to_numpy()
            debut = [nom, modalite, fr(masque.sum()), fr(y_train[masque].mean(), 2)]
            if modalite == jeu.references[nom]:
                fin = ["1,000", "référence"]
            else:
                fin = list(texte_rel(relativite(gamma.params, gamma.bse, f"{nom}={modalite}")))
            lignes_rel.append(debut + fin)
    lignes_rel.append(["log(Density)", "par unité", fr(len(train)), fr(moyenne, 2),
                       *texte_rel(relativite(gamma.params, gamma.bse, "log_density"))])

    resume = [
        ["Sinistres chiffrés (train / test)", f"{fr(len(train))} / {fr(len(test))}"],
        ["Seuil d'écrêtement (p99 du train)", fr(jeu.seuil, 2)],
        ["Coût moyen écrêté du train", fr(moyenne, 2)],
        ["Paramètres", fr(m_train.shape[1])],
        ["Dispersion (Pearson chi2 / ddl)", fr(gamma.scale, 3)],
        ["Montant écrêté prédit / observé, train", fr(pred_train.sum() / y_train.sum(), 4)],
        ["Montant écrêté prédit / observé, test", fr(pred_test.sum() / y_test.sum(), 4)],
        ["Déviance Gamma moyenne sur le test : GLM", fr(dev_modele, 5)],
        ["Déviance Gamma moyenne sur le test : coût moyen du train", fr(dev_base, 5)],
        ["Gain face au coût moyen", f"{fr(100 * (1 - dev_modele / dev_base), 2)} %"],
    ]
    pics = [[fr(montant, 2), fr(n), f"{fr(100 * n / len(train), 1)} %"] for montant, n in frequents.items()]

    rapport = f"""# GLM de sévérité

Fichier produit par `modeling/sev_glm.py`. Gamma, lien log, une observation par sinistre chiffré.
Mêmes variables que la fréquence, sauf `Area`. Montants dans l'unité monétaire de la source.

Les sinistres sans montant n'entrent pas dans le modèle : il suppose qu'à variables égales
ils coûtent comme les sinistres chiffrés, ce qui n'est pas démontré.

**Les intervalles de confiance de ce modèle Gamma sont indicatifs** : les montants répétés ci-dessous
contredisent la loi supposée.

## Découverte : des montants forfaitaires

**{fr(part_frequents, 1)} % des sinistres chiffrés du train prennent l'une de 4 valeurs.** L'hypothèse est celle
d'un barème d'indemnisation forfaitaire ; les données ne permettent pas de la confirmer.

{tableau(["Montant", "Sinistres", "Part"], pics, texte=0)}

## Résumé

{tableau(["Mesure", "Valeur"], resume)}

## Mutualisation de l'excédent écrêté

Excédent du train au-dessus du seuil : **{fr(excedent, 2)}**, soit {fr(100 * excedent / total_brut, 1)} % du montant brut.
Il est réparti au prorata des sinistres : **{fr(charge, 2)}** sont ajoutés au coût de chaque sinistre
({fr(excedent, 2)} / {fr(len(train))} sinistres chiffrés).

- **Hypothèse :** la probabilité qu'un sinistre dépasse le seuil est la même pour tous. Un montant fixe suppose
  aussi que le dépassement moyen, quand il a lieu, est le même pour tous.
- **Limite :** les 18-25 ans ont un coût moyen brut de {fr(cout_jeunes)} contre {fr(cout_tous)} pour l'ensemble
  (portefeuille entier), donc cette méthode peut les sous-tarifer.

Contrôle sur le train, par âge du conducteur :

{tableau(["Âge", "Sinistres chiffrés", "Au-dessus du seuil", "Part", "Excédent moyen par sinistre"], lignes_age)}

## Diagnostic des résidus

![Résidus](sev_residuals.png)

## Relativités (coût écrêté, avant mutualisation)

Références : la modalité la plus exposée du train. Intervalles indicatifs.

{tableau(["Variable", "Modalité", "Sinistres train", "Coût moyen écrêté", "Relativité", "IC 95 %"], lignes_rel, texte=2)}
"""
    RAPPORT.write_text(rapport, encoding="utf-8", newline="\n")
    print(rapport.split("## Diagnostic")[0])
    print(f"Écrit : {RAPPORT.relative_to(ROOT)} et {GRAPHIQUE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
