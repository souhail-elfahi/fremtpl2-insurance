"""Gini de chaque modèle sur le jeu de test, écrit dans powerbi/data/scores_modeles.parquet (table scores_modeles du rapport).

Même définition que les rapports Python : contrats du test rangés par prime prédite, courbe de Lorenz sur les montants
observés (manquants à 0), pondérée par l'exposition plafonnée, via modeling/pure_premium.gini (aucune formule recopiée).
Lit faits_contrats.parquet : il faut avoir lancé powerbi/export.py avant. Lancer depuis la racine :
    .venv\\Scripts\\python.exe powerbi\\export_scores.py
Contrôle : les trois valeurs doivent coïncider avec reports/lgbm.md (0,260 ; 0,309 ; 0,323), sinon le script s'arrête.
"""
import sys
from pathlib import Path

import duckdb
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "modeling"))
from pure_premium import gini  # noqa: E402

DATA = RACINE / "powerbi" / "data"
MODELES = [("GLM", "prime_glm", 0.260), ("LightGBM Tweedie", "prime_lgbm_tweedie", 0.309),
           ("LightGBM Poisson x Gamma", "prime_lgbm_poisson", 0.323)]   # valeurs de reports/lgbm.md


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    test = duckdb.connect().execute(
        f"SELECT * FROM read_parquet('{(DATA / 'faits_contrats.parquet').as_posix()}') WHERE jeu = 'test' ORDER BY IDpol").df()
    e = test["exposition_plafonnee"].to_numpy()
    montant = test["montant"].fillna(0).to_numpy()
    lignes = []
    for ordre, (nom, colonne, attendu) in enumerate(MODELES, start=1):
        g = float(gini(np.argsort(test[colonne].to_numpy(), kind="stable"), e, montant, np.ones(len(e))))
        print(f"{nom} : Gini {g:.4f} (rapport : {attendu:.3f})")
        if abs(round(g, 3) - attendu) > 0.0015:
            raise SystemExit(f"Écart avec reports/lgbm.md pour {nom} : {g:.4f} contre {attendu}. Rien n'est écrit.")
        lignes.append((nom, ordre, g))
    con = duckdb.connect()
    con.execute("CREATE TABLE s(modele VARCHAR, ordre INTEGER, gini DOUBLE)")
    con.executemany("INSERT INTO s VALUES (?, ?, ?)", lignes)
    sortie = DATA / "scores_modeles.parquet"
    con.execute(f"COPY s TO '{sortie.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    print(f"{sortie.relative_to(RACINE)} : {len(lignes)} lignes")


if __name__ == "__main__":
    main()
