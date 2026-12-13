# ADR 0003 · Orquestación con Dagster

- **Estado**: aceptada
- **Fecha**: 2026-12-13

## Contexto
Necesitamos ejecutar ingestas cada 5-20 minutos, encadenar bronze → silver y ver el histórico de ejecuciones.

## Decisión
**Dagster** en local (`dagster dev`), con cada capa de cada fuente modelada como *asset*. En la fase 3, la parte que corra en la nube pasará a **Databricks Workflows**.

## Alternativas
- *Apache Airflow*: el más pedido en ofertas de empleo. En Windows necesita Docker o WSL y es más pesado para un proyecto personal. Conviene aprenderlo igualmente; ver la nota.
- *GitHub Actions con cron*: gratis y sin servidor, pero el mínimo práctico es de ~5 min y no garantiza puntualidad. Valdría para un MVP.
- *Cron / Programador de tareas de Windows*: sin UI ni linaje.

## Consecuencias
- ✅ Corre nativo en Windows, con UI, linaje de assets y metadatos por ejecución (bytes, filas, duplicados).
- ✅ El modelo de assets encaja con medallion.
- 📝 Nota de aprendizaje: cuando el pipeline funcione, puedes replicar un DAG en Airflow (rama `learn/airflow`) para poder hablar de ambos en entrevistas.
