"""Export des données du site : une grille âge du conducteur x BonusMalus, écrite dans site/data/surface.json.

Pourquoi la base et pas seulement le parquet : le parquet de l'export en étoile (powerbi/data/faits_contrats.parquet)
ne garde que des tranches (5 âges x 4 BonusMalus), trop grossières pour une surface. La grille fine se lit dans
mart_policy_claims, la table dont ce parquet est tiré ; les totaux du portefeuille sont ensuite recalculés sur le
parquet et doivent coïncider, sinon le script s'arrête sans rien écrire.

Montants : écrêtés au p99 par sinistre (total_amount_capped du mart, p99 de tous les montants, et non celui du seul jeu
d'entraînement que le tarif utilise : la charge de mutualisation diffère donc de celle de sev_glm), l'excédent étant
réparti à parts égales sur chaque sinistre chiffré. Un seul gros sinistre ne fait donc pas une aiguille, et les primes
pures du portefeuille restent celles des montants bruts (contrôlé : mêmes valeurs que prime A et prime B du parquet).

A : sinistres sans montant à 0 (plancher). B : ils coûtent comme les sinistres chiffrés (non démontrée).
Lecture seule de la base. Lancer depuis la racine : .venv\\Scripts\\python.exe site\\export.py
"""
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "fremtpl2.duckdb"
PARQUET = ROOT / "powerbi" / "data" / "faits_contrats.parquet"
SORTIE = ROOT / "site" / "data" / "surface.json"

# Une case n'est tracée que si elle a assez d'exposition et de sinistres chiffrés pour que sa valeur ait un sens.
EXPOSITION_MIN = 300.0   # années
SINISTRES_CHIFFRES_MIN = 15

# Tranches d'âge de 4 ans, la dernière ouverte.
AGES = [(a, a + 3) for a in range(18, 86, 4)] + [(86, None)]
# BonusMalus : 50 seul (le tiers de l'exposition), pas de 5 jusqu'à 100, puis deux tranches larges, peu exposées.
BONUSMALUS = [(50, 50)] + [(b, b + 4) for b in range(51, 100, 5)] + [(101, 125), (126, None)]


def ouvrir(*args, **kwargs):
    """Connexion DuckDB à un seul thread : la somme de flottants en parallèle dépend de l'ordre des threads et peut
    changer le dernier chiffre d'une exécution à l'autre. Avec un thread, l'export est identique à chaque lancement."""
    con = duckdb.connect(*args, **kwargs)
    con.execute("SET threads TO 1")
    return con


def libelle(bas, haut):
    if haut is None:
        return f"{bas}+"
    return str(bas) if bas == haut else f"{bas}-{haut}"


def case_sql(colonne, tranches):
    """Expression SQL qui renvoie l'indice de la tranche (0, 1, ...)."""
    morceaux = [f"WHEN {colonne} >= {bas}" + (f" AND {colonne} <= {haut}" if haut is not None else "") + f" THEN {i}"
                for i, (bas, haut) in enumerate(tranches)]
    return "CASE " + " ".join(morceaux) + " END"


def groupe(con, expression_groupe, charge):
    """Fréquence et primes A / B par groupe, avec la même définition que les cases de la surface
    (montants écrêtés + part de l'excédent). Renvoie une liste de dicts, dans l'ordre du groupe."""
    lignes = con.execute(f"""
        SELECT {expression_groupe} AS g, SUM(exposure_capped), SUM(ClaimNb), SUM(n_amount_lines),
               COALESCE(SUM(total_amount_capped), 0)
        FROM mart_policy_claims GROUP BY 1 ORDER BY 1
    """).fetchall()
    sortie = []
    for g, expo, sin, chif, ecr in lignes:
        cout = ecr + charge * chif
        sortie.append({
            "groupe": g, "exposition": round(expo, 1), "frequence": round(sin / expo, 5),
            "prime_a": round(cout / expo, 2), "prime_b": round(sin / expo * cout / chif, 2),
            "part_sans_montant": round(1 - chif / sin, 4),
        })
    return sortie


