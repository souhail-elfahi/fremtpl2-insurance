"""Le manque de montant dépend-il des variables observées ? Régression logistique sur les contrats sinistrés.

Écrit reports/missing_logit.md.
"""
import sys

import numpy as np
import statsmodels.api as sm
from sklearn.metrics import roc_auc_score

from data import CATEGORIELLES, ROOT, construire
from freq_glm import fr, matrice, ordonner, relativite, tableau, texte_rel

SEUIL_P = 0.05
RAPPORT = ROOT / "reports" / "missing_logit.md"


def sinistres_declares(contrats, x):
    """Contrats sinistrés : variables préparées, et cible « aucun montant »."""
    masque = (contrats["ClaimNb"] > 0).to_numpy()
    cible = (contrats.loc[masque, "n_amount_lines"] == 0).to_numpy(int)
    return x.loc[masque], cible


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jeu = construire()
    x_train, y_train = sinistres_declares(jeu.train, jeu.x_train)
    x_test, y_test = sinistres_declares(jeu.test, jeu.x_test)
    m_train, m_test = matrice(x_train, jeu), matrice(x_test, jeu)

    logit = sm.Logit(y_train, m_train).fit(method="newton", maxiter=100, disp=False)
    if not logit.mle_retvals["converged"]:
        raise RuntimeError("Le logit n'a pas convergé.")
    auc_test = roc_auc_score(y_test, logit.predict(m_test))
    auc_train = roc_auc_score(y_train, logit.predict(m_train))
    p = logit.llr_pvalue
    texte_p = "inférieure à 1e-300" if p < 1e-300 else f"{p:.2e}".replace(".", ",")

    resume = [
        ["Contrats sinistrés (train / test)", f"{fr(len(y_train))} / {fr(len(y_test))}"],
        ["Sans aucun montant (train / test)", f"{fr(100 * y_train.mean(), 1)} % / {fr(100 * y_test.mean(), 1)} %"],
        ["AUC sur le test", fr(auc_test, 3)],
        ["AUC sur le train", fr(auc_train, 3)],
        ["Test du rapport de vraisemblance : chi2", fr(logit.llr, 1)],
        ["Degrés de liberté", fr(logit.df_model)],
        ["Valeur p", texte_p],
        ["Pseudo R2 de McFadden", fr(logit.prsquared, 3)],
    ]

    lignes = []
    for nom in CATEGORIELLES:
        for modalite in ordonner(nom, jeu.niveaux[nom]):
            masque = (x_train[nom] == modalite).to_numpy()
            debut = [nom, modalite, fr(masque.sum()), f"{fr(100 * y_train[masque].mean(), 1)} %"]
            if modalite == jeu.references[nom]:
                fin = ["1,000", "référence"]
            else:
                fin = list(texte_rel(relativite(logit.params, logit.bse, f"{nom}={modalite}")))
            lignes.append(debut + fin)
    lignes.append(["log(Density)", "par unité", fr(len(y_train)), f"{fr(100 * y_train.mean(), 1)} %",
                   *texte_rel(relativite(logit.params, logit.bse, "log_density"))])

    if p < SEUIL_P:
        etabli = (f"**Établi :** le manque dépend des variables observées (chi2 = {fr(logit.llr, 1)}, "
                  f"{fr(logit.df_model)} degrés de liberté, p {texte_p}) : l'hypothèse MCAR est rejetée.")
    else:
        etabli = (f"**Non rejeté :** aucune dépendance détectée aux variables observées (p = {texte_p}) : "
                  "l'hypothèse MCAR n'est pas rejetée.")
    conclusion = [
        etabli,
        f"**Portée :** ces variables repèrent les contrats sans montant avec une AUC de {fr(auc_test, 3)} "
        "sur le test (0,5 correspond au hasard).",
        "**Non établi :** le lien entre le manque et le montant inconnu ; MAR et MNAR restent indiscernables, "
        "donc aucune hypothèse sur le coût des sinistres manquants n'est démontrée.",
    ]

    rapport = f"""# Logit : à quoi tient l'absence de montant ?

Fichier produit par `modeling/missing_logit.py`. Contrats avec au moins un sinistre déclaré.
Variable expliquée : aucun montant enregistré (`has_amount` faux). Variables de la fréquence, plus `Area`.

## Conclusion

{chr(10).join("- " + ligne for ligne in conclusion)}

## Résumé

{tableau(["Mesure", "Valeur"], resume)}

## Rapports de cotes

Au-dessus de 1, le montant manque plus souvent qu'à la modalité de référence, à variables égales.
`Area` et `log(Density)` sont très corrélées : leurs effets ne s'interprètent pas séparément.

{tableau(["Variable", "Modalité", "Contrats sinistrés (train)", "Sans montant", "Rapport de cotes", "IC 95 %"], lignes, texte=2)}
"""
    RAPPORT.write_text(rapport, encoding="utf-8", newline="\n")
    print(rapport)
    print(f"Écrit : {RAPPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
