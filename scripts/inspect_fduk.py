"""Lee todos los E0_*.csv con el lector y muestra el reporte. No escribe nada en la base.

Uso (desde la raíz del repo):  uv run python scripts/inspect_fduk.py
"""

from pathlib import Path

from sincabala.ingest.footballdata_uk import read_season

total_matches = 0
for f in sorted(Path("data/raw/football-data-uk").glob("E0_*.csv")):
    s = read_season(f)
    total_matches += len(s.matches)
    r = s.report
    print(
        f"\n== {s.label}  {s.start_date} -> {s.end_date}  partidos={r['partidos']}"
        f"  sin_hora={r['partidos_sin_hora']}"
        f"  omitidos_sin_resultado={r['partidos_sin_resultado_omitidos']}"
    )
    for key, v in r["cuotas"].items():
        if not v["columnas"]:
            print(f"   {key:<22} (sin columnas en este CSV)")
        else:
            print(
                f"   {key:<22} ok={v['ok']:<4} omitidas={v['omitidas']:<4}"
                f" con_over_under={v['con_over_under']}"
            )
print(f"\nTotal partidos: {total_matches}")
