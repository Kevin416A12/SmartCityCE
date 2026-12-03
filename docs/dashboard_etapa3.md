# SmartCityCE — Dashboard etapa 3: mejora para la rúbrica

## Propósito

Esta actualización reemplaza **solo** `dashboard/app.py` y `dashboard/queries.py`; conserva `dashboard/database.py`, `dashboard/hdfs_data.py` y `dashboard/requirements.txt` compatibles con la etapa 2.

No contiene contraseñas ni modifica las bases de datos, las colecciones o HDFS. No requiere Spark instalado para las demás pestañas.

## Instalación

1. Desde la raíz del repositorio SmartCityCE, haz una copia de seguridad de `dashboard/app.py` y `dashboard/queries.py` si los personalizaste.
2. Copia los archivos `dashboard/` del paquete encima de los existentes, conservando la estructura.
3. Ejecuta `bash scripts/start_all.sh` o `source .venv/bin/activate && python -m streamlit run dashboard/app.py` cuando los servicios estén activos.
4. Abre http://localhost:8501 y pulsa **Actualizar datos**.

No ejecutes `scripts/init_databases.sh --all` para actualizar la interfaz: ese script vuelve a ejecutar cargas y reinicia la colección de MongoDB.

## Funcionalidad

- **Resumen**: tres ámbitos respaldados por datos (energía, ambiente e inventario IoT), movimiento marcado N/D, mapa de coordenadas de `ubicacion`. El mapa indica el número real de ubicaciones; varios edificios pueden pertenecer a un mismo punto.
- **PostgreSQL**: KPIs globales, filtros por zona, categoría de sensor, sensor y rango de fechas. Promedio diario y conteo temporal; tabla de lecturas limitada; métricas meteorológicas y serie de temperatura.
- **MongoDB**: KPI documental, sensor y período UTC; promedios diarios y conteos por día; distribución por zona; tabla de las últimas 150 lecturas del filtro.
- **HDFS**: datos originales/procesados, bytes, disponibilidad, filtro por estado, vista previa limitada de los CSV.
- **Spark**: la pestaña se conserva, solo representa resultados ya producidos y almacenados en HDFS. Los resultados no se calculan ni fabrican en Streamlit.

## Validación recomendada en Ubuntu

- PostgreSQL: selecciona dos sensores y dos rangos, verifica que cambien las tablas y las series; prueba una categoría y zona sin sensores.
- MongoDB: selecciona sensor y fechas, verifica el conteo y la distribución por zona; comprueba que los datos se muestren como UTC.
- Resumen: confirma que las coordenadas de PostgreSQL existen y que el mapa represente las ubicaciones disponibles (no todos los edificios).
- HDFS: comprueba los seis archivos, el filtro de estado y la previsualización de cada CSV procesado.
- Spark: comprueba que no aparecen gráficos antes de producir sus salidas. Con Spark instalado, comprueba resultados y tablas.
- Pulsa Actualizar datos y verifica que las pestañas siguen funcionando.

## Limitaciones y fidelidad

1. **No es posible garantizar el 100 % de la rúbrica con solo el dashboard**: se exige Spark con consultas analíticas adicionales, HDFS con al menos dos nodos, comparativa tecnológica, pruebas y defensa. Esta mejora se concentra en los criterios 2 y 6.
2. **Movilidad**: actualmente no hay datos de movilidad verificados; su KPI aparece como N/D. No se fabrica.
3. **Mapa**: proviene de `ubicacion.latitud`/`longitud` y solo representa coordenadas que realmente existen. No presupone múltiples localizaciones.
4. **Promedios**: los KPIs de valor medio son promedios de promedios diarios, no promedio ponderado por observación. Los valores de los sensores no se suman como consumo kWh porque no se ha establecido esa interpretación.
5. **Series Mongo**: solo incluye documentos con `medicion.valor` numérico; agrupa por fecha UTC. `mediciones` de esa serie cuenta esos documentos numéricos, mientras el KPI global cuenta todos los documentos.
6. **Rendimiento**: se impone un máximo de 367 días seleccionados; Mongo utiliza agregaciones en servidor y las tablas de detalle se limitan a 150 filas. Se recomienda mantener índices Mongo por sensor/fecha y revisar tiempos de consulta en el equipo real.
7. **Compatibilidad**: se probó la compilación sintáctica de Python, no el acceso a tus servidores reales. Verifica la aplicación en Ubuntu; Streamlit y dependencias deben instalarse en `.venv`.

## Rúbrica que atiende

- Criterio 2: se fortalece la consulta de tecnologías disponibles, KPIs diferenciados, filtros, tablas y mapa sujeto a los datos.
- Criterio 6: navegación, visualización de resultados, filtros y actualización.
- Spark pendiente y movilidad no respaldada siguen pendientes: no se debe declarar cumplimiento completo antes de comprobarlos.
