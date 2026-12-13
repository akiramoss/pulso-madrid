# 05 · Roadmap

Cada tarea = una rama (`feat/...`) y un PR. Marca las casillas a medida que avances.

## Fase 0 · Setup ✅
- [x] Estructura del repo, uv, ruff, mypy, pre-commit, CI
- [x] Documentación de diseño (requisitos, arquitectura, fuentes, modelo, ADRs)
- [x] Cliente HTTP con reintentos, BronzeWriter con manifiesto y dedupe
- [x] Ingestores de tráfico y calidad del aire + silver de ambos
- [x] Cliente EMT (login, BiciMAD, llegadas) + ingestores a bronze
- [x] Dagster con assets y schedules (apagados)

## Fase 1 · Bronze y silver en marcha (semanas 1-2)
- [x] Primera ingesta real de tráfico y aire; parsers verificados con datos reales (ajustes: horas futuras en aire, `nivelServicio = -1`)
- [ ] Guardar un fichero real de cada fuente como fixture nuevo en `tests/fixtures/`
- [ ] Activar los schedules en Dagster y dejarlo corriendo 2-3 días
- [~] `feat/backfill-trafico` (en curso): código y tests listos (`pulso backfill trafico --desde AAAA-MM`). Pendiente: primera ejecución real, ADR 0005 (tabla aparte `trafico_15min`), docs 03/04 y README
- [ ] `feat/backfill-aire`: ídem con los datos horarios de calidad del aire
- [ ] `feat/data-quality`: checks de la sección de calidad en `docs/04` (empezar con asserts en Polars; luego probar Great Expectations o Pandera)

## Fase 2 · EMT y gold (semanas 3-5)
- [x] Registrarse en MobilityLabs y primera ingesta de BiciMAD (login con email/contraseña mientras la app está en moderación)
- [x] `feat/silver-bicimad`
- [ ] `feat/silver-emt-llegadas`
- [ ] `feat/relogin-emt`: renovar el token ante un 401
- [ ] `feat/dimensiones`: ubicaciones de sensores, estaciones de aire, GTFS EMT
- [ ] `feat/gold-trafico-aire`: cruce por distancia (haversine o H3)
- [ ] `feat/gold-bicimad`: disponibilidad por hora y día de la semana
- [ ] Notebook de análisis con las primeras respuestas a P1-P3

## Fase 3 · Databricks (semanas 6-8)
- [ ] Cuenta en Databricks Free Edition; catálogo `pulso` con esquemas `bronze`, `silver` y `gold`
- [ ] Subir bronze a un Volume y reescribir silver/gold en PySpark
- [ ] Probar Auto Loader para leer bronze de forma incremental
- [ ] Probar Lakeflow Declarative Pipelines (antes DLT) con *expectations* para calidad de datos
- [ ] Desplegar con Asset Bundles (`databricks bundle deploy`) desde la CI
- [ ] Preparar la certificación *Databricks Certified Data Engineer Associate* con este proyecto como práctica

## Fase 4 · Producto (después)
- [ ] Repo aparte `pulso-madrid-web` (Angular + mapa) que lea gold mediante una API o ficheros exportados
- [ ] Modelo de predicción de ocupación de BiciMAD (P5)
- [ ] (Aprendizaje) Ingesta streaming con Kafka/Redpanda en local
