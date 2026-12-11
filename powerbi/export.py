"""Export en étoile pour Power BI : une table de faits par contrat, six dimensions et une table de qualité.

Écrit des fichiers Parquet dans powerbi/data/ (DuckDB les écrit : pas besoin de pyarrow).
Les primes GLM et LightGBM ne sont remplies que pour les contrats du test : sur le train, elles seraient
évaluées sur les données qui ont servi à les ajuster. Lecture seule de la base.
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "modeling"))

from data import DB_PATH, ROOT, TRANCHES  # noqa: E402
from lgbm import MODELES, ajuster_tout  # noqa: E402

SORTIE = ROOT / "powerbi" / "data"
# variable du mart -> (table de dimension, colonne de clé dans les faits)
DIMENSIONS = {
    "DrivAge": ("dim_age_conducteur", "tranche_age"),
    "VehAge": ("dim_age_vehicule", "tranche_age_vehicule"),
    "BonusMalus": ("dim_bonusmalus", "tranche_bonusmalus"),
    "Region": ("dim_region", "region"),
    "VehBrand": ("dim_marque", "marque"),
    "Area": ("dim_zone", "zone"),
}


def ecrire(con, nom: str, df: pd.DataFrame):
    chemin = SORTIE / f"{nom}.parquet"
    con.register("df_tmp", df)
    con.execute(f"COPY df_tmp TO '{chemin.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    con.unregister("df_tmp")
    print(f"{nom} : {len(df)} lignes, {chemin.stat().st_size / 1e6:.1f} Mo")


def qualite(con) -> pd.DataFrame:
    """Les constats du registre de décisions, recalculés depuis la base."""
    requetes = [
        ("Sinistres orphelins", "polices sans contrat",
         "SELECT COUNT(DISTINCT IDpol) FROM raw_sev ANTI JOIN raw_freq USING (IDpol)"),
        ("Sinistres orphelins", "lignes de sinistres",
         "SELECT COUNT(*) FROM raw_sev ANTI JOIN raw_freq USING (IDpol)"),
        ("Sinistres orphelins", "part des montants (%)",
         "SELECT 100 * SUM(ClaimAmount) / (SELECT SUM(ClaimAmount) FROM raw_sev) FROM raw_sev ANTI JOIN raw_freq USING (IDpol)"),
        ("Expositions supérieures à 1", "contrats", "SELECT COUNT(*) FROM stg_policies WHERE exposure_flag"),
        ("Montants manquants", "contrats sinistrés",
         "SELECT COUNT(*) FROM mart_policy_claims WHERE ClaimNb > 0"),
        ("Montants manquants", "contrats sinistrés sans montant",
         "SELECT COUNT(*) FROM mart_policy_claims WHERE ClaimNb > 0 AND total_amount IS NULL"),
        ("Montants manquants", "sinistres déclarés", "SELECT SUM(ClaimNb) FROM mart_policy_claims"),
        ("Montants manquants", "sinistres sans montant",
         "SELECT SUM(GREATEST(ClaimNb - n_amount_lines, 0)) FROM mart_policy_claims"),
        ("ClaimNb et lignes de montants", "contrats avec montants dont ClaimNb diffère du nombre de montants",
         "SELECT COUNT(*) FROM mart_policy_claims WHERE n_amount_lines > 0 AND n_amount_lines <> ClaimNb"),
    ]
    lignes = [(sujet, mesure, float(con.execute(sql).fetchone()[0])) for sujet, mesure, sql in requetes]
    return pd.DataFrame(lignes, columns=["sujet", "mesure", "valeur"])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    SORTIE.mkdir(parents=True, exist_ok=True)
    r = ajuster_tout()
    jeu = r.jeu

    with duckdb.connect(str(DB_PATH), read_only=True) as lecture:
        contrats = lecture.execute("""
            SELECT IDpol, ClaimNb, exposure, exposure_capped, exposure_flag, n_amount_lines, total_amount, total_amount_capped,
                   DrivAge, VehAge, BonusMalus, Region::VARCHAR AS Region, VehBrand::VARCHAR AS VehBrand,
                   Area::VARCHAR AS Area
            FROM mart_policy_claims ORDER BY IDpol
        """).df()
        table_qualite = qualite(lecture)

    # mêmes tranches que data.py et mart_segments
    tranches = {nom: pd.cut(contrats[nom], bins=b, labels=l).astype(str) for nom, (b, l) in TRANCHES.items()}
    faits = pd.DataFrame({
        "IDpol": contrats["IDpol"],
        "jeu": np.where(contrats["IDpol"].isin(jeu.test["IDpol"]), "test", "train"),
        "exposition": contrats["exposure"],
        "exposition_plafonnee": contrats["exposure_capped"],
        "exposition_plafonnee_signal": contrats["exposure_flag"],
        "sinistres": contrats["ClaimNb"],
        "sinistres_chiffres": contrats["n_amount_lines"],
        "sinistres_sans_montant": (contrats["ClaimNb"] - contrats["n_amount_lines"]).clip(lower=0),
        "montant": contrats["total_amount"],  # vide = contrat sinistré sans montant (coût inconnu)
        # montants écrêtés au p99 de tous les montants (total_amount_capped du mart) : base des mesures « plafonnées »,
        # alignées sur le site (site/export.py) ; l'excédent est remis à parts égales par la mesure Charge de mutualisation
        "montant_ecrete": contrats["total_amount_capped"],
        "tranche_age": tranches["DrivAge"],
        "tranche_age_vehicule": tranches["VehAge"],
        "tranche_bonusmalus": tranches["BonusMalus"],
        "region": contrats["Region"],
        "marque": contrats["VehBrand"],
        "zone": contrats["Area"],
    })
    # primes par année d'exposition, test seulement
    noms = {MODELES[0]: "prime_glm", MODELES[1]: "prime_lgbm_tweedie", MODELES[2]: "prime_lgbm_poisson"}
    position = pd.Series(np.arange(len(faits)), index=faits["IDpol"])
    lignes_test = position[jeu.test["IDpol"]].to_numpy()
    for modele, colonne in noms.items():
        faits[colonne] = np.nan
        faits.loc[lignes_test, colonne] = r.primes[modele]

    with duckdb.connect() as con:
        ecrire(con, "faits_contrats", faits)
        for variable, (table, cle) in DIMENSIONS.items():
            if variable in TRANCHES:
                libelles = TRANCHES[variable][1]
            else:
                libelles = sorted(faits[cle].unique(), key=lambda m: (len(m), m))
            dim = pd.DataFrame({cle: libelles, "ordre": range(1, len(libelles) + 1)})
            if set(faits[cle]) - set(dim[cle]):
                raise AssertionError(f"{table} : modalités des faits absentes de la dimension.")
            ecrire(con, table, dim)
        ecrire(con, "qualite_donnees", table_qualite)

    total = sum(f.stat().st_size for f in SORTIE.glob("*.parquet"))
    print(f"Total : {total / 1e6:.1f} Mo dans {SORTIE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
