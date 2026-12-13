# 03 · Fuentes de datos

> Verificadas en diciembre de 2026. Las URLs cambian de vez en cuando: si una fuente falla con 404, revisa su ficha en el catálogo.

## Tráfico en tiempo real

| | |
|---|---|
| Ficha | https://datos.gob.es/es/catalogo/l01280796-trafico-datos-del-trafico-en-tiempo-real |
| Endpoint | `GET https://informo.madrid.es/informo/tmadrid/pm.xml` |
| Formato | XML |
| Frecuencia | ~5 min (varios ciclos de semáforo) |
| Auth | No |
| Campos | PDF `puntosmedidatraficomdrid.pdf` en la ficha |
| Histórico | Dataset "Tráfico. Histórico de datos del tráfico desde 2013" (CSV mensuales en zip) → backfill |
| Ubicaciones | Dataset "Tráfico. Ubicación de los puntos de medida" |

Campos principales: `idelem` (id del punto), `descripcion`, `intensidad` (veh/h), `ocupacion` (%), `carga` (0-100), `nivelServicio` (0 fluido, 1 lento, 2 retenciones, 3 congestión), `intensidadSat`, `error` (N/S), `subarea`, `st_x`/`st_y` (UTM ETRS89 30N, coma decimal) y `velocidad` (solo M-30).

⚠️ La estructura ha cambiado alguna vez (se añadieron fecha, hora y coordenadas), por eso el parser es tolerante.

## Calidad del aire en tiempo real

| | |
|---|---|
| Ficha | https://datos.gob.es/es/catalogo/l01280796-calidad-del-aire-datos-en-tiempo-real1 |
| Endpoint | `GET https://ciudadesabiertas.madrid.es/dynamicAPI/API/query/calair_tiemporeal.json?pageSize=5000` (también `.xml` y `.csv`) |
| Frecuencia | Cada 20 min (minutos 15, 35 y 55) |
| Auth | No |
| Validación | Los datos en tiempo real **no están validados** (`V`=válido, `N`=no válido) |
| Histórico | Datos horarios y diarios desde 2001 (datasets aparte) → backfill |
| Estaciones | Dataset "Calidad del aire. Estaciones de control" (coordenadas) → dimensión para cruzar con tráfico |

Estructura: una fila por estación + magnitud + día, con `H01..H24` (valores) y `V01..V24` (validación). Código de estación = `PROVINCIA(2) + MUNICIPIO(3) + ESTACION(3)`, por ejemplo `28079004`. Magnitudes clave: 8 = NO₂, 9 = PM2.5, 10 = PM10, 14 = O₃.

## EMT MobilityLabs (BiciMAD y autobuses)

| | |
|---|---|
| Registro | https://mobilitylabs.emtmadrid.es → crea una cuenta y luego una aplicación para obtener `X-ClientId` y `passKey` |
| Swagger | https://apidocs.emtmadrid.es |
| Login | `GET https://openapi.emtmadrid.es/v1/mobilitylabs/user/login/` con cabeceras `X-ClientId` y `passKey` → `data[0].accessToken` |
| BiciMAD | `GET /v2/transport/bicimad/stations/` (cabecera `accessToken`) |
| Llegadas de bus | `POST /v2/transport/busemtmad/stops/{stopId}/arrives/` |
| GTFS EMT | En datos.madrid.es (rutas, paradas, horarios) → dimensión estática |

⚠️ **Antes del primer uso**, comprueba en el Swagger que las rutas y versiones (v1/v2/v3) siguen siendo esas; la EMT las cambia de vez en cuando. Están todas como constantes en `src/pulso_madrid/sources/emt.py`.

## Otras fuentes para ampliar

- **GTFS de Metro / CRTM**: estaciones y líneas de metro como dimensión estática (solo topología, no afluencia).
- **AEMET OpenData**: meteorología (requiere API key gratuita). Útil para P2 y P5, porque la lluvia y el viento afectan al tráfico y a la contaminación.
- **Aparcamientos EMT**: plazas libres en tiempo real (misma API de MobilityLabs).

## Buenas prácticas de uso

- No consultar con más frecuencia que la de actualización de la fuente.
- User-Agent identificable (configurado en `PULSO_USER_AGENT`).
- Citar la fuente ("Ayuntamiento de Madrid" / "EMT de Madrid") al publicar resultados.
