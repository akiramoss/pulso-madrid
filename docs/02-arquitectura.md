# 02 · Arquitectura

## Visión general (medallion)

```mermaid
flowchart TB
    subgraph S[Fuentes externas]
        S1[informo.madrid.es<br/>pm.xml]
        S2[ciudadesabiertas.madrid.es<br/>calair_tiemporeal.json]
        S3[openapi.emtmadrid.es<br/>BiciMAD · buses]
    end

    subgraph ING[Ingesta]
        H[http.py<br/>httpx + tenacity]
        BW[bronze.py<br/>BronzeWriter]
    end

    subgraph BR[Bronze · ficheros raw]
        B1["bronze/&lt;fuente&gt;/ingest_date=AAAA-MM-DD/*.xml|json"]
        BM["bronze/_manifest/&lt;fuente&gt;.jsonl"]
    end

    subgraph SV[Silver · Delta]
        V1[trafico<br/>part. fecha]
        V2[calidad_aire<br/>part. fecha]
        V3[bicimad_estado]
        V4[emt_llegadas]
    end

    subgraph GD[Gold · Delta]
        G1[trafico_zona_hora]
        G2[trafico_vs_aire]
        G3[bicimad_disponibilidad_hora]
    end

    S1 & S2 & S3 --> H --> BW --> B1 & BM
    B1 --> V1 & V2 & V3 & V4
    V1 & V2 --> G1 & G2
    V3 --> G3
```

## Capas

| Capa | Qué contiene | Formato | Reglas |
|---|---|---|---|
| **Bronze** | Respuesta HTTP tal cual | Ficheros `.xml` / `.json` | Inmutable, solo append. Particionado por fecha de ingesta **UTC**. Manifiesto con hash para linaje y dedupe |
| **Silver** | Un registro por medición, tipado | Delta, partición `fecha` (hora de Madrid) | Deduplicado por clave natural, coordenadas WGS84, nombres en `snake_case`. Reprocesar un día sobrescribe solo su partición |
| **Gold** | Métricas listas para consumir | Delta | Agregados por zona/hora, cruces entre fuentes. Lo que lee el dashboard |

## Decisiones clave

- **Particiones UTC en bronze y hora local en silver**: el día local D abarca las particiones UTC D-1 y D, así que `silver.build(D)` lee las dos y filtra. Así no se pierden datos alrededor de medianoche ni en los cambios de hora.
- **Idempotencia** con `overwrite` + `predicate` sobre la partición en Delta.
- **Parsers tolerantes**: lo que no se reconoce se conserva y lo que falta queda a `None`. Si cambia el esquema, bronze conserva el original y basta con reprocesar.
- **Separación fuente / caso de uso / capa**: `sources/` sabe de la API, `ingest.py` coordina y `bronze.py`/`silver/` saben de almacenamiento. Al migrar a Databricks solo cambia la capa de almacenamiento.

## Despliegue por fases

```mermaid
flowchart LR
    L["Fase 1-2 · Local<br/>Dagster + Polars + Delta en disco"] --> C["Fase 3 · Databricks<br/>Volumes (bronze) + PySpark + Delta en Unity Catalog<br/>Jobs vía Asset Bundles"]
```

En Databricks:
- **bronze** → un Volume de Unity Catalog (`/Volumes/pulso/bronze/...`). La ingesta Python puede escribir ahí igual que en local.
- **silver/gold** → los mismos esquemas, reescritos en PySpark o Spark SQL (buena práctica para la certificación *Data Engineer Associate*).
- **Orquestación** → Databricks Workflows definidos en `databricks/databricks.yml`.

## Gestión de errores

| Situación | Comportamiento |
|---|---|
| Timeout, error de red, 5xx o 429 | Reintento con backoff exponencial y jitter (hasta `PULSO_HTTP_MAX_RETRIES`) |
| 4xx (salvo 429) | Falla enseguida: es un error de configuración (URL o credenciales) |
| Mismo contenido que la última descarga | Se omite y se registra como duplicado |
| Fichero bronze que no se puede parsear | Se registra el error y se sigue con el resto del día |
| Token EMT caducado | (Pendiente) relogin automático ante 401 |
