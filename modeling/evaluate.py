"""Les écarts mesurés sur le test dépassent-ils ce que donne le hasard ?

Trois tests : intervalle de la prime pure observée sur le test, stabilité sur 20 découpages,
calibration de la fréquence par décile. Écrit reports/evaluate.md.
Les valeurs communes avec les autres rapports sont recoupées avant tout calcul long.
"""
import re
import sys
from dataclasses import dataclass

import numpy as np

from data import GRAINE, PROFIL, ROOT, Jeu, construire
from freq_glm import EXCLUES, ajuster_poisson, deciles_exposition, ecart_calibration, fr, matrice, tableau
from pure_premium import gini, intervalle, primes_observees, tirer_profils
from sev_glm import ajuster_gamma, predire_cout

TIRAGES = 1000
GRAINES_DECOUPAGE = range(1, 21)  # 20 découpages ; celui de référence (graine 42) est à part
SEUIL = 0.05
RAPPORT = ROOT / "reports" / "evaluate.md"


@dataclass
class Ajustement:
    jeu: Jeu
    sinistres_attendus: np.ndarray  # par contrat du test, sur sa période
    prime_hasard: np.ndarray        # par année d'exposition
    prime_zero: np.ndarray          # par année d'exposition


def ajuster(graine: int) -> Ajustement:
    """Découpe par profil avec la graine donnée, puis réajuste fréquence et coût comme pure_premium.py."""
    jeu = construire(graine)
    train = jeu.train
    e_train, e_test = train["exposure_capped"].to_numpy(), jeu.test["exposure_capped"].to_numpy()
    m_train = matrice(jeu.x_train, jeu, sans=EXCLUES)
    m_test = matrice(jeu.x_test, jeu, sans=EXCLUES).to_numpy()
    declares = ajuster_poisson(m_train, train["ClaimNb"].to_numpy(float), e_train).params.to_numpy()
    chiffres = ajuster_poisson(m_train, train["n_amount_lines"].to_numpy(float), e_train).params.to_numpy()
    _, _, gamma, charge, _ = ajuster_gamma(jeu, jeu.seuil)
    severite = predire_cout(gamma, jeu, jeu.x_test) + charge
    return Ajustement(jeu, np.exp(m_test @ declares + np.log(e_test)),
                      np.exp(m_test @ declares) * severite, np.exp(m_test @ chiffres) * severite)


def mesurer(a: Ajustement) -> dict:
    """Niveau, Gini sur les montants observés et calibration de la fréquence, sur le test."""
    test = a.jeu.test
    e = test["exposure_capped"].to_numpy()
    observe_zero, observe_hasard = primes_observees(test)
    predit_hasard = float(np.average(a.prime_hasard, weights=e))
    predit_zero = float(np.average(a.prime_zero, weights=e))
    ordre = np.argsort(a.prime_hasard, kind="stable")
    montant = test["total_amount"].fillna(0).to_numpy()
    return {
        "observe_hasard": observe_hasard, "observe_zero": observe_zero,
        "predit_hasard": predit_hasard, "predit_zero": predit_zero,
        "ratio_hasard": predit_hasard / observe_hasard, "ratio_zero": predit_zero / observe_zero,
        "gini": float(gini(ordre, e, montant, np.ones(len(e)))),
        "ecart": ecart_calibration(a.sinistres_attendus, e, test["ClaimNb"].to_numpy(float)),
    }


