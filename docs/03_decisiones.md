# 03 · Registro de decisiones — Sin Cábala

**Para qué sirve:** cada decisión técnica o de producto queda anotada con su porqué. Es material directo para el README y para defender el proyecto en entrevistas.

**Cómo usarlo:** al cerrar cada chat de trabajo, agregá las decisiones nuevas arriba de todo (la más reciente primero), usando la plantilla del final.

---

## Decisiones tomadas

### D-001 · Nombre y dominio
- **Decisión:** el proyecto se llama **Sin Cábala**, dominio sincabala.com.
- **Por qué:** identidad Argentina, con carácter, "datos contra superstición". Encaja con el enfoque estadístico. Dominio disponible.
- **Dominio a comprar** *sincabala.com*.
- **Branding:** Branding completado, paleta de colores definida. 
- #BFC36C como color primario, 
- #416d40 como color secundario, 
- #1f2621 Como color negro para textos y fondos oscuros, 
- #fbfbfb como color blanco para textos y fondos claros. 

### D-002 · Una sola liga al inicio (Premier League)
- **Decisión:** el MVP cubre solo la Premier League. Después, las 5 grandes ligas de Europa (Liga española, Ligue 1, Calcio y Eredivisie o Liga portuguesa, *estas dos ultimas a elegir*), para latinoamerica *Liga Argentina y Brasileirao*. Incluso para versiones más avanzadas, existe la posibilidad de agregar *Champions League* y *Copa Libertadores*
- **Por qué:** mejor cobertura de datos y documentación, y es la liga que mejor conozco, por lo que detecto enseguida si el modelo dice algo raro.
- **Consecuencia:** el esquema lleva `league` y `season` desde el día uno. *Argentina* (torneos con fases, zonas y playoffs) y *Brasil* se tratan después, y su cobertura de datos hay que verificarla antes de comprometerse. También se verá más adelante el formato de las copas internacionales mencionadas anteriormente.

### D-003 · Dixon-Coles como modelo principal, Elo como baseline
- **Decisión:** Dixon-Coles/Poisson con decaimiento temporal como modelo principal; Elo como referencia simple.
- **Por qué:** el modelo de goles da directamente la matriz de marcadores (mapa de calor de goles), el 1X2 y los mercados derivados, y alimenta la Monte Carlo. Elo sirve para demostrar que la complejidad se justifica.

### D-004 · Mismo modelo para todos los partidos
- **Decisión:** se calcula lo mismo para todos los partidos; solo cambia cuánto detalle se muestra (básico en la tarjeta, completo al hacer clic).
- **Por qué:** usar modelos distintos según importancia complica el backtesting y resta credibilidad. Correr el modelo en todos los partidos no cuesta nada.

### D-005 · Índice de importancia basado en la Monte Carlo
- **Decisión:** la importancia de un partido se mide por cuánto cambian las probabilidades de título, Champions o descenso según su resultado.
- **Por qué:** es objetivo, automático y mejor que una lista fija de "partidos grandes".

### D-006 · Validación sin fuga de datos
- **Decisión:** el backtesting siempre usa split temporal. Métricas: Brier, log loss y RPS, más curvas de calibración.
- **Por qué:** es lo que más pesa en un CV de data science. Mezclar futuro con pasado invalidaría todo.

### D-007 · Benchmark contra el mercado
- **Decisión:** comparar el modelo contra las probabilidades implícitas de las cuotas históricas (quitando el margen de la casa).
- **Por qué:** es el benchmark más duro que existe. No se espera ganarle, sino medir cuánto nos acercamos.

### D-008 · Predicciones congeladas
- **Decisión:** cada predicción se guarda con timestamp y versión del modelo antes del partido, y no se modifica.
- **Por qué:** permite el track record público y auditar el modelo sin trampa.

### D-009 · Pipeline idempotente y automático
- **Decisión:** GitHub Actions diario; el pipeline puede correrse dos veces sin duplicar datos.
- **Por qué:** robustez ante reintentos y fallas, y demuestra criterio de ingeniería.

### D-010 · Alcance del what-if
- **Decisión:** el what-if permite forzar resultados y ajustar a mano ataque/defensa de un equipo. No hay what-if por alineaciones.
- **Por qué:** es lo que el modelo soporta bien. Las alineaciones requerirían datos de plantel que no vamos a tener en el primer MVP.

### D-011 · Goleadores, asistencias y vallas invictas son condicionales
- **Decisión:** entran al MVP solo si hay fuente limpia y con términos de uso aceptables. Idealmente tratar de que entre en el MVP. Investigar las APIs de *API-Football* y *Football-Data.org*
- **Por qué:** football-data.co.uk no trae datos por jugador. Evitamos scrapear FBref/Opta por restricciones de términos de uso.

### D-012 · Prioridad: modelo y validación sobre features
- **Decisión:** ante la duda, se prioriza la calidad del modelo y su validación.
- **Por qué:** es lo que diferencia al proyecto de un clon de sitios de estadísticas.

### D-013 · Stack tecnológico
- **Decisión:**
- Modelos y análisis: Python 3.13, pandas, numpy, scipy (optimize para ajustar Dixon-Coles por máxima verosimilitud), statsmodels (contraste con Poisson GLM) y scikit-learn (métricas y calibración).
- Monte Carlo: numpy vectorizado (numba solo si hace falta velocidad).
- Entorno Python: uv.
- Base de datos: PostgreSQL (Docker en local, Neon en producción).
- Acceso a datos: SQLAlchemy 2 + Alembic (migraciones).
- API: FastAPI + Pydantic.
- Pipeline: GitHub Actions con cron.
- Front: Next.js + TypeScript + Tailwind + shadcn/ui.
- Gráficos: Recharts para líneas y barras; mapa de calor de marcadores propio (CSS grid o SVG).
- Calidad: pytest, ruff y pre-commit; ESLint y unos pocos tests de front (Playwright o Vitest).
- Tracking de experimentos: tabla model_versions (sin MLflow).
- Herramientas de trabajo: Claude Code para escribir código; chat del Proyecto para planificar y decidir.
- **Por qué:** es el stack estándar para llevar modelos de data science a producción, demuestra perfil fullstack y es defendible en entrevista. Cada pieza resuelve una necesidad concreta sin sumar complejidad innecesaria.

