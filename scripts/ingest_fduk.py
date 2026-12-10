"""Ingesta los CSV históricos de football-data.co.uk a la base de DATABASE_URL.

Uso (desde la raíz del repo, con Postgres corriendo y migraciones aplicadas):
    uv run python scripts/ingest_fduk.py
Se puede correr las veces que quieras: es idempotente.
"""

import os
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from sincabala.ingest.load import run_ingest

try:  # opcional: si tenés python-dotenv, lee el .env
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

url = os.environ.get("DATABASE_URL")
if not url:
    sys.exit("Falta DATABASE_URL (ver .env.example).")

engine = create_engine(url)
with Session(engine) as session:
    summary = run_ingest(session, "data/raw/football-data-uk")

print(f"{'temporada':<10} {'matches +':>10} {'matches ~':>10} {'odds +':>8} {'odds ~':>8}")
for s in summary.seasons:
    print(
        f"{s.label:<10} {s.matches_inserted:>10} {s.matches_updated:>10} "
        f"{s.odds_inserted:>8} {s.odds_updated:>8}"
    )
print(f"\nTotal: {summary.rows_inserted} insertadas, {summary.rows_updated} actualizadas")
