"""Aliases de equipos de football-data.co.uk -> nombre canónico.

Cada fuente escribe distinto a los equipos ("Man United", "Nott'm Forest").
El nombre canónico vive en `teams`; lo que escribe cada fuente vive en
`team_aliases` (source, alias). Esta tabla es la semilla de ambos.

Regla: si un CSV trae un nombre que no está acá, el lector FALLA. No se crea
un equipo nuevo en silencio, porque un typo contaminaría `teams`.

Los nombres canónicos y las abreviaturas (short_name) son decisión nuestra y
se pueden cambiar. Los aliases de otras fuentes (football-data.org) se agregan
cuando lleguemos a esa ingesta.
"""

SOURCE_FDUK = "football-data.co.uk"

# alias en el CSV -> (nombre canónico, short_name)

TEAMS_FDUK: dict[str, tuple[str, str]] = {
    "Arsenal": ("Arsenal", "ARS"),
    "Aston Villa": ("Aston Villa", "AVL"),
    "Bournemouth": ("AFC Bournemouth", "BOU"),
    "Brentford": ("Brentford", "BRE"),
    "Brighton": ("Brighton & Hove Albion", "BHA"),
    "Burnley": ("Burnley", "BUR"),
    "Cardiff": ("Cardiff City", "CAR"),
    "Chelsea": ("Chelsea", "CHE"),
    "Coventry": ("Coventry City", "COV"),
    "Crystal Palace": ("Crystal Palace", "CRY"),
    "Everton": ("Everton", "EVE"),
    "Fulham": ("Fulham", "FUL"),
    "Huddersfield": ("Huddersfield Town", "HUD"),
    "Hull": ("Hull City", "HUL"),
    "Ipswich": ("Ipswich Town", "IPS"),
    "Leeds": ("Leeds United", "LEE"),
    "Leicester": ("Leicester City", "LEI"),
    "Liverpool": ("Liverpool", "LIV"),
    "Luton": ("Luton Town", "LUT"),
    "Man City": ("Manchester City", "MCI"),
    "Man United": ("Manchester United", "MUN"),
    "Middlesbrough": ("Middlesbrough", "MID"),
    "Newcastle": ("Newcastle United", "NEW"),
    "Norwich": ("Norwich City", "NOR"),
    "Nott'm Forest": ("Nottingham Forest", "NFO"),
    "Sheffield United": ("Sheffield United", "SHU"),
    "Southampton": ("Southampton", "SOU"),
    "Stoke": ("Stoke City", "STK"),
    "Sunderland": ("Sunderland", "SUN"),
    "Swansea": ("Swansea City", "SWA"),
    "Tottenham": ("Tottenham Hotspur", "TOT"),
    "Watford": ("Watford", "WAT"),
    "West Brom": ("West Bromwich Albion", "WBA"),
    "West Ham": ("West Ham United", "WHU"),
    "Wolves": ("Wolverhampton Wanderers", "WOL"),
}
