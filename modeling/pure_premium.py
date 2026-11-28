"""Prime pure modélisée = fréquence GLM x (coût Gamma + charge de mutualisation).

Évaluation sur le test (Lorenz, Gini, calibration), bootstrap de la prime pure du portefeuille
et sensibilité au seuil et à l'hypothèse sur les montants manquants.
Écrit reports/pure_premium.md et reports/lorenz.png.
"""
import sys

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from data import GRAINE, PROFIL, ROOT, construire
from freq_glm import EXCLUES, ajuster_poisson, deciles_exposition, fr, matrice, tableau
from sev_glm import ajuster_gamma, predire_cout

SEUILS = [("p95", 0.95), ("p99", 0.99), ("p99,5", 0.995)]
PRINCIPAL = "p99"
TIRAGES = 1000
BORNE_DEPASSEMENT = 0.001  # borne citée dans le README pour les courbes de Lorenz
RAPPORT = ROOT / "reports" / "pure_premium.md"
GRAPHIQUE = ROOT / "reports" / "lorenz.png"


def primes_observees(df: pd.DataFrame) -> tuple[float, float]:
    """(manquants à 0, manquants au hasard) sur un ensemble de contrats."""
    montant, expo = df["total_amount"].fillna(0).sum(), df["exposure_capped"].sum()
    a_zero = montant / expo
    au_hasard = df["ClaimNb"].sum() / expo * montant / df["n_amount_lines"].sum()
    return a_zero, au_hasard


def courbe_lorenz(ordre, exposition, pertes, poids):
    x = np.concatenate([[0.0], np.cumsum((exposition * poids)[ordre])])
    y = np.concatenate([[0.0], np.cumsum((pertes * poids)[ordre])])
    return x / x[-1], y / y[-1]


def gini(ordre, exposition, pertes, poids) -> float:
    x, y = courbe_lorenz(ordre, exposition, pertes, poids)
    return 1 - 2 * np.trapezoid(y, x)


def tirer_profils(n_profils: int, rng):
    """Poids d'un tirage avec remise des profils : nombre de fois que chaque profil est tiré."""
    return np.bincount(rng.integers(0, n_profils, n_profils), minlength=n_profils)


