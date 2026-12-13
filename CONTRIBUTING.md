# Cómo trabajar en el repo

## Ramas
- `main` siempre en verde y desplegable.
- Una rama por cada feature, refactor o cambio crítico:
  - `feat/<algo>` → nueva funcionalidad (`feat/silver-bicimad`)
  - `fix/<algo>` → corrección (`fix/trafico-coma-decimal`)
  - `refactor/<algo>` → sin cambio de comportamiento
  - `docs/<algo>`, `learn/<algo>` (experimentos, p. ej. `learn/airflow`)

## Commits
[Conventional Commits](https://www.conventionalcommits.org/es/): `feat(silver): añade tabla bicimad_estado`.

## Antes de abrir un PR
```bash
make check      # lint + tipos + tests
```

## Añadir una fuente nueva (receta)
1. **Documentar** la fuente en `docs/03-fuentes-de-datos.md` (endpoint, frecuencia, auth, campos).
2. **Guardar una respuesta real** en `tests/fixtures/`.
3. Crear `src/pulso_madrid/sources/<fuente>.py` con `SOURCE`, `URL`, `EXT` y `parse()` tolerante.
4. Añadir el ingestor en `ingest.py` y registrarlo en `INGESTORS`.
5. Tests: parseo con el fixture e ingesta con `respx`.
6. Silver en `src/pulso_madrid/silver/<fuente>.py` + esquema en `docs/04-modelo-de-datos.md`.
7. Assets y schedule en `orchestration/definitions.py`.