def recouper(m: dict, ecart_avec: float) -> list:
    """Compare les valeurs du découpage de référence à celles déjà écrites dans reports/."""
    def lire(fichier: str, motif: str) -> tuple:
        trouve = re.search(motif, (ROOT / "reports" / fichier).read_text(encoding="utf-8"), re.MULTILINE)
        if trouve is None:
            raise AssertionError(f"Valeur introuvable dans {fichier} : {motif}")
        return trouve.groups()

    niveau = r"^\| Manquants {} \| ([\d,]+) \| ([\d,]+) \| [\d,]+ % \|"
    hasard = lire("pure_premium.md", niveau.format("au hasard"))
    zero = lire("pure_premium.md", niveau.format("à 0"))
    gini_rapport = lire("pure_premium.md", r"^\| Montants observés \(manquants à 0\) \| ([\d,]+) \|")[0]
    avec, sans = lire("freq_glm.md", r"observé / prédit : de ([\d,]+) à ([\d,]+)\)")
    controles = [
        ["Prime prédite, au hasard", fr(m["predit_hasard"], 2), hasard[0], "pure_premium.md"],
        ["Prime observée, au hasard", fr(m["observe_hasard"], 2), hasard[1], "pure_premium.md"],
        ["Prime prédite, à 0", fr(m["predit_zero"], 2), zero[0], "pure_premium.md"],
        ["Prime observée, à 0", fr(m["observe_zero"], 2), zero[1], "pure_premium.md"],
        ["Gini, montants observés", fr(m["gini"], 3), gini_rapport, "pure_premium.md"],
        ["Écart de calibration, sans `Area`", fr(m["ecart"], 3), sans, "freq_glm.md"],
        ["Écart de calibration, avec `Area`", fr(ecart_avec, 3), avec, "freq_glm.md"],
    ]
    differences = [c for c in controles if c[1] != c[2]]
    if differences:
        raise AssertionError(f"Recoupement en échec : {differences}")
    return controles


def groupes_profils(contrats) -> np.ndarray:
    return contrats.groupby(PROFIL, sort=True).ngroup().to_numpy()


def tester_niveau(ref: Ajustement, m: dict) -> list:
    """Test 1 : bootstrap par profil de la prime pure observée sur le test."""
    test = ref.jeu.test
    groupes = groupes_profils(test)
    n = groupes.max() + 1
    somme = lambda colonne: np.bincount(groupes, weights=test[colonne].fillna(0).to_numpy(float), minlength=n)
    montant, expo = somme("total_amount"), somme("exposure_capped")
    sinistres, lignes = somme("ClaimNb"), somme("n_amount_lines")
    rng = np.random.default_rng(GRAINE)
    tirages = {"hasard": np.empty(TIRAGES), "zero": np.empty(TIRAGES)}
    for t in range(TIRAGES):
        w = tirer_profils(n, rng)
        total, annees = w @ montant, w @ expo
        tirages["zero"][t] = total / annees
        tirages["hasard"][t] = (w @ sinistres) / annees * total / (w @ lignes)
    resultats = []
    for cle, nom in (("hasard", "Au hasard"), ("zero", "À 0")):
        bas, haut = intervalle(tirages[cle])
        predit = m[f"predit_{cle}"]
        resultats.append({"nom": nom, "observe": m[f"observe_{cle}"], "bas": bas, "haut": haut, "predit": predit,
                          "dedans": bas <= predit <= haut, "part_au_dessus": float((tirages[cle] >= predit).mean())})
    return resultats


def ecart_a_un(observes: np.ndarray, predits: np.ndarray) -> float:
    return float(np.abs(observes / predits - 1).mean())