def intervalle(valeurs) -> tuple[float, float]:
    bas, haut = np.percentile(valeurs, [2.5, 97.5])
    return float(bas), float(haut)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jeu = construire()
    train, test = jeu.train, jeu.test
    e_train, e_test = train["exposure_capped"].to_numpy(), test["exposure_capped"].to_numpy()
    m_train, m_test = matrice(jeu.x_train, jeu, sans=EXCLUES), matrice(jeu.x_test, jeu, sans=EXCLUES)

    # deux fréquences : tous les sinistres déclarés (au hasard) ou seulement les sinistres chiffrés (à 0)
    declares = ajuster_poisson(m_train, train["ClaimNb"].to_numpy(float), e_train)
    chiffres = ajuster_poisson(m_train, train["n_amount_lines"].to_numpy(float), e_train)
    freq_hasard = np.exp(m_test.to_numpy() @ declares.params.to_numpy())
    freq_zero = np.exp(m_test.to_numpy() @ chiffres.params.to_numpy())

    # sensibilité : un Gamma et une charge par seuil
    montants_train = jeu.sinistres.loc[jeu.sinistres["IDpol"].isin(train["IDpol"]), "ClaimAmount"]
    jeunes = (jeu.x_test["DrivAge"] == "18-25").to_numpy()
    moyenne = lambda prime, masque=slice(None): float(np.average(prime[masque], weights=e_test[masque]))
    lignes_sens, lignes_jeunes, principal = [], [], None
    for nom, quantile in SEUILS:
        seuil = float(montants_train.quantile(quantile))
        _, _, gamma, charge, _ = ajuster_gamma(jeu, seuil)
        severite = predire_cout(gamma, jeu, jeu.x_test) + charge
        zero, hasard = freq_zero * severite, freq_hasard * severite
        lignes_sens.append([nom, fr(seuil, 2), fr(charge, 2), fr(moyenne(zero), 2), fr(moyenne(hasard), 2)])
        lignes_jeunes.append([nom, fr(moyenne(zero, jeunes), 2), fr(moyenne(hasard, jeunes), 2)])
        if nom == PRINCIPAL:
            if not np.isclose(seuil, jeu.seuil):
                raise AssertionError("Le p99 recalculé diffère de celui du socle.")
            principal = {"zero": zero, "hasard": hasard, "charge": charge, "seuil": seuil}
        print(f"seuil {nom} : fait", flush=True)
    obs_zero, obs_hasard = primes_observees(test)
    obs_j_zero, obs_j_hasard = primes_observees(test[jeunes])
    lignes_sens.append(["observé sur le test", "", "", fr(obs_zero, 2), fr(obs_hasard, 2)])
    lignes_jeunes.append(["observé sur le test", fr(obs_j_zero, 2), fr(obs_j_hasard, 2)])

    # Lorenz et Gini : contrats rangés par prime modélisée croissante
    montant = test["total_amount"].fillna(0).to_numpy()
    manquants = (test["ClaimNb"] - test["n_amount_lines"]).to_numpy()
    cout_test = montant.sum() / test["n_amount_lines"].sum()
    pertes = {
        "Montants observés (manquants à 0)": montant,
        "Manquants imputés au coût moyen (au hasard)": montant + manquants * cout_test,
        "Montants écrêtés au p99 (manquants à 0)": test["total_ecrete_train"].fillna(0).to_numpy(),
    }
    ordre = np.argsort(principal["hasard"], kind="stable")
    groupes_test = test.groupby(PROFIL, sort=True).ngroup().to_numpy()
    rng = np.random.default_rng(GRAINE)
    tirages_gini = {nom: np.empty(TIRAGES) for nom in pertes}
    for t in range(TIRAGES):
        poids = tirer_profils(groupes_test.max() + 1, rng)[groupes_test]
        for nom, p in pertes.items():
            tirages_gini[nom][t] = gini(ordre, e_test, p, poids)
    un = np.ones(len(test))
    lignes_gini = []
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    ax.plot([0, 1], [0, 1], color="#1C1C1C", linestyle="--", linewidth=1, label="Baseline (prime identique) : Gini 0")
    for (nom, p), couleur in zip(pertes.items(), ["#1F4E9C", "#B3261E", "#C29200"]):
        g = gini(ordre, e_test, p, un)
        bas, haut = intervalle(tirages_gini[nom])
        x, y = courbe_lorenz(ordre, e_test, p, un)
        depassement = float((y - x).max())  # positif si la courbe passe au-dessus de la diagonale
        if not depassement < BORNE_DEPASSEMENT:
            raise AssertionError(f"{nom} : la courbe dépasse la diagonale de {depassement:.5f}, au-delà de la borne écrite.")
        lignes_gini.append([nom, fr(g, 3), f"{fr(bas, 3)} à {fr(haut, 3)}", fr(depassement, 5)])
        ax.plot(x, y, color=couleur, linewidth=1.4, label=f"{nom} : Gini {fr(g, 3)}")
    virgule = FuncFormatter(lambda v, _: fr(v, 1))
    ax.xaxis.set_major_formatter(virgule)
    ax.yaxis.set_major_formatter(virgule)
    ax.set_title("Courbes de Lorenz sur le test", pad=12)
    ax.set_xlabel("Part cumulée de l'exposition (primes croissantes)")
    ax.set_ylabel("Part cumulée des montants")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(GRAPHIQUE, dpi=150)
    plt.close(fig)

    # calibration par décile de prime prédite (exposition égale)
    decile = deciles_exposition(principal["hasard"] * e_test, e_test)
    base_zero = train["total_amount"].fillna(0).sum() / e_train.sum()
    base_hasard = jeu.baseline["prime_pure"]
    lignes_cal, ecarts = [], {k: [] for k in ("mz", "bz", "mh", "bh")}
    for d in range(1, 11):
        s = decile == d
        o_zero, o_hasard = primes_observees(test[s])
        p_zero, p_hasard = moyenne(principal["zero"], s), moyenne(principal["hasard"], s)
        for cle, ecart in (("mz", p_zero - o_zero), ("bz", base_zero - o_zero),
                           ("mh", p_hasard - o_hasard), ("bh", base_hasard - o_hasard)):
            ecarts[cle].append(abs(ecart))
        lignes_cal.append([d, fr(e_test[s].sum()), fr(p_zero, 1), fr(o_zero, 1), fr(p_hasard, 1), fr(o_hasard, 1),
                           fr(test.loc[s, "total_amount"].max())])
    lignes_ecart = [
        ["Manquants à 0", fr(np.mean(ecarts["mz"]), 1), fr(np.mean(ecarts["bz"]), 1), fr(base_zero, 2)],
        ["Manquants au hasard", fr(np.mean(ecarts["mh"]), 1), fr(np.mean(ecarts["bh"]), 1), fr(base_hasard, 2)],
    ]

    # bootstrap de la prime pure observée du portefeuille entier, par profil
    tout = pd.concat([train, test]).sort_values("IDpol")
    groupes = tout.groupby(PROFIL, sort=True).ngroup().to_numpy()
    n_profils = groupes.max() + 1
    if n_profils != jeu.profils["total"]:
        raise AssertionError("Nombre de profils inattendu.")
    somme = lambda colonne: np.bincount(groupes, weights=tout[colonne].fillna(0).to_numpy(float), minlength=n_profils)
    a_montant, a_expo = somme("total_amount"), somme("exposure_capped")
    a_sin, a_lignes = somme("ClaimNb"), somme("n_amount_lines")
    rng = np.random.default_rng(GRAINE)
    boot = np.empty((TIRAGES, 2))
    for t in range(TIRAGES):
        w = tirer_profils(n_profils, rng)
        m, ex = w @ a_montant, w @ a_expo
        boot[t] = m / ex, (w @ a_sin) / ex * m / (w @ a_lignes)
    estimation = primes_observees(tout)
    lignes_boot = []
    for i, nom in enumerate(["Manquants à 0", "Manquants au hasard"]):
        bas, haut = intervalle(boot[:, i])
        lignes_boot.append([nom, fr(estimation[i], 2), f"{fr(bas, 2)} à {fr(haut, 2)}"])

    # les trois bases de calcul des primes observées : mêmes formules, populations différentes
    lignes_bases = []
    for nom, df in (("Train", train), ("Test", test), ("Portefeuille (train + test)", tout)):
        a_zero, au_hasard = primes_observees(df)
        lignes_bases.append([nom, fr(len(df)), fr(df["exposure_capped"].sum(), 1), fr(a_zero, 2), fr(au_hasard, 2)])
    modele_zero, modele_hasard = moyenne(principal["zero"]), moyenne(principal["hasard"])
    lignes_niveau = [
        [nom, fr(modele, 2), fr(observe, 2), f"{fr(100 * (modele / observe - 1), 1)} %"]
        for nom, modele, observe in (("Manquants à 0", modele_zero, obs_zero),
                                     ("Manquants au hasard", modele_hasard, obs_hasard))
    ]

    rapport = f"""# Prime pure

Fichier produit par `modeling/pure_premium.py`. Montants dans l'unité monétaire de la source.

## Unité et bases de calcul

**Toutes les primes de ce rapport sont des montants par année d'exposition**, et non par contrat : un total de montants
rapporté à un total d'années (`exposure_capped`). Les montants sont bruts (non écrêtés) et excluent les sinistres orphelins.

- **Observée, à 0** = montants / années d'exposition.
- **Observée, au hasard** = (sinistres déclarés / années) x (montants / sinistres chiffrés).

La même formule donne des valeurs différentes selon la **base**, c'est-à-dire la population sur laquelle elle est calculée :

{tableau(["Base", "Contrats", "Années d'exposition", "Observée, à 0", "Observée, au hasard"], lignes_bases)}

Le test ({fr(obs_zero, 2)} et {fr(obs_hasard, 2)}) sert à évaluer le modèle, ajusté sur le train. Le portefeuille
({fr(estimation[0], 2)} et {fr(estimation[1], 2)}) est l'estimation d'ensemble, celle de l'intervalle de confiance.

## Modèle

Prime modélisée de chaque contrat, par année d'exposition : **fréquence GLM x (coût Gamma + charge de mutualisation)**.
Le coût attendu sur la période d'un contrat est cette prime multipliée par son exposition.
Modèle principal : seuil {PRINCIPAL} ({fr(principal["seuil"], 2)}, calculé sur le train), charge {fr(principal["charge"], 2)} par sinistre.

- **Au hasard :** fréquence ajustée sur tous les sinistres déclarés. Le manque est supposé au hasard à variables égales.
- **À 0 :** fréquence ajustée sur les seuls sinistres chiffrés.

## Niveau moyen (base : test, par année d'exposition)

Moyenne des primes modélisées, pondérée par l'exposition, face à la prime observée.

{tableau(["Hypothèse", "Modélisée", "Observée", "Écart du modèle"], lignes_niveau)}

## Courbes de Lorenz et indice de Gini (base : test, indice sans unité)

![Lorenz](lorenz.png)

{tableau(["Montants évalués", "Gini", "IC 95 % (bootstrap par profil)", "Dépassement maximal de la diagonale"], lignes_gini)}

Dépassement maximal : plus grand écart de la courbe au-dessus de la diagonale, en part cumulée des montants.

## Calibration par décile de prime prédite (base : test)

Primes par année d'exposition. « Exposition » est en années. La dernière colonne est le montant total d'un seul
contrat sur sa période, non rapporté à une année.

{tableau(["Décile", "Exposition", "Prédit, à 0", "Observé, à 0", "Prédit, au hasard", "Observé, au hasard", "Plus gros montant d'un contrat"], lignes_cal)}

« Observé, au hasard » : fréquence observée du décile x coût moyen observé du décile.

Écart absolu moyen entre prédit et observé sur les dix déciles du test, par année d'exposition.
La baseline est une prime unique calculée sur le train.

{tableau(["Hypothèse", "Écart du modèle", "Écart de la baseline", "Prime de la baseline (train)"], lignes_ecart)}

## Intervalle de confiance de la prime pure (base : portefeuille entier)

Prime pure **observée**, par année d'exposition, sur les {fr(len(tout))} contrats, {fr(TIRAGES)} tirages avec remise des {fr(n_profils)} profils.
L'intervalle mesure l'aléa d'échantillonnage, pas l'incertitude sur l'hypothèse des montants manquants.
Avec quelques sinistres très grands, il reste approximatif.

{tableau(["Hypothèse", "Prime pure", "IC 95 %"], lignes_boot)}

## Sensibilité de la prime modélisée (base : test, par année d'exposition)

La dernière ligne est observée et ne dépend pas du seuil.

{tableau(["Seuil", "Valeur du seuil (train)", "Charge par sinistre", "Manquants à 0", "Manquants au hasard"], lignes_sens)}

La mutualisation redistribue l'excédent : changer de seuil déplace surtout la prime entre contrats.

Conducteurs de 18-25 ans (base : les {fr(jeunes.sum())} contrats de 18-25 ans du test,
{fr(e_test[jeunes].sum(), 1)} années ; par année d'exposition) :

{tableau(["Seuil", "Manquants à 0", "Manquants au hasard"], lignes_jeunes)}
"""
    RAPPORT.write_text(rapport, encoding="utf-8", newline="\n")
    print(rapport)
    print(f"Écrit : {RAPPORT.relative_to(ROOT)} et {GRAPHIQUE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
