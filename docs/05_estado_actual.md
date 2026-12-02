# 05 · Estado actual — Sin Cábala

**Última actualización:** 01/12/2026
**Semana del roadmap:** *Semana 1 · Setup y datos*

> **Cómo usarlo:** reemplazá este archivo completo al cerrar cada chat de trabajo. Tiene que dar una foto rápida de dónde estamos, para que el próximo chat arranque sin repasar todo.

---

## Resumen en una línea
Alcance del MVP definido, roadmap de 9 semanas armado y nombre elegido. Todavía no hay código.

## Hecho
- [x] Idea y alcance del MVP definidos (`01_alcance_mvp.md`).
- [x] Roadmap de 9 a 11 semanas de 20 h semanales (`02_roadmap.md`).
- [x] Nombre elegido: **Sin Cábala**. Dominio *sincabala.com* disponible.
- [x] Borrador de esquema de datos (`04_esquema_datos.md`).
- [x] Proyecto de Claude armado con instrucciones y archivos de conocimiento.
- [x] Brand y paleta de colores definido (`03_decisiones.md`). 
- [x] Cobertura y términos de uso de la fuente de goleadores/asistencias (`03_decisiones.md`).
- [x] Límites del plan gratuito de las APIs de fixture (`03_decisiones.md`).

## En curso 
- Crear el repo (monorepo) y preparar el entorno.

## Próximo paso
**Semana 1 · Setup y datos:**
1. Pendiente comprar el dominio y chequear usuarios de redes.
2. Levantar Postgres con Docker.
3. Ingestar el histórico de la Premier y las cuotas.
4. Armar el esquema de base de datos (Guía `04_esquema_datos.md`)
5. Ingesta del historico de la Premier League *(8 temporadas, comprobar si la fuente lo permite)* y de cuotas.
6. Mapeo de nombres de equipos entre fuentes (aliases).
7. Exploración básica de datos y chequeos de calidad.

## Decisiones pendientes
Ver la sección "Decisiones pendientes" de `03_decisiones.md`.

## Métricas del modelo
Todavía no hay. Cuando existan, anotar acá la última medición:

| Modelo | Versión | Período de test | Brier | Log loss | RPS |
|---|---|---|---|---|---|
| Elo | | | | | |
| Dixon-Coles | | | | | |
| Mercado (cuotas) | | | | | |

## Qué falló / qué aprendimos
(Vacío por ahora. Anotar acá los problemas y hallazgos: sirven para el README final.)

## Links útiles
- Repo: (pendiente)
- Deploy: (pendiente)
- Base de datos: (pendiente)
