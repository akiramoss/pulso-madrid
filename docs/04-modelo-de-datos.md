# 04 · Modelo de datos

## Bronze

```
data/bronze/
├── _manifest/
│   └── trafico.jsonl            # {source, url, path, sha256, size_bytes, fetched_at, duplicate}
├── trafico/
│   └── ingest_date=2026-12-13/
│       └── trafico_20261213T080500Z.xml
├── calidad_aire/ ...
├── bicimad/ ...
└── emt_llegadas/ ...
```

## Silver

### `silver.trafico` — partición `fecha`
| Columna | Tipo | Descripción |
|---|---|---|
| medido_en | timestamp (Europe/Madrid) | Momento de la medición (`fecha_hora` del XML) |
| fecha | string AAAA-MM-DD | Partición (fecha local) |
| idelem | int64 | Id del punto de medida |
| descripcion | string | Ubicación |
| intensidad | double | Vehículos/hora |
| ocupacion | double | % de tiempo que el detector está ocupado |
| carga | double | Grado de uso de la vía (0-100) |
| nivel_servicio | int8 | -1 sin datos (no documentado) · 0 fluido · 1 lento · 2 retenciones · 3 congestión |
| velocidad | double | km/h (solo M-30) |
| error | bool | El sensor reporta error |
| lat, lon | double | WGS84 |

**Clave natural**: (`idelem`, `medido_en`)

### `silver.calidad_aire` — partición `fecha`
| Columna | Tipo | Descripción |
|---|---|---|
| medido_en | timestamp (Europe/Madrid) | Fin del intervalo horario (las horas futuras que la API rellena con 0 se descartan) |
| fecha | string | Partición: día medido (H24 pertenece a ese día) |
| codigo_estacion | string | p. ej. `28079004` |
| magnitud | int16 | Código de contaminante |
| contaminante | string | NO2, PM10, O3... |
| valor | double | µg/m³ (mg/m³ para CO) |
| valido | bool | Validado por el sistema |

**Clave natural**: (`codigo_estacion`, `magnitud`, `medido_en`)

### `silver.bicimad_estado` (fase 2)
`capturado_en, fecha, id_estacion, nombre, activa, bicis_disponibles, huecos_libres, total_bases, lat, lon` · clave (`id_estacion`, `capturado_en`)

### `silver.emt_llegadas` (fase 2)
`capturado_en, fecha, id_parada, linea, destino, id_bus, segundos_estimados, distancia_m` · clave (`id_parada`, `id_bus`, `capturado_en`)

## Dimensiones (estáticas)
- `dim_punto_trafico` (ubicaciones de los sensores)
- `dim_estacion_aire` (coordenadas de las estaciones de control)
- `dim_parada_emt`, `dim_linea_emt` (GTFS)
- `dim_zona`: rejilla H3 o distritos de Madrid para agregar por zona

## Gold (fase 2)

| Tabla | Grano | Uso |
|---|---|---|
| `trafico_zona_hora` | zona × hora | Mapa de calor de atascos (P1) |
| `trafico_vs_aire` | estación de aire × hora | Intensidad media de sensores a < 1 km vs NO₂/PM (P2) |
| `bicimad_disponibilidad_hora` | estación × hora × día de semana | % del tiempo vacía o llena (P3) |
| `emt_retrasos_linea` | línea × hora | Retraso estimado vs tráfico del recorrido (P4) |

## Calidad de datos (checks previstos)
- `intensidad >= 0`, `0 <= ocupacion <= 100`, `nivel_servicio ∈ {-1,0,1,2,3}`
- `lat`/`lon` dentro de la bounding box de Madrid
- Frescura: el último `medido_en` tiene menos de 30 min (alerta si una fuente deja de llegar)
- Volumen: nº de sensores por descarga dentro de ±20 % de la media
