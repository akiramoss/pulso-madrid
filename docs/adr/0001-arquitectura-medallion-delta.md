# ADR 0001 · Arquitectura medallion con Delta Lake

- **Estado**: aceptada
- **Fecha**: 2026-12-13

## Contexto
Vamos a ingerir varias fuentes con esquemas que cambian, queremos poder reprocesar y el objetivo final es Databricks.

## Decisión
- Tres capas: **bronze** (raw inmutable, ficheros), **silver** (Delta, tipado y deduplicado) y **gold** (Delta, métricas).
- Bronze guarda la respuesta HTTP sin tocar, más un manifiesto JSONL con hash.
- Silver y gold en **Delta Lake** desde el primer día, con la librería `deltalake` (delta-rs) en local.

## Alternativas
- *Parquet a secas*: más sencillo, pero sin transacciones ACID, sin sobrescritura por partición segura y sin time travel.
- *Base de datos (PostgreSQL)*: buena para servir datos, pero no es como se trabaja en un lakehouse y no te prepara para Databricks.

## Consecuencias
- ✅ Mismo formato en local y en Databricks: migrar es cambiar rutas y motor, no datos.
- ✅ Time travel (`versionAsOf`) y sobrescritura idempotente por partición.
- ⚠️ Bronze crece rápido (~100 KB × 288 descargas/día solo de tráfico). Habrá que comprimir o rotar: tarea futura.
