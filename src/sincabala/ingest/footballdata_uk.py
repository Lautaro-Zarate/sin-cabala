"""Lector de los CSV de football-data.co.uk (E0 = Premier League).

Es una función pura: lee un archivo y devuelve DataFrames limpios. No toca la
base de datos, así se puede probar solo y mirar lo que sale antes de cargarlo.

Decisiones (ver D-016, D-019 y D-021):
- Encoding utf-8-sig: el CSV de 2026/27 trae BOM y sin esto la primera columna
  se llamaría "\\ufeffDiv".
- Fecha: dd/mm/yy (2016/17 a 2018/19) o dd/mm/yyyy (desde 2019/20). Se prueban
  los dos formatos de forma estricta, fila por fila.
- Hora: el CSV la trae en hora local del Reino Unido; se convierte a UTC con la
  zona Europe/London (maneja el horario de verano). Sin hora: 00:00 UTC del día.
- Nombres de equipos: solo se aceptan los que están en TEAMS_FDUK.
- Cuotas: se guardan tres series (pinnacle, bet365, market_avg), cada una en
  opening (cuotas "pre-closing" del sitio) y closing. Una fila sin las tres
  cuotas 1X2 válidas se omite y se cuenta en el reporte. Nunca se inventa un dato.
- Cuota decimal válida: > 1.0. Cualquier otra cosa se trata como dato faltante.
- xG (HxG/AxG) y el resto de columnas se ignoran; los CSV crudos las conservan.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from sincabala.ingest.aliases import TEAMS_FDUK

UK = ZoneInfo("Europe/London")
UTC = ZoneInfo("UTC")

# bookmaker -> snapshot -> (home, draw, away, over 2.5, under 2.5)
ODDS_COLUMNS: dict[str, dict[str, tuple[str, str, str, str, str]]] = {
    "pinnacle": {
        "opening": ("PSH", "PSD", "PSA", "P>2.5", "P<2.5"),
        "closing": ("PSCH", "PSCD", "PSCA", "PC>2.5", "PC<2.5"),
    },
    "bet365": {
        "opening": ("B365H", "B365D", "B365A", "B365>2.5", "B365<2.5"),
        "closing": ("B365CH", "B365CD", "B365CA", "B365C>2.5", "B365C<2.5"),
    },
    "market_avg": {
        "opening": ("AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"),
        "closing": ("AvgCH", "AvgCD", "AvgCA", "AvgC>2.5", "AvgC<2.5"),
    },
}

MATCH_COLUMNS = ["home_alias", "away_alias", "kickoff_utc", "home_goals", "away_goals", "status"]
ODDS_OUT_COLUMNS = [
    "home_alias", "away_alias", "bookmaker", "snapshot",
    "odds_home", "odds_draw", "odds_away", "odds_over25", "odds_under25",
]  # fmt: skip


class UnknownTeamError(ValueError):
    """El CSV trae un nombre de equipo sin alias registrado."""


@dataclass
class ParsedSeason:
    label: str  # "2024/25"
    start_date: date
    end_date: date  # fecha del último partido JUGADO en el CSV
    matches: pd.DataFrame
    odds: pd.DataFrame
    report: dict = field(default_factory=dict)


def season_label_from_code(code: str) -> str:
    """'2425' -> '2024/25'. Las temporadas de interés son del año 2000 en adelante."""
    if len(code) != 4 or not code.isdigit():
        raise ValueError(f"Código de temporada inválido: {code!r} (se espera 'AABB', ej. '2425')")
    return f"20{code[:2]}/{code[2:]}"


def _parse_date(raw: str) -> date:
    raw = str(raw).strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Fecha con formato desconocido: {raw!r}")


def _kickoff_utc(d: date, raw_time: object) -> tuple[datetime, bool]:
    """Devuelve (kickoff en UTC, si tenía hora)."""
    if raw_time is None or pd.isna(raw_time) or not str(raw_time).strip():
        return datetime.combine(d, time(0, 0), tzinfo=UTC), False
    hh, mm = (int(x) for x in str(raw_time).strip().split(":")[:2])
    local = datetime(d.year, d.month, d.day, hh, mm, tzinfo=UK)
    return local.astimezone(UTC), True


def _to_odds(series: pd.Series) -> pd.Series:
    """Cuota decimal válida (> 1.0) o NaN."""
    s = pd.to_numeric(series, errors="coerce")
    return s.where(s > 1.0)


def read_season(path: str | Path, season_code: str | None = None) -> ParsedSeason:
    """Lee un E0_AABB.csv. El código de temporada sale del nombre si no se pasa."""
    path = Path(path)
    code = season_code or path.stem.split("_")[-1]
    label = season_label_from_code(code)

    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    df.columns = df.columns.str.strip()
    n_raw = len(df)
    df = df.dropna(subset=["HomeTeam", "AwayTeam"]).copy()
    for col in ("HomeTeam", "AwayTeam"):
        df[col] = df[col].str.strip()
    n_blank = n_raw - len(df)

    # 1) Equipos: falla fuerte si hay un nombre sin alias.
    names = set(df["HomeTeam"]) | set(df["AwayTeam"])
    unknown = sorted(names - TEAMS_FDUK.keys())
    if unknown:
        raise UnknownTeamError(
            f"{path.name}: equipos sin alias en aliases.py: {unknown}. "
            "Agregalos antes de ingestar (no se crean equipos en silencio)."
        )

    # 2) Clave natural de D-019: un cruce local/visitante una sola vez por temporada.
    dup = df.duplicated(["HomeTeam", "AwayTeam"], keep=False)
    if dup.any():
        raise ValueError(
            f"{path.name}: cruces local-visitante repetidos (rompe D-019): "
            f"{df.loc[dup, ['Date', 'HomeTeam', 'AwayTeam']].values.tolist()}"
        )

    # 3) Fecha y hora -> kickoff en UTC.
    has_time_col = "Time" in df.columns
    dates = df["Date"].map(_parse_date)
    times = df["Time"] if has_time_col else pd.Series([None] * len(df), index=df.index)
    kickoffs = [_kickoff_utc(d, t) for d, t in zip(dates, times, strict=True)]
    n_no_time = sum(1 for _, had in kickoffs if not had)

    # 4) Resultado. Una fila sin goles no es un partido jugado: se omite y se cuenta.
    home_goals = pd.to_numeric(df["FTHG"], errors="coerce")
    away_goals = pd.to_numeric(df["FTAG"], errors="coerce")
    played = home_goals.notna() & away_goals.notna()
    if (home_goals[played] < 0).any() or (away_goals[played] < 0).any():
        raise ValueError(f"{path.name}: goles negativos")

    out = pd.DataFrame(
        {
            "home_alias": df["HomeTeam"],
            "away_alias": df["AwayTeam"],
            "kickoff_utc": pd.Series([k for k, _ in kickoffs], index=df.index),
            "home_goals": home_goals,
            "away_goals": away_goals,
            "status": "finished",
        }
    )
    out = out[played].copy()
    out["home_goals"] = out["home_goals"].astype(int)
    out["away_goals"] = out["away_goals"].astype(int)
    out = out.sort_values("kickoff_utc").reset_index(drop=True)[MATCH_COLUMNS]

    # 5) Cuotas, en formato largo: una fila por (partido, casa, momento).
    odds_frames = []
    odds_report: dict[str, dict] = {}
    for bookmaker, snaps in ODDS_COLUMNS.items():
        for snapshot, (c_h, c_d, c_a, c_o, c_u) in snaps.items():
            key = f"{bookmaker}/{snapshot}"
            if not {c_h, c_d, c_a}.issubset(df.columns):
                odds_report[key] = {"columnas": False, "ok": 0, "omitidas": 0, "con_over_under": 0}
                continue
            sub = pd.DataFrame(
                {
                    "home_alias": df["HomeTeam"],
                    "away_alias": df["AwayTeam"],
                    "odds_home": _to_odds(df[c_h]),
                    "odds_draw": _to_odds(df[c_d]),
                    "odds_away": _to_odds(df[c_a]),
                    "odds_over25": _to_odds(df[c_o]) if c_o in df.columns else float("nan"),
                    "odds_under25": _to_odds(df[c_u]) if c_u in df.columns else float("nan"),
                }
            )[played]
            ok = sub[["odds_home", "odds_draw", "odds_away"]].notna().all(axis=1)
            sub = sub[ok].copy()
            # Over/under va completo o no va: nunca una sola de las dos patas.
            incomplete_ou = sub["odds_over25"].isna() | sub["odds_under25"].isna()
            sub.loc[incomplete_ou, ["odds_over25", "odds_under25"]] = float("nan")
            sub["bookmaker"] = bookmaker
            sub["snapshot"] = snapshot
            odds_frames.append(sub[ODDS_OUT_COLUMNS])
            odds_report[key] = {
                "columnas": True,
                "ok": int(ok.sum()),
                "omitidas": int((~ok).sum()),
                "con_over_under": int((~incomplete_ou).sum()),
            }

    odds = (
        pd.concat(odds_frames, ignore_index=True)
        if odds_frames
        else pd.DataFrame(columns=ODDS_OUT_COLUMNS)
    )

    played_dates = out["kickoff_utc"].dt.date
    report = {
        "archivo": path.name,
        "filas_en_csv": n_raw,
        "filas_vacias_descartadas": n_blank,
        "partidos_sin_resultado_omitidos": int((~played).sum()),
        "partidos": len(out),
        "partidos_sin_hora": n_no_time,
        "cuotas": odds_report,
    }
    return ParsedSeason(
        label=label,
        start_date=played_dates.min(),
        end_date=played_dates.max(),
        matches=out,
        odds=odds,
        report=report,
    )