def tester_calibration(ref: Ajustement) -> dict:
    """Test 3 : bootstrap par profil de l'écart moyen à 1 par décile de fréquence prédite.

    Les déciles sont ceux du test d'origine ; les modèles ne sont pas réajustés.
    Les trois calculs partagent les mêmes tirages.
    """
    jeu = ref.jeu
    test = jeu.test
    e_train, e_test = jeu.train["exposure_capped"].to_numpy(), test["exposure_capped"].to_numpy()
    reclames = test["ClaimNb"].to_numpy(float)
    avec_area = ajuster_poisson(matrice(jeu.x_train, jeu), jeu.train["ClaimNb"].to_numpy(float), e_train)
    attendus_avec = np.exp(matrice(jeu.x_test, jeu).to_numpy() @ avec_area.params.to_numpy() + np.log(e_test))
    groupes = groupes_profils(test)
    n = groupes.max() + 1

    def par_profil_et_decile(attendus):
        """Deux tableaux (profils, 10) : sinistres observés et attendus."""
        case = groupes * 10 + deciles_exposition(attendus, e_test) - 1
        obs, pred = (np.bincount(case, weights=v, minlength=n * 10).reshape(n, 10) for v in (reclames, attendus))
        if not np.isclose(ecart_a_un(obs.sum(0), pred.sum(0)), ecart_calibration(attendus, e_test, reclames)):
            raise AssertionError("L'agrégation par profil ne redonne pas l'écart d'origine.")
        return obs, pred

    obs_sans, pred_sans = par_profil_et_decile(ref.sinistres_attendus)
    obs_avec, pred_avec = par_profil_et_decile(attendus_avec)
    rapports = obs_sans.sum(0) / pred_sans.sum(0)  # observé / prédit de chaque décile, sans Area
    sans, avec = ecart_a_un(obs_sans.sum(0), pred_sans.sum(0)), ecart_a_un(obs_avec.sum(0), pred_avec.sum(0))

    rng = np.random.default_rng(GRAINE)
    t_sans, t_reference, t_avec = np.empty(TIRAGES), np.empty(TIRAGES), np.empty(TIRAGES)
    for t in range(TIRAGES):
        w = tirer_profils(n, rng)
        o, p = w @ obs_sans, w @ pred_sans
        t_sans[t] = ecart_a_un(o, p)
        # recentrage : chaque décile a alors un rapport observé / prédit de 1 en moyenne
        t_reference[t] = ecart_a_un(o, p * rapports)
        t_avec[t] = ecart_a_un(w @ obs_avec, w @ pred_avec)
    difference = t_sans - t_avec
    return {
        "sans": sans, "avec": avec, "ic_sans": intervalle(t_sans), "mediane_sans": float(np.median(t_sans)),
        "mediane_reference": float(np.median(t_reference)), "q95_reference": float(np.quantile(t_reference, 1 - SEUIL)),
        "part_reference": float((t_reference >= sans).mean()),
        "difference": sans - avec, "ic_difference": intervalle(difference),
        "part_difference_negative": float((difference <= 0).mean()),
    }


def pourcent(part: float) -> str:
    return f"{fr(100 * part, 1)} %"


def conclure_niveau(niveaux: list) -> str:
    dedans = [r["nom"].lower() for r in niveaux if r["dedans"]]
    dehors = [r["nom"].lower() for r in niveaux if not r["dedans"]]
    if not dehors:
        return ("Les deux primes prédites tombent dans l'intervalle à 95 %. Avec ce découpage, ce test **ne permet pas "
                "de distinguer l'écart du hasard d'échantillonnage du test**. Cela ne démontre pas que l'écart vient "
                "de l'échantillon : l'intervalle est seulement assez large pour contenir la prédiction.")
    if not dedans:
        return ("Les deux primes prédites tombent hors de l'intervalle à 95 % : **le hasard d'échantillonnage du test, "
                "à modèle fixé, ne suffit pas à expliquer l'écart**.")
    return (f"Le résultat dépend de l'hypothèse : prédiction dans l'intervalle ({', '.join(dedans)}), hors de "
            f"l'intervalle ({', '.join(dehors)}). **Ce test ne tranche pas.**")


def conclure_stabilite(reference: dict, repetitions: list) -> str:
    n = len(repetitions)
    phrases = []
    for cle, nom in (("ratio_hasard", "au hasard"), ("ratio_zero", "à 0")):
        v = np.array([r[cle] for r in repetitions])
        au_dessus = int((v > 1).sum())
        phrases.append(
            f"- **Niveau, {nom} :** le modèle surestime dans {au_dessus} découpages sur {n} et sous-estime dans "
            f"{n - au_dessus}. Rapport médian {fr(np.median(v), 3)} ; le découpage de référence "
            f"({fr(reference[cle], 3)}) est égalé ou dépassé par {int((v >= reference[cle]).sum())} découpages sur {n}.")
    for cle, nom, decimales in (("gini", "Gini", 3), ("ecart", "Écart de calibration", 3)):
        v = np.array([r[cle] for r in repetitions])
        phrases.append(
            f"- **{nom} :** de {fr(v.min(), decimales)} à {fr(v.max(), decimales)} ; la valeur de référence "
            f"({fr(reference[cle], decimales)}) est égalée ou dépassée par {int((v >= reference[cle]).sum())} "
            f"découpages sur {n}.")
    return "\n".join(phrases)