### D-014 . Hosting
- **Decision**
- Base de Datos: *Neon*
- Front-end: *Vercel*
- API: *Render*
- Pipeline: *Github Actions*
- **¿Por qué?**
- Neon: plan gratuito permanente, con 1 GB por proyecto y 100 CU-horas de compute al mes; el compute se apaga tras 5 minutos de inactividad. 
- La base gratuita de Render expira a los 30 días, y Supabase pausa proyectos tras una semana de poca actividad: por eso la base va en Neon.
- La API gratuita de Render se apaga tras 15 minutos sin tráfico y tarda alrededor de un minuto en volver; su disco es efímero (nada se guarda en archivos locales, todo va a Postgres).
- El pipeline va en GitHub Actions y no en Render porque Render gratuito se apaga y no sirve para tareas programadas confiables.

### D-015 · Decisiones de arquitectura
- **Decisión**
- El front lee siempre a través de FastAPI (una sola fuente de verdad), no directo de la base.
- El what-if corre on demand en la API, con simulación vectorizada y pocas corridas (5 a 10 mil), simulando solo los partidos que faltan.
- El pipeline escribe todo precalculado (ratings, predicciones, Monte Carlo, importancia); la API y el front solo leen, salvo el what-if.
- Todo se guarda en Postgres; nada depende del disco de los servidores.
- **Por qué:** más limpio, testeable y reutilizable (otras ligas o una API pública a futuro). Evita duplicar la lógica del modelo en JavaScript.
- Consecuencias / riesgos: el what-if depende de que la API esté despierta (arranque en frío de Render gratuito). Hay que vigilar el tiempo de cómputo con la RAM limitada del plan gratuito.

### D-016: Fuentes de datos (2026-11-26)

**Decisión** Dos fuentes con roles separados.
- football-data.org (API v4, plan gratis): fixture de la temporada,
  resultados recientes, tabla actual, goleadores. Asistencias: opcional.
- Verificar si esta fuente `.org` contiene el resto de las jornadas (hasta la 38) para la *Monte Carlo*
- football-data.co.uk (CSV): resultados históricos y cuotas, solo para
  entrenamiento y backtesting.
- Tabla y vallas por equipo se derivan de nuestros resultados.

**Por qué.**
- La API cubre lo vivo (fixture completo, resultados, tabla).
- Los CSV son la única fuente gratuita de cuotas históricas, necesarias
  para comparar contra el mercado.
- Responsabilidades separadas: si una cae, la otra no se contamina.

**Términos de uso.**
- football-data.org: atribución "Football data provided by the
  Football-Data.org API"; key para una sola app/dominio; no guardar la
  key en repos públicos (GitHub Secrets).
- football-data.co.uk: uso pensado para particulares / investigación
  académica; descarga automatizada máx. 2 veces por semana; no apto para
  uso comercial ni entrenamiento masivo con bots.

**Reglas de pipeline.**
- API: corrida diaria; solo partidos FINISHED; guardar fetched_at.
- CSV: históricos bajados a mano una vez; 
- CSV: temporada actual como máximo 2 veces por semana (p. ej. lunes y jueves); upsert idempotente por
  fecha + equipos; CSV crudos fuera del repo público.
- Web pública: mostrar solo métricas derivadas de las cuotas, no las
  cuotas crudas. *Atribuir ambas fuentes en el footer.*
- Cuotas: fijar de antemano apertura o cierre y compararlas contra el
  mismo momento en que se congela la predicción.

**Riesgos aceptados.**
- La política de .co.uk es ambigua para un portfolio público.
- Delay de scores y calendarios en plan gratis de .org (no importante pero igual medir).

**Alternativas descartadas.**
- API-Football: gratis solo 2022-2024; Pro US$19/mes.
- FPL API: sin especificación y T&C que prohíben extracción automatizada.
- TheStatsAPI (partner de .co.uk): paga; *reconsiderar si se monetiza.*

**Cuándo reabrir.** Si se monetiza, si crece el tráfico, o si el
operador de .co.uk cambia la política.

**Pendiente.** Cuántas temporadas históricas da .org gratis; filas del
fixtures.csv; mapeo de nombres de equipos entre fuentes.
---

## Decisiones pendientes
- [x] ¿Monorepos o repos separados? *Monorepos (a realizar)*.
- [x] ¿Cuántas temporadas históricas usar? *8 a chequear cuantas permite el plan free de data.org*.
- [x] Brand, paleta y tipografías: **Decisión D-001*
- [x] ¿Escribir el código en el chat o con Claude Code? *De momento, en el chat, en la sección "Proyectos"*.
- [x] Fuente de fixture y de goleadores (se verifica en la semana 1). *Decisión D-016*
- [ ] Reglas de cupos (Champions/descenso) configurables por temporada.

---

## Plantilla para nuevas decisiones

```
### D-0XX · Título corto
- **Fecha:** 
- **Decisión:** 
- **Por qué:** 
- **Alternativas descartadas:** 
- **Consecuencias / riesgos:** 
```
