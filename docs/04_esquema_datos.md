# 04 · Esquema de datos — Sin Cábala

> **Estado: BORRADOR.** Es una propuesta inicial para validar en la semana 1, cuando veamos los datos reales. Actualizá este archivo con el esquema definitivo.

## Principios
- `league` y `season` presentes desde el día uno, para escalar a otras ligas sin reescribir.
- Nombres de equipos normalizados en una tabla propia, con aliases por fuente.
- Pipeline **idempotente**: claves únicas que permiten reejecutar sin duplicar (upserts).
- Las predicciones **no se sobrescriben**: se guardan con timestamp y versión del modelo.
- Cupos de Champions/descenso **configurables** por liga y temporada, no hardcodeados.
- Todas las fechas en UTC.

-----

## Tablas núcleo

### `leagues`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| code | text, único | ej. `EPL` |
| name | text | |
| country | text | |

### `seasons`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| league_id | FK | |
| label | text | ej. `2024/25` |
| start_date, end_date | date | |
| **único** | (league_id, label) | |

### `league_rules`
| Columna | Tipo | Notas |
|---|---|---|
| league_id, season_id | FK | |
| champions_spots | int | configurable |
| relegation_spots | int | configurable |
| tiebreak_rules | jsonb | desempates |

### `teams`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| name | text | nombre canónico |
| short_name | text | |

### `team_aliases`
| Columna | Tipo | Notas |
|---|---|---|
| team_id | FK | |
| source | text | ej. `football-data.co.uk` |
| alias | text | nombre tal como lo escribe la fuente |
| **único** | (source, alias) | |

### `matches`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| league_id, season_id | FK | |
| matchday | int | |
| kickoff_utc | timestamptz | |
| home_team_id, away_team_id | FK | |
| status | text | `scheduled`, `postponed`, `finished` |
| home_goals, away_goals | int, null | |
| source, source_match_id | text | |
| updated_at | timestamptz | |
| **único** | (source, source_match_id) | clave de idempotencia |

### `odds`
| Columna | Tipo | Notas |
|---|---|---|
| match_id | FK | |
| bookmaker | text | |
| snapshot | text | ej. `opening` / `closing` |
| odds_home, odds_draw, odds_away | numeric | |
| odds_over25, odds_under25 | numeric, null | |
| **único** | (match_id, bookmaker, snapshot) | |

> Las probabilidades implícitas (sin margen) se calculan en el análisis, no se guardan como dato crudo.

---

## Modelos y predicciones

### `model_versions`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| name | text | `elo`, `dixon_coles` |
| version | text | |
| params | jsonb | hiperparámetros (ej. decaimiento temporal) |
| trained_through | date | último dato usado |
| git_commit | text | reproducibilidad |
| created_at | timestamptz | |

### `team_ratings`
| Columna | Tipo | Notas |
|---|---|---|
| team_id, model_version_id | FK | |
| as_of_date | date | |
| elo | numeric, null | |
| attack, defense | numeric, null | |
| home_advantage | numeric, null | |
| **único** | (team_id, model_version_id, as_of_date) | |

### `predictions`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| match_id, model_version_id | FK | |
| created_at | timestamptz | cuándo se generó |
| is_frozen | bool | última predicción previa al partido |
| p_home, p_draw, p_away | numeric | suman 1 |
| p_over25, p_btts | numeric | mercados derivados |
| score_matrix | jsonb | matriz de marcadores (ej. 0 a 7 goles por lado) |
| expected_goals_home, expected_goals_away | numeric | |

**Regla:** una vez `is_frozen = true`, la fila no se modifica. El track record se calcula solo con predicciones congeladas.

---

## Monte Carlo

### `simulation_runs`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| league_id, season_id, model_version_id | FK | |
| run_at | timestamptz | |
| n_sims | int | |
| matchday_cutoff | int | |

### `simulation_results`
| Columna | Tipo | Notas |
|---|---|---|
| run_id, team_id | FK | |
| p_champion, p_champions_league, p_relegation | numeric | |
| expected_position, expected_points | numeric | |
| position_dist | jsonb | distribución de posiciones finales |

### `match_importance`
| Columna | Tipo | Notas |
|---|---|---|
| run_id, match_id | FK | |
| importance_index | numeric | cuánto mueve las probabilidades |
| detail | jsonb | desglose (título / Champions / descenso) |

---

## Jugadores (condicional)

> Solo se crean si en la semana 1 encontramos una fuente limpia y con términos de uso aceptables.

### `players`
id, name, team_id, position, source, source_player_id.

### `player_season_stats`
player_id, season_id, goals, assists, minutes, clean_sheets (solo porteros), updated_at.

---

## Operación

### `pipeline_runs`
| Columna | Tipo | Notas |
|---|---|---|
| id | PK | |
| started_at, finished_at | timestamptz | |
| status | text | `ok`, `error` |
| rows_inserted, rows_updated | int | |
| error_message | text, null | |

---

## Preguntas abiertas para la semana 1
- [ ] ¿Qué fuente trae fixture confiable y con qué límites de requests?
- [ ] ¿Qué fuente trae goleadores/asistencias y bajo qué términos?
- [ ] ¿Qué cuotas están disponibles (cierre, apertura, más/menos 2.5)?
- [ ] ¿Cómo se manejan los partidos postergados (se reprograma el mismo registro o se crea uno nuevo)?
- [ ] ¿Cuántos goles máximo por lado en la matriz de marcadores?