def conclure_calibration(c: dict) -> str:
    if c["part_reference"] < SEUIL:
        hasard = (f"- **{fr(c['sans'], 3)} se distingue du hasard** au seuil de {pourcent(SEUIL)} : seuls "
                  f"{pourcent(c['part_reference'])} des tirages de référence l'atteignent.")
    else:
        hasard = (f"- **{fr(c['sans'], 3)} ne se distingue pas du hasard** au seuil de {pourcent(SEUIL)} : "
                  f"{pourcent(c['part_reference'])} des tirages de référence l'atteignent. Cela ne prouve pas que le "
                  "modèle est bien calibré.")
    bas, haut = c["ic_difference"]
    if bas <= 0 <= haut:
        area = ("- **Retrait d'`Area` :** l'intervalle de la différence contient 0. Ce test **ne permet pas de dire** "
                "que le retrait dégrade (ou améliore) la calibration.")
    else:
        sens = "dégrade" if bas > 0 else "améliore"
        area = f"- **Retrait d'`Area` :** l'intervalle de la différence exclut 0 : le retrait {sens} la calibration."
    return hasard + "\n" + area


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ref = ajuster(GRAINE)
    reference = mesurer(ref)
    calibration = tester_calibration(ref)
    controles = recouper(reference, calibration["avec"])
    bas, haut = calibration["ic_difference"]
    if not bas <= 0 <= haut:
        raise AssertionError("L'IC de la différence ne contient plus 0 : la phrase de freq_glm.md serait fausse.")
    print("Recoupement avec reports/ : réussi", flush=True)
    niveaux = tester_niveau(ref, reference)
    print("Tests 1 et 3 : faits", flush=True)
    repetitions = []
    for i, graine in enumerate(GRAINES_DECOUPAGE, 1):
        repetitions.append(mesurer(ajuster(graine)))
        print(f"Découpage {i}/{len(GRAINES_DECOUPAGE)} (graine {graine}) : fait", flush=True)

    lignes_niveau = [[r["nom"], fr(r["observe"], 2), f"{fr(r['bas'], 2)} à {fr(r['haut'], 2)}", fr(r["predit"], 2),
                      "oui" if r["dedans"] else "non", pourcent(r["part_au_dessus"])] for r in niveaux]
    colonnes = [("ratio_hasard", "Prédit / observé, au hasard"), ("ratio_zero", "Prédit / observé, à 0"),
                ("gini", "Gini, montants observés"), ("ecart", "Écart de calibration par décile")]
    resume = []
    for cle, nom in colonnes:
        v = [r[cle] for r in repetitions]
        resume.append([nom, fr(reference[cle], 3), fr(np.median(v), 3), fr(min(v), 3), fr(max(v), 3)])
    detail = [[graine, fr(r["observe_hasard"], 2), fr(r["predit_hasard"], 2)] + [fr(r[c], 3) for c, _ in colonnes]
              for graine, r in zip(GRAINES_DECOUPAGE, repetitions)]
    c = calibration

    rapport = f"""# Évaluation : les écarts dépassent-ils le hasard ?

Fichier produit par `modeling/evaluate.py`. Découpage par profil tarifaire, comme `modeling/data.py`.
Découpage de référence : graine {GRAINE}. Bootstraps : {fr(TIRAGES)} tirages avec remise des profils, graine {GRAINE}.
Fréquence sans `Area`, coût Gamma et mutualisation au p99 du train. Primes par année d'exposition.

## Recoupement avec les autres rapports

{tableau(["Mesure (découpage de référence)", "Ce script", "Rapport", "Source"], controles)}

## 1. L'écart de niveau vient-il de l'échantillon de test ?

Intervalle à 95 % de la prime pure **observée** sur le test. La prime prédite est tenue fixe.

{tableau(["Hypothèse", "Observée", "IC 95 %", "Prédite", "Prédite dans l'IC ?", "Tirages au moins égaux à la prédite"], lignes_niveau)}

{conclure_niveau(niveaux)}

## 2. Stabilité sur {len(repetitions)} découpages

Graines {GRAINES_DECOUPAGE[0]} à {GRAINES_DECOUPAGE[-1]}. À chaque fois : nouveau découpage, regroupements, références et seuil appris
sur le train, fréquence et coût réajustés. La médiane, le minimum et le maximum excluent la référence.

{tableau(["Mesure", "Référence", "Médiane", "Min", "Max"], resume)}

{conclure_stabilite(reference, repetitions)}

Les découpages se recouvrent et utilisent le même portefeuille : ils ne sont pas indépendants, et l'étendue
n'est pas un intervalle de confiance.

### Détail

{tableau(["Graine", "Observée, au hasard", "Prédite, au hasard"] + [nom for _, nom in colonnes], detail)}

## 3. La calibration de la fréquence par décile

Écart moyen, sur les dix déciles du test, entre le rapport observé / prédit et 1. Déciles fixés sur le test
d'origine, modèles non réajustés, mêmes tirages pour les trois calculs.

### 3.1 Variabilité de l'écart

{tableau(["Mesure", "Valeur"], [["Écart observé, sans `Area`", fr(c["sans"], 3)],
    ["IC 95 % bootstrap", f"{fr(c['ic_sans'][0], 3)} à {fr(c['ic_sans'][1], 3)}"],
    ["Médiane des tirages", fr(c["mediane_sans"], 3)]])}

Cet intervalle mesure la variabilité de l'écart. L'écart étant une moyenne de valeurs absolues, il n'est pas
nul même pour un modèle bien calibré : l'intervalle seul ne se compare pas à zéro.

### 3.2 Référence « modèle bien calibré »

Dans chaque tirage, chaque décile est recentré pour que son rapport observé / prédit vaille 1 en moyenne.

{tableau(["Mesure", "Valeur"], [["Écart médian de référence", fr(c["mediane_reference"], 3)],
    ["Quantile 95 % de référence", fr(c["q95_reference"], 3)],
    ["Écart observé", fr(c["sans"], 3)],
    ["Tirages de référence au moins égaux à l'écart observé", pourcent(c["part_reference"])]])}

### 3.3 Avec ou sans `Area`

{tableau(["Mesure", "Valeur"], [["Écart avec `Area`", fr(c["avec"], 3)], ["Écart sans `Area`", fr(c["sans"], 3)],
    ["Différence (sans moins avec)", fr(c["difference"], 3)],
    ["IC 95 % de la différence", f"{fr(c['ic_difference'][0], 3)} à {fr(c['ic_difference'][1], 3)}"],
    ["Tirages où la différence est nulle ou négative", pourcent(c["part_difference_negative"])]])}

### Lecture

{conclure_calibration(c)}

## Ce que ces tests ne couvrent pas

- Les bootstraps (tests 1 et 3) tiennent les modèles fixes : l'incertitude d'ajustement sur le train n'y est pas.
- Le rééchantillonnage suppose les profils indépendants et décrit mal les très grands sinistres, rares.
- Un test qui ne rejette pas ne démontre pas l'absence d'écart.
- Le seuil de {pourcent(SEUIL)} est une convention, et plusieurs comparaisons sont faites sans correction.
"""
    RAPPORT.write_text(rapport, encoding="utf-8", newline="\n")
    print(f"Écrit : {RAPPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
