# SmartCityCE — temperaturas en el apartado Sensores

## Objetivo

En **PostgreSQL → Sensores y mediciones** se puede alternar entre:

- **Electricidad · sensores IoT**: conserva los sensores de `sensor` y sus lecturas de `lectura_sql`, con los filtros existentes.
- **Temperatura · estación meteorológica**: consulta datos de temperatura reales de `registro_meteorologico` (Open-Meteo), con filtro de período, gráfica diaria y una tabla de las últimas 150 mediciones. Se incluyen humedad y precipitación en el detalle si hay valores registrados.

No se insertan registros artificiales en `sensor`: los datos meteorológicos no demuestran que exista un sensor físico de temperatura en cada edificio. No se requiere migración ni recarga.

## Instalación

Copiar `dashboard/app.py` y `dashboard/queries.py` en la carpeta correspondiente del proyecto. Reiniciar con `bash scripts/start_all.sh`, o reiniciar Streamlit si está abierto, y pulsar **Actualizar datos**.

## Verificación

1. Entrar a PostgreSQL y comprobar que el selector **Tipo de medición** muestra Electricidad y Temperatura.
2. Comprobar que Electricidad conserva sus filtros y lecturas.
3. Elegir Temperatura y comprobar fechas reales, gráfico diario y tabla de lecturas. Si los datos están vacíos, consultar la carga de `registro_meteorologico`.
4. Comprobar que las pestañas de MongoDB, HDFS y Spark siguen visibles.

**Advertencia:** no se ha probado con el PostgreSQL local del usuario, solo compilación sintáctica. La media de temperatura del KPI es la media de los promedios diarios, no una media ponderada por el número de registros.
