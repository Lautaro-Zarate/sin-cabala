"""Tests del lector de football-data.co.uk con CSV sintéticos (sin red ni base)."""

from datetime import UTC, datetime

import pytest

from sincabala.ingest.footballdata_uk import (
    UnknownTeamError,
    read_season,
    season_label_from_code,
)

# Encabezados mínimos con las mismas columnas que los CSV reales.
OLD_HEADER = "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,B365H,B365D,B365A,PSH,PSD,PSA,PSCH,PSCD,PSCA"
NEW_HEADER = (
    "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,"
    "B365H,B365D,B365A,PSH,PSD,PSA,AvgH,AvgD,AvgA,"
    "B365>2.5,B365<2.5,P>2.5,P<2.5,Avg>2.5,Avg<2.5,"
    "B365CH,B365CD,B365CA,PSCH,PSCD,PSCA,AvgCH,AvgCD,AvgCA,"
    "B365C>2.5,B365C<2.5,PC>2.5,PC<2.5,AvgC>2.5,AvgC<2.5"
)


def _write(tmp_path, name, text, encoding="utf-8"):
    p = tmp_path / name
    p.write_bytes(text.encode(encoding))
    return p


def test_season_label():
    assert season_label_from_code("1617") == "2016/17"
    assert season_label_from_code("2627") == "2026/27"
    with pytest.raises(ValueError):
        season_label_from_code("26/27")


def test_old_format_no_time_two_digit_year(tmp_path):
    csv = (
        f"{OLD_HEADER}\n"
        "E0,13/08/16,Burnley,Swansea,0,1,2.4,3.3,3.25,2.5,3.3,3.1,2.4,3.4,3.2\n"
        "E0,13/08/16,Crystal Palace,West Brom,0,1,2,3.3,4.5,2.1,3.3,4.2,,,\n"
    )
    r = read_season(_write(tmp_path, "E0_1617.csv", csv))
    assert r.label == "2016/17"
    assert len(r.matches) == 2
    assert r.report["partidos_sin_hora"] == 2
    # Sin hora: 00:00 UTC del día.
    assert r.matches["kickoff_utc"].iloc[0] == datetime(2016, 8, 13, 0, 0, tzinfo=UTC)
    # Pinnacle cierre: la 2da fila no tiene cuotas -> se omite y se cuenta, no se inventa.
    rep = r.report["cuotas"]["pinnacle/closing"]
    assert (rep["ok"], rep["omitidas"]) == (1, 1)
    # No existen columnas de cierre de Bet365 ni de market_avg en esta temporada.
    assert r.report["cuotas"]["bet365/closing"]["columnas"] is False
    assert r.report["cuotas"]["market_avg/closing"]["columnas"] is False


def test_bom_and_uk_time_to_utc(tmp_path):
    # Verano (BST, UTC+1): 20:00 locales = 19:00 UTC. Invierno (GMT): igual.
    row = "E0,{d},{t},{h},{a},3,0," + ",".join(["2"] * 30)
    csv = (
        f"\ufeff{NEW_HEADER}\n"
        + row.format(d="21/08/2026", t="20:00", h="Arsenal", a="Coventry")
        + "\n"
        + row.format(d="05/12/2026", t="15:00", h="Man City", a="Wolves")
        + "\n"
    )
    r = read_season(_write(tmp_path, "E0_2627.csv", csv))
    ko = list(r.matches["kickoff_utc"])
    assert ko[0] == datetime(2026, 8, 21, 19, 0, tzinfo=UTC)
    assert ko[1] == datetime(2026, 12, 5, 15, 0, tzinfo=UTC)
    assert r.report["partidos_sin_hora"] == 0


def test_unknown_team_fails_loudly(tmp_path):
    csv = f"{OLD_HEADER}\nE0,13/08/16,Burnleyy,Swansea,0,1,2.4,3.3,3.25,2.5,3.3,3.1,2.4,3.4,3.2\n"
    with pytest.raises(UnknownTeamError, match="Burnleyy"):
        read_season(_write(tmp_path, "E0_1617.csv", csv))


def test_duplicate_fixture_rejected(tmp_path):
    line = "E0,13/08/16,Burnley,Swansea,0,1,2.4,3.3,3.25,2.5,3.3,3.1,2.4,3.4,3.2\n"
    with pytest.raises(ValueError, match="D-019"):
        read_season(_write(tmp_path, "E0_1617.csv", f"{OLD_HEADER}\n{line}{line}"))


def test_invalid_odds_and_blank_rows(tmp_path):
    # Cuota 0 (inválida) en Pinnacle cierre -> se trata como faltante. Fila vacía al final.
    csv = (
        f"{OLD_HEADER}\n"
        "E0,13/08/16,Burnley,Swansea,0,1,2.4,3.3,3.25,2.5,3.3,3.1,0,3.4,3.2\n"
        ",,,,,,,,,,,,,,\n"
    )
    r = read_season(_write(tmp_path, "E0_1617.csv", csv))
    assert r.report["filas_vacias_descartadas"] == 1
    assert r.report["cuotas"]["pinnacle/closing"]["omitidas"] == 1
    assert len(r.odds[r.odds["bookmaker"] == "pinnacle"]) == 1  # solo la apertura


def test_over_under_all_or_nothing(tmp_path):
    base = ["2"] * 3  # B365 H/D/A
    # over presente pero under vacío -> ambas quedan nulas.
    cols = NEW_HEADER.split(",")
    vals = {c: "2" for c in cols}
    vals.update(
        Div="E0", Date="21/08/2026", Time="20:00", HomeTeam="Arsenal", AwayTeam="Coventry",
        FTHG="3", FTAG="0",
    )  # fmt: skip
    vals["B365<2.5"] = ""
    csv = NEW_HEADER + "\n" + ",".join(vals[c] for c in cols) + "\n"
    r = read_season(_write(tmp_path, "E0_2627.csv", csv))
    row = r.odds[(r.odds["bookmaker"] == "bet365") & (r.odds["snapshot"] == "opening")].iloc[0]
    assert row["odds_over25"] != row["odds_over25"]  # NaN
    assert row["odds_under25"] != row["odds_under25"]
    assert base  # silencia linter
