# 02 · Roadmap — Sin Cábala (MVP Premier League)

**Dedicación:** 20 horas semanales
**Duración estimada:** 9 semanas (~180 h). Realista: 9 a 11 semanas, porque datos y validación suelen dar sorpresas.
**Cómo usarlo:** marcá `[x]` lo que se termina y actualizá `05_estado_actual.md` al cerrar cada semana.

---

## Semana 1 · Setup y datos
- [ ] Repo en GitHub (monorepo: `/data`, `/models`, `/api`, `/web`), entorno Python, Docker con Postgres local.
- [ ] Esquema de base de datos con `league` y `season` (ver `04_esquema_datos.md`).
- [ ] Ingesta del histórico de la Premier (8 a 10 temporadas) y de cuotas.
- [ ] Mapeo de nombres de equipos entre fuentes (aliases).
- [ ] Exploración básica de datos y chequeos de calidad.
- [x] **Verificar fuentes de fixture y goleadores** (cobertura, límites, términos de uso). Goleadores entra en el MVP. Aún por verse lo de asistidores.

## Semana 2 · Modelos
- [ ] Elo baseline en notebook.
- [ ] Dixon-Coles: ataque, defensa, ventaja de local, corrección de marcadores bajos, decaimiento temporal.
- [ ] Matriz de marcadores exactos y probabilidades 1X2.
- [ ] Mercados derivados (más/menos 2.5, ambos anotan).

## Semana 3 · Validación (punto de control)
- [ ] Backtesting con split temporal (ventana expansiva o rodante).
- [ ] Brier score, log loss y RPS.
- [ ] Curvas de calibración.
- [ ] Comparación contra Elo y contra el mercado.
- [ ] **Punto de control:** si el modelo no está bien validado, no se avanza.

## Semana 4 · Monte Carlo
- [ ] Simulación del resto de la temporada (miles de corridas).
- [ ] Probabilidad de campeón, Champions y descenso; posición esperada.
- [ ] Índice de importancia por partido.
- [ ] Reglas de desempate y cupos configurables por liga/temporada.

## Semana 5 · API y pipeline
- [ ] FastAPI con endpoints principales.
- [ ] GitHub Actions diario (traer datos, actualizar ratings, predecir, simular).
- [ ] Idempotencia y manejo de postergados.
- [ ] **Congelado de predicciones con timestamp y versión del modelo.** Conviene que corra cuanto antes para que el track record empiece a acumular datos.

## Semana 6 · Front base
- [ ] Sistema de diseño (brand, paleta, tipografías, componentes).
- [ ] Inicio con fixture de la semana (tarjetas 1X2 + marcador más probable + destacado por importancia).
- [ ] Tabla de posiciones.
- [ ] Página de partido con mapa de calor de marcadores.

## Semana 7 · Front 2
- [ ] Página de equipo.
- [ ] Goleadores (y asistencias/vallas invictas si hay fuente).
- [ ] Página de track record.

## Semana 8 · What-if y transparencia
- [ ] Simulador what-if (forzar resultados + ajustar ataque/defensa).
- [ ] Página de backtesting y calibración.
- [ ] Página de metodología.
- [ ] Disclaimer legal.

## Semana 9 · Cierre
- [ ] Deploy (front, API y base).
- [ ] Tests y CI.
- [ ] README con decisiones, fallos y aprendizajes.
- [ ] Pulido de diseño, responsive y modo oscuro.
- [ ] Colchón para lo que se haya atrasado.

---

## Puntos de control
| Semana | Pregunta clave |
|---|---|
| 1 | ¿Tenemos fuente confiable de fixture y de goleadores? |
| 3 | ¿El modelo está calibrado y se acerca al mercado? Si no, no se avanza. |
| 5 | ¿El pipeline corre solo y congela predicciones? |
| 9 | ¿Se puede abrir con un link y entender sin explicación? |

## Después del MVP
Otras ligas (1 a 2 semanas cada una si el esquema está bien), xG como feature, modelo en vivo, comparador de jugadores, alertas.
