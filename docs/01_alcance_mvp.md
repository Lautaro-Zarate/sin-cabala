# 01 · Alcance del MVP — Sin Cábala

**Proyecto:** Sin Cábala (sincabala.com)
**Lema provisorio:** datos contra superstición
**Liga del MVP:** Premier League (luego: 5 grandes de Europa, Liga Argentina y Brasileirao)
**Objetivo principal:** PREDECIR resultados. Lo informativo (fixture, tablas) existe para que la gente vuelva y conecte con las predicciones.
**Objetivo secundario:** proyecto de portfolio para CV de científico de datos (perfil fullstack).

---

## 1. Datos y pipeline
- Histórico de resultados de la Premier (8 a 10 temporadas) con `league` y `season` como columnas desde el día uno.
- Fixture, resultados y cuotas históricas (para el benchmark contra el mercado).
- Actualización automática diaria (GitHub Actions): trae resultados y fixture nuevos, recalcula todo y guarda en la base.
- Pipeline idempotente: se puede correr dos veces sin duplicar datos.
- Manejo de partidos postergados y cambios de horario.

## 2. Modelos
- **Elo** como baseline.
- **Dixon-Coles / Poisson** como modelo principal (ataque, defensa, ventaja de local, decaimiento temporal).
- Salidas: probabilidades de local / empate / visitante, matriz de marcadores exactos y mercados derivados (más/menos 2.5, ambos anotan).
- **Mismo modelo para todos los partidos.** Solo varía cuánto detalle se muestra.
- Cada predicción se guarda con timestamp y versión del modelo ANTES del partido.

## 3. Validación
- Backtesting con split temporal (nunca mezclar futuro con pasado).
- Métricas: Brier score, log loss y RPS.
- Curvas de calibración.
- Comparación contra Elo y contra las cuotas del mercado (probabilidades implícitas sin margen).

## 4. Monte Carlo
- Simulación de lo que queda de la temporada.
- Probabilidad de campeón, Champions y descenso, más posición final esperada por equipo.
- **Índice de importancia** de cada partido: cuánto mueve esas probabilidades según el resultado.

## 5. Front (páginas)
- **Inicio / Fixture de la semana:** tarjetas con probabilidades 1X2 y marcador más probable. Los partidos con mayor índice de importancia se destacan.
- **Página de partido:** mapa de calor de marcadores, mercados derivados, forma reciente y enfrentamientos previos.
- **Página de equipo:** rating, ataque/defensa, racha, próximos rivales y chances en la Monte Carlo.
- **Tablas:** posiciones actualizadas y goleadores.
- **Simulador "what-if":** forzar resultados de partidos y ajustar la fuerza ofensiva/defensiva de un equipo, con recálculo de chances.
- **Track record:** predicciones congeladas vs. resultado real.
- **Backtesting y calibración:** métricas y gráficos.
- **Metodología:** modelo usado, supuestos y limitaciones.
- **Disclaimer legal:** no es asesoramiento para apuestas.

## 6. Ingeniería y entrega
- API (FastAPI) y base de datos (Postgres).
- Tests básicos y CI.
- Deploy público con link.
- README con decisiones, qué se probó, qué falló y qué se aprendió.
- Diseño cuidado, responsive y modo oscuro si da el tiempo.

---

## Condicionales (según disponibilidad de datos)
- **Goleadores:** entra al MVP si hay una fuente con cobertura limpia y términos de uso aceptables.
- **Asistencias y vallas invictas:** entran solo si esa misma fuente las ofrece. Si no, pasan a v2.
- Los CSV de football-data.co.uk solo traen datos por partido, no por jugador.

## Fuera del MVP (v2)
- Otras ligas.
- xG como feature.
- Modelo en vivo.
- Comparador de jugadores.
- Alertas y newsletter.
- Monetización.

## Lo que el what-if NO promete
- No hay what-if automático por alineaciones o lesiones concretas (no tendremos datos de plantel). Se simula ajustando manualmente la fuerza ofensiva/defensiva de un equipo.

## Orden de construcción
1. Datos y esquema
2. Elo y Dixon-Coles
3. Backtesting y calibración
4. Monte Carlo
5. API y pipeline automático
6. Front principal
7. What-if, track record y metodología
8. Deploy, tests y README

> Los pasos 2 y 3 se validan en notebook antes de escribir una línea de front.

## Criterio de prioridad
Si hay que elegir entre sumar una feature o mejorar el modelo y su validación, **gana el modelo y la validación**.
