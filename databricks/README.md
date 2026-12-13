# Databricks (fase 3)

Aquí vivirá el **Databricks Asset Bundle** para desplegar el pipeline en Databricks Free Edition.

## Preparación
1. Crear una cuenta en Databricks Free Edition.
2. Instalar la CLI de Databricks y autenticarse:
   ```powershell
   winget install Databricks.DatabricksCLI
   databricks auth login --host https://<tu-workspace>.cloud.databricks.com
   ```
3. En Unity Catalog: catálogo `pulso`, esquemas `bronze`, `silver` y `gold`, y un Volume `pulso.bronze.raw`.

## Plan
- `notebooks/01_silver_trafico.py`: la misma lógica que `src/pulso_madrid/silver/trafico.py`, en PySpark, leyendo el Volume con Auto Loader.
- `notebooks/02_gold_trafico_vs_aire.sql`: el cruce en Spark SQL.
- Job programado definido en `databricks.yml`.

```powershell
cd databricks
databricks bundle validate
databricks bundle deploy -t dev
databricks bundle run silver_job -t dev
```
