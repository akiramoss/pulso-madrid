# ADR 0002 · Polars en local, PySpark en Databricks

- **Estado**: aceptada
- **Fecha**: 2026-12-13

## Contexto
El volumen es de unos pocos GB al año: cabe de sobra en un portátil. Spark en local, y sobre todo en Windows, necesita Java y winutils, y da guerra. Aun así, el objetivo de carrera es Databricks, que trabaja con Spark.

## Decisión
- **Fases 1-2 (local)**: transformaciones con **Polars**, que es rápido, sin JVM y tiene una API parecida a la de Spark.
- **Fase 3 (Databricks)**: reescribir silver/gold en **PySpark / Spark SQL**, con los mismos esquemas de `docs/04-modelo-de-datos.md`.

## Alternativas
- *PySpark desde el día 1*: más fiel al destino, pero mucha fricción en Windows y bucles de desarrollo lentos.
- *dbt + DuckDB*: muy demandado y buena opción para gold. Se puede añadir más adelante (dbt también funciona sobre Databricks).

## Consecuencias
- ✅ Desarrollo local rápido y sin dolores de instalación.
- ✅ La reescritura a Spark es un ejercicio de aprendizaje en sí: la misma lógica en dos motores.
- ⚠️ Habrá dos implementaciones durante un tiempo. Los tests sobre fixtures deben valer para ambas.
