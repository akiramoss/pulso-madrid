"""Orquestación con Dagster: cada capa de cada fuente es un *asset*.

Arranque local (abre la UI en http://localhost:3000):

    uv sync --extra orquestacion
    uv run dagster dev

Los schedules vienen apagados por defecto: actívalos desde la UI cuando quieras que
el pipeline corra solo.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from dagster import (
    AssetExecutionContext,
    AssetSelection,
    DefaultScheduleStatus,
    Definitions,
    ScheduleDefinition,
    asset,
    define_asset_job,
)

from pulso_madrid.ingest import ingest_bicimad, ingest_calidad_aire, ingest_trafico
from pulso_madrid.logging import setup_logging
from pulso_madrid.silver import bicimad as silver_bicimad
from pulso_madrid.silver import calidad_aire as silver_aire
from pulso_madrid.silver import trafico as silver_trafico

MADRID = ZoneInfo("Europe/Madrid")

setup_logging()


def _meta(records: list) -> dict:
    return {
        "ficheros": len([r for r in records if not r.duplicate]),
        "duplicados": len([r for r in records if r.duplicate]),
        "bytes": sum(r.size_bytes for r in records),
    }


# ---------- Bronze ----------
@asset(group_name="bronze", description="XML crudo de tráfico (Informo), cada 5 min")
def bronze_trafico(context: AssetExecutionContext) -> None:
    context.add_output_metadata(_meta(ingest_trafico()))


@asset(group_name="bronze", description="JSON crudo de calidad del aire, cada 20 min")
def bronze_calidad_aire(context: AssetExecutionContext) -> None:
    context.add_output_metadata(_meta(ingest_calidad_aire()))


@asset(group_name="bronze", description="Estado de estaciones BiciMAD (requiere credenciales EMT)")
def bronze_bicimad(context: AssetExecutionContext) -> None:
    context.add_output_metadata(_meta(ingest_bicimad()))


# ---------- Silver ----------
@asset(group_name="silver", deps=[bronze_trafico], description="Tráfico limpio (Delta)")
def silver_trafico_tabla(context: AssetExecutionContext) -> None:
    filas = silver_trafico.build(datetime.now(MADRID).date())
    context.add_output_metadata({"filas": filas})


@asset(group_name="silver", deps=[bronze_calidad_aire], description="Calidad del aire (Delta)")
def silver_calidad_aire_tabla(context: AssetExecutionContext) -> None:
    filas = silver_aire.build(datetime.now(MADRID).date())
    context.add_output_metadata({"filas": filas})


@asset(group_name="silver", deps=[bronze_bicimad], description="Estado de BiciMAD (Delta)")
def silver_bicimad_tabla(context: AssetExecutionContext) -> None:
    filas = silver_bicimad.build(datetime.now(MADRID).date())
    context.add_output_metadata({"filas": filas})


# ---------- Jobs y schedules ----------
job_trafico = define_asset_job("ingesta_trafico", AssetSelection.assets(bronze_trafico))
job_aire = define_asset_job("ingesta_calidad_aire", AssetSelection.assets(bronze_calidad_aire))
job_bicimad = define_asset_job("ingesta_bicimad", AssetSelection.assets(bronze_bicimad))
job_silver = define_asset_job("silver_horario", AssetSelection.groups("silver"))

schedules = [
    ScheduleDefinition(
        job=job_trafico, cron_schedule="*/5 * * * *", default_status=DefaultScheduleStatus.STOPPED
    ),
    ScheduleDefinition(
        job=job_aire, cron_schedule="17,37,57 * * * *", default_status=DefaultScheduleStatus.STOPPED
    ),
    ScheduleDefinition(
        job=job_bicimad, cron_schedule="*/10 * * * *", default_status=DefaultScheduleStatus.STOPPED
    ),
    ScheduleDefinition(
        job=job_silver, cron_schedule="7 * * * *", default_status=DefaultScheduleStatus.STOPPED
    ),
]

defs = Definitions(
    assets=[
        bronze_trafico,
        bronze_calidad_aire,
        bronze_bicimad,
        silver_trafico_tabla,
        silver_calidad_aire_tabla,
        silver_bicimad_tabla,
    ],
    jobs=[job_trafico, job_aire, job_bicimad, job_silver],
    schedules=schedules,
)