def calculer_constats(charge, frequence, portefeuille):
    """Les chiffres cités dans le texte du site, recalculés ici plutôt que saisis."""
    with ouvrir(str(DB_PATH), read_only=True) as con:
        ages = groupe(con, """CASE WHEN DrivAge <= 25 THEN '18-25' WHEN DrivAge <= 35 THEN '26-35'
                              WHEN DrivAge <= 50 THEN '36-50' WHEN DrivAge <= 65 THEN '51-65' ELSE '66+' END""", charge)
        vehicules = groupe(con, """CASE WHEN VehAge = 0 THEN '0' WHEN VehAge <= 4 THEN '1-4'
                                   WHEN VehAge <= 9 THEN '5-9' ELSE '10+' END""", charge)
        bonusmalus = groupe(con, "CASE WHEN BonusMalus = 50 THEN '50' WHEN BonusMalus > 100 THEN '>100' ELSE 'autre' END", charge)
    ordre_age = ["18-25", "26-35", "36-50", "51-65", "66+"]
    ordre_veh = ["0", "1-4", "5-9", "10+"]
    ages = sorted(ages, key=lambda r: ordre_age.index(r["groupe"]))
    vehicules = sorted(vehicules, key=lambda r: ordre_veh.index(r["groupe"]))
    jeunes, neufs = ages[0], vehicules[0]
    bm = {r["groupe"]: r for r in bonusmalus}
    return {
        "ages": ages,
        "vehicules": vehicules,
        "jeunes": {"frequence": jeunes["frequence"], "ratio": round(jeunes["frequence"] / frequence, 3)},
        "neufs": {"prime_a": neufs["prime_a"], "prime_b": neufs["prime_b"],
                  "ratio": round(neufs["prime_b"] / neufs["prime_a"], 3),
                  "part_sans_montant": neufs["part_sans_montant"]},
        "bonusmalus": {"frequence_50": bm["50"]["frequence"], "frequence_plus_100": bm[">100"]["frequence"],
                       "ratio": round(bm[">100"]["frequence"] / bm["50"]["frequence"], 2)},
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    with ouvrir(str(DB_PATH), read_only=True) as con:
        # charge de mutualisation : excédent au-delà du p99, par sinistre chiffré, sur tout le portefeuille
        montant, ecrete, chiffres = con.execute("""
            SELECT SUM(total_amount), SUM(total_amount_capped), SUM(n_amount_lines) FROM mart_policy_claims
        """).fetchone()
        charge = (montant - ecrete) / chiffres

        lignes = con.execute(f"""
            SELECT {case_sql('DrivAge', AGES)} AS i, {case_sql('BonusMalus', BONUSMALUS)} AS j,
                   SUM(exposure_capped) AS exposition, SUM(ClaimNb) AS sinistres,
                   SUM(n_amount_lines) AS chiffres, COALESCE(SUM(total_amount_capped), 0) AS ecrete
            FROM mart_policy_claims GROUP BY 1, 2
        """).fetchall()

        tot = con.execute("""
            SELECT COUNT(*), SUM(exposure_capped), SUM(ClaimNb), SUM(n_amount_lines), SUM(total_amount)
            FROM mart_policy_claims
        """).fetchone()

    # contrôle contre le parquet de l'export en étoile : mêmes contrats, mêmes totaux
    with ouvrir() as con:
        ref = con.execute(f"""
            SELECT COUNT(*), SUM(exposition_plafonnee), SUM(sinistres), SUM(sinistres_chiffres), SUM(montant)
            FROM read_parquet('{PARQUET.as_posix()}')
        """).fetchone()
    for nom, a, b in zip(["contrats", "exposition", "sinistres", "sinistres chiffrés", "montant"], tot, ref):
        if abs(a - b) > 1e-6 * max(1.0, abs(b)):
            raise SystemExit(f"Écart avec le parquet sur {nom} : base {a}, parquet {b}. Rien n'est écrit.")

    contrats, exposition, sinistres, chiffres_tot, montant_tot = tot
    frequence = sinistres / exposition
    portefeuille = {
        "contrats": contrats,
        "exposition": exposition,
        "sinistres": sinistres,
        "frequence": frequence,
        "part_sans_montant": 1 - chiffres_tot / sinistres,
        "prime_a": montant_tot / exposition,
        "prime_b": frequence * montant_tot / chiffres_tot,
    }

    grille = [[None] * len(BONUSMALUS) for _ in AGES]
    tracees = 0
    for i, j, expo, sin, chif, ecr in lignes:
        if i is None or j is None:
            raise SystemExit(f"Contrat hors des tranches (âge {i}, BonusMalus {j}).")
        cout_total = ecr + charge * chif  # montants écrêtés + leur part de l'excédent
        trace = expo >= EXPOSITION_MIN and chif >= SINISTRES_CHIFFRES_MIN
        tracees += trace
        grille[i][j] = {
            "exposition": round(expo, 1),
            "sinistres": int(sin),
            "sinistres_chiffres": int(chif),
            "frequence": round(sin / expo, 5),
            "prime_a": round(cout_total / expo, 2),
            "prime_b": round(sin / expo * cout_total / chif, 2) if chif else None,
            "tracee": bool(trace),
        }

    constats = calculer_constats(charge, frequence, portefeuille)

    donnees = {
        "constats": constats,
        "source": "freMTPL2 (OpenML), mart_policy_claims ; totaux contrôlés contre le parquet de l'export en étoile (powerbi/data/faits_contrats.parquet)",
        "ages": [libelle(*t) for t in AGES],
        "bonusmalus": [libelle(*t) for t in BONUSMALUS],
        "seuils": {"exposition_min": EXPOSITION_MIN, "sinistres_chiffres_min": SINISTRES_CHIFFRES_MIN},
        "charge_mutualisation": round(charge, 2),
        "portefeuille": {k: round(v, 5) if isinstance(v, float) else v for k, v in portefeuille.items()},
        "cases": grille,
    }
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Portefeuille : fréquence {frequence:.4f}, A {portefeuille['prime_a']:.2f}, B {portefeuille['prime_b']:.2f}")
    print(f"Charge de mutualisation par sinistre chiffré : {charge:.2f}")
    print(f"{tracees} cases tracées sur {len(AGES) * len(BONUSMALUS)} ; {SORTIE.relative_to(ROOT)} "
          f"({SORTIE.stat().st_size / 1e3:.1f} ko)")


if __name__ == "__main__":
    main()
