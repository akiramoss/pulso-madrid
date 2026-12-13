# ADR 0004 · Tooling: Python 3.12, uv, ruff, pytest

- **Estado**: aceptada
- **Fecha**: 2026-12-13

## Decisión
- **uv** para gestionar Python, el entorno virtual y las dependencias (`pyproject.toml` + `uv.lock`).
- **ruff** como linter y formateador, **mypy** para tipos, **pre-commit** para ejecutarlos antes de cada commit.
- **pytest + respx** para tests, sin red: cada fuente tiene un fixture con su formato real.
- Layout `src/` para que los tests prueben el paquete instalado y no ficheros sueltos.

## Por qué
- uv es mucho más rápido que pip/poetry y funciona igual en Windows y Linux.
- ruff sustituye a flake8, isort y black con una sola herramienta.
- Tests sin red: la CI no depende de que la API del Ayuntamiento esté levantada.
