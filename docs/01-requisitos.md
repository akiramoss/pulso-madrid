# 01 · Requisitos

## Objetivo

Construir una plataforma que ingiera de forma continua datos abiertos de movilidad y medio ambiente de Madrid, los guarde de forma fiable y los transforme en tablas analíticas para responder preguntas sobre la ciudad. Es un proyecto de aprendizaje: el **proceso** (ingesta robusta, calidad de datos, orquestación, cloud) importa tanto como el resultado.

## Preguntas de negocio

| # | Pregunta | Fuentes |
|---|---|---|
| P1 | ¿Cómo evoluciona el tráfico por zona y hora? ¿Dónde se forman los atascos? | Tráfico |
| P2 | ¿Hay relación entre la intensidad de tráfico y los niveles de NO₂ y PM cercanos? | Tráfico + Aire |
| P3 | ¿Qué estaciones de BiciMAD se vacían o se llenan, y a qué horas? | BiciMAD |
| P4 | ¿Cuánto se retrasan los buses de una línea cuando hay tráfico denso? | EMT + Tráfico |
| P5 | (Extra) ¿Se puede predecir la ocupación de una estación de BiciMAD con 1 h de antelación? | BiciMAD (+ clima) |

## Requisitos funcionales

- **RF1** Ingerir tráfico cada 5 min, calidad del aire cada 20 min, BiciMAD cada 10 min y llegadas de bus de paradas configuradas cada 5-10 min.
- **RF2** Guardar cada respuesta cruda sin modificar (bronze), con trazabilidad (URL, hash, hora, tamaño).
- **RF3** No guardar dos veces el mismo contenido consecutivo.
- **RF4** Generar tablas silver tipadas, deduplicadas y con coordenadas WGS84.
- **RF5** Permitir reprocesar un día concreto sin duplicar datos (idempotencia).
- **RF6** Hacer backfill del histórico (tráfico desde 2013, aire desde 2001).
- **RF7** Generar tablas gold con métricas agregadas por zona y hora.
- **RF8** Exponer los datos gold a un dashboard (en un repo aparte).

## Requisitos no funcionales

- **RNF1 Robustez**: los errores de red y los 5xx se reintentan con backoff; un fichero corrupto no tumba el procesamiento del día.
- **RNF2 Tolerancia a cambios de esquema**: los parsers aceptan campos nuevos o ausentes sin romper.
- **RNF3 Seguridad**: los secretos solo van en `.env` (ignorado por git) o en el gestor de secretos del cloud; XML parseado con `defusedxml`.
- **RNF4 Reproducibilidad**: dependencias bloqueadas (`uv.lock`), funciona en Windows y Linux.
- **RNF5 Testeable sin red**: todos los tests usan fixtures y mocks HTTP.
- **RNF6 Coste cero**: todo en local o en capas gratuitas (Databricks Free Edition, GitHub Actions).
- **RNF7 Buen uso de las APIs**: User-Agent identificable y frecuencias no superiores a la de actualización de cada fuente.

## Fuera de alcance (por ahora)

- Datos de afluencia del metro en tiempo real (no son públicos; solo hay agregados anuales).
- Streaming real (Kafka): el polling cada pocos minutos basta. Puede ser una ampliación de aprendizaje.
