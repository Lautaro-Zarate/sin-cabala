"""Chequeos de calidad y exploración básica sobre la base (semana 1).

Uso (desde la raíz, con Postgres corriendo y datos ingestados):
    uv run python scripts/explore_quality.py

Las funciones reciben un DataFrame, así se pueden probar sin base de datos.
Columnas esperadas: season, home, away, home_goals, away_goals.
"""

import os

import pandas as pd

QUERY = """
SELECT s.label AS season, m.kickoff_utc, ht.name AS home, at.name AS away,
       m.home_goals, m.away_goals
FROM matches m
JOIN seasons s ON s.id = m.season_id
JOIN teams ht ON ht.id = m.home_team_id
JOIN teams at ON at.id = m.away_team_id
WHERE m.status = 'finished'
ORDER BY m.kickoff_utc
"""


def integrity(df: pd.DataFrame) -> pd.DataFrame:
    """Por temporada: partidos, equipos y si cada equipo jugó igual de local que de visitante."""
    rows = []
    for season, g in df.groupby("season"):
        teams = set(g["home"]) | set(g["away"])
        home_n = g["home"].value_counts().reindex(sorted(teams), fill_value=0)
        away_n = g["away"].value_counts().reindex(sorted(teams), fill_value=0)
        full = len(g) == len(teams) * (len(teams) - 1)
        rows.append(
            {
                "temporada": season,
                "partidos": len(g),
                "equipos": len(teams),
                "completa": full,
                "local_min": int(home_n.min()),
                "local_max": int(home_n.max()),
                "visit_min": int(away_n.min()),
                "visit_max": int(away_n.max()),
            }
        )
    return pd.DataFrame(rows)


def standings(g: pd.DataFrame) -> pd.DataFrame:
    """Tabla de una temporada (3-1-0, desempate por diferencia de gol y goles a favor)."""
    home = pd.DataFrame({"team": g["home"], "gf": g["home_goals"], "ga": g["away_goals"]})
    away = pd.DataFrame({"team": g["away"], "gf": g["away_goals"], "ga": g["home_goals"]})
    long = pd.concat([home, away], ignore_index=True)
    long["pts"] = (long["gf"] > long["ga"]) * 3 + (long["gf"] == long["ga"]) * 1
    t = long.groupby("team").agg(
        pj=("pts", "size"), pts=("pts", "sum"), gf=("gf", "sum"), ga=("ga", "sum")
    )
    t["dg"] = t["gf"] - t["ga"]
    t = t.sort_values(["pts", "dg", "gf"], ascending=False).reset_index()
    t.index = t.index + 1
    return t


def season_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Ventaja de local y goles por partido, por temporada."""
    g = df.groupby("season")
    out = pd.DataFrame(
        {
            "partidos": g.size(),
            "local_%": g.apply(lambda x: (x["home_goals"] > x["away_goals"]).mean() * 100),
            "empate_%": g.apply(lambda x: (x["home_goals"] == x["away_goals"]).mean() * 100),
            "visit_%": g.apply(lambda x: (x["home_goals"] < x["away_goals"]).mean() * 100),
            "goles_local": g["home_goals"].mean(),
            "goles_visit": g["away_goals"].mean(),
        }
    )
    out["goles_total"] = out["goles_local"] + out["goles_visit"]
    return out.round(2)


def main() -> None:
    from sqlalchemy import create_engine

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    df = pd.read_sql(QUERY, create_engine(os.environ["DATABASE_URL"]))
    pd.set_option("display.width", 160)

    print(
        "== Integridad por temporada (una completa: 380 partidos, 20 equipos, 19 de local y 19 de visitante)"
    )
    print(integrity(df).to_string(index=False))

    print("\n== Ventaja de local y goles por partido")
    print(season_summary(df).to_string())

    print("\n== Tabla final: top 3 y últimos 3 por temporada (verificá contra lo que conocés)")
    for season, g in df.groupby("season"):
        t = standings(g)
        print(f"\n-- {season} (PJ por equipo: {t['pj'].min()}-{t['pj'].max()})")
        print(pd.concat([t.head(3), t.tail(3)]).to_string())


if __name__ == "__main__":
    main()
