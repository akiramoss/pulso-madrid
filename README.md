# Pulso de Madrid 🏙️

Plataforma de **ingesta y procesamiento de datos abiertos de Madrid**: tráfico, calidad del aire, BiciMAD y autobuses EMT. Está pensada como proyecto de aprendizaje y portfolio de *data engineering*, con arquitectura **medallion** (bronze → silver → gold), **Delta Lake** y migración final a **Databricks**.

> Preguntas que queremos responder:
> - ¿Sube el NO₂ en una zona cuando hay atasco cerca?
> - ¿Qué estaciones de BiciMAD se vacían en hora punta y cuáles se llenan?
> - ¿Cuánto se retrasan los autobuses cuando hay tráfico denso en su recorrido?

---

## Arquitectura

```mermaid
flowchart LR
    subgraph Fuentes
        T[Tráfico<br/>Informo XML · 5 min]
        A[Calidad del aire<br/>JSON · 20 min]
        B[BiciMAD<br/>API EMT]
        E[Autobuses EMT<br/>API EMT]
    end
    subgraph Ingesta["Ingesta (Python + httpx)"]
        I[ingestores<br/>reintentos · dedupe · manifiesto]
    end
    subgraph Lake["Data lake (local → Databricks)"]
        BR[(Bronze<br/>raw, inmutable)]
        SI[(Silver<br/>Delta, tipado)]
        GO[(Gold<br/>métricas)]
    end
    O[Dagster<br/>schedules · linaje]
    D[Dashboard<br/>repo aparte]

    T & A & B & E --> I --> BR --> SI --> GO --> D
    O -. orquesta .-> I
    O -. orquesta .-> SI
```

Más detalle en [`docs/02-arquitectura.md`](docs/02-arquitectura.md).

## Stack

| Capa | Herramienta | Por qué |
|---|---|---|
| Lenguaje y entorno | Python 3.12 + [uv](https://docs.astral.sh/uv/) | Rápido y reproducible (`uv.lock`), funciona igual en Windows y Linux |
| Ingesta HTTP | httpx + tenacity | Cliente moderno con reintentos y backoff exponencial |
| Parseo XML | defusedxml | Parseo seguro de XML que viene de fuera |
| Configuración | pydantic-settings + `.env` | Validación tipada; los secretos nunca van al repo |
| Logs | structlog | Logs estructurados, en JSON para producción |
| Transformación local | Polars | DataFrames muy rápidos, sin Java |
| Formato de tablas | Delta Lake (`deltalake`) | El mismo formato que usa Databricks |
| Geodatos | pyproj | Pasa de UTM (EPSG:25830) a lat/lon |
| Orquestación | Dagster | Assets = capas medallion, UI local, schedules |
| Calidad | pytest + respx, ruff, mypy, pre-commit | Tests sin red, lint y tipos |
| CI | GitHub Actions | Lint y tests en cada push o PR |
| Cloud (fase 3) | Databricks Free Edition + Asset Bundles + PySpark | El objetivo de carrera |

Las decisiones están razonadas en [`docs/adr/`](docs/adr/).

## Puesta en marcha (Windows / PowerShell)

```powershell
# 1. Instalar uv (una vez)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# 2. Clonar e instalar
cd C:\Proyectos\Personales
git clone https://github.com/akiramoss/pulso-madrid.git
cd pulso-madrid
uv sync --extra orquestacion
uv run pre-commit install

# 3. Configuración
copy .env.example .env      # y rellena las credenciales EMT cuando las tengas

# 4. Comprobar que todo va
uv run pytest
uv run pulso fuentes
```

En Linux/macOS los pasos son los mismos (`cp` en lugar de `copy`). También hay un `Makefile` con atajos (`make test`, `make lint`, `make dagster`).

## Uso

```powershell
# Ingesta manual a bronze
uv run pulso ingest trafico
uv run pulso ingest calidad_aire
uv run pulso ingest bicimad          # requiere credenciales EMT

# Bronze -> silver (tabla Delta particionada por fecha)
uv run pulso silver trafico                    # hoy
uv run pulso silver calidad_aire --fecha 2026-12-13

# Orquestación con UI en http://localhost:3000
uv run dagster dev
```

Explorar los datos de silver:

```python
import polars as pl

df = pl.read_delta("data/silver/trafico")
df.filter(pl.col("nivel_servicio") >= 2).group_by("descripcion").len().sort("len", descending=True)
```

## Estructura del repo

```
pulso-madrid/
├── src/pulso_madrid/
│   ├── config.py            # Settings (.env)
│   ├── http.py              # cliente HTTP con reintentos
│   ├── bronze.py            # escritura raw + manifiesto + dedupe
│   ├── ingest.py            # casos de uso de ingesta por fuente
│   ├── sources/             # una fuente = URL + parser tolerante
│   │   ├── trafico.py
│   │   ├── calidad_aire.py
│   │   └── emt.py           # BiciMAD + autobuses (MobilityLabs)
│   ├── silver/              # bronze -> Delta tipado y deduplicado
│   ├── gold/                # (fase 2) métricas cruzadas
│   ├── orchestration/       # Dagster: assets, jobs, schedules
│   └── cli.py               # comando `pulso`
├── tests/                   # tests sin red (fixtures + respx)
├── docs/                    # requisitos, arquitectura, fuentes, modelo, ADRs, roadmap
├── databricks/              # (fase 3) Asset Bundle
├── data/                    # data lake local (ignorado por git)
└── .github/workflows/ci.yml
```

## Flujo de trabajo

- Una **rama por feature, refactor o cambio crítico**: `feat/silver-bicimad`, `refactor/http-client`, `fix/trafico-esquema`.
- Commits con [Conventional Commits](https://www.conventionalcommits.org/es/): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`.
- PR a `main` con la CI en verde. Más detalle en [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Roadmap

Ver [`docs/05-roadmap.md`](docs/05-roadmap.md). En resumen:
**Fase 0** setup ✅ → **Fase 1** bronze + silver de tráfico y aire → **Fase 2** EMT/BiciMAD + gold → **Fase 3** Databricks → **Fase 4** dashboard (repo aparte) y modelo predictivo.

## Fuentes y licencia de los datos

Datos del [Portal de Datos Abiertos del Ayuntamiento de Madrid](https://datos.madrid.es) y de [EMT MobilityLabs](https://mobilitylabs.emtmadrid.es). Al reutilizarlos hay que citar la fuente. El código del repo es MIT.
