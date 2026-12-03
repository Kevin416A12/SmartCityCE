# SmartCityCE — instalación del dashboard y encendido de servicios

Esta guía distingue entre **instalación/configuración inicial** y **arranque habitual**. No borra ni recarga datos.

## Preparación inicial (una sola vez por equipo)

Instalar PostgreSQL y configurar la base siguiendo `guia_instalacion.md`; instalar Docker/Compose y Hadoop siguiendo las guías existentes. La instalación inicial de Hadoop incluye configuración e inicialización **solo en instalaciones nuevas**; no volver a formatear un NameNode ya utilizado.

Desde la raíz del repositorio, verifica que `dashboard/` contenga `app.py`, `database.py`, `queries.py` y `requirements.txt`. Luego:

```bash
cp -n .env.example .env    # solo si todavía no existe
nano .env                  # introducir las contraseñas reales
bash scripts/install_dashboard.sh
```

El instalador crea `.venv` si hace falta e instala tanto `requirements.txt` como `dashboard/requirements.txt`. No inicia ni modifica las bases de datos. Nunca subir `.env` al repositorio.

Para una instalación **desde cero** (bases sin tablas ni datos), consultar `scripts/init_databases.sh` y `guia_instalacion.md`. **No ejecutar `scripts/init_databases.sh --all` como rutina de inicio:** recrea el esquema y utiliza `--reiniciar` para MongoDB, con riesgo de borrar las lecturas actuales.

## Uso diario (un solo comando)

```bash
bash scripts/start_all.sh
```

El script:
1. Comprueba `.env`, `.venv` y dependencias de sistema.
2. Enciende PostgreSQL si está detenido y valida la conexión con el usuario configurado.
3. Inicia Docker si hace falta, levanta el servicio MongoDB existente y valida la autenticación.
4. Comprueba HDFS; si está detenido, llama al `Hadoop/scripts/start_hadoop.sh` existente.
5. Inicia Streamlit en `http://localhost:8501`.

Es posible que `sudo` solicite la contraseña del usuario Linux para arrancar servicios. El comando **no modifica datos** ni ejecuta ETL, no crea tablas, no elimina contenedores/volúmenes y no formatea HDFS.

**Detener:** Ctrl+C detiene Streamlit, pero los servicios de bases de datos y HDFS permanecen encendidos. Si necesitas detener HDFS: `bash Hadoop/scripts/stop_hadoop.sh`. MongoDB: `docker compose stop mongodb`. Estos comandos son independientes del arranque habitual.

## Diagnóstico

```bash
sudo systemctl status postgresql
docker compose ps
hdfs dfsadmin -report
.venv/bin/python -m pip show streamlit psycopg2-binary pymongo
```

La etapa actual del dashboard consulta PostgreSQL y MongoDB. HDFS se inicia para preparar la futura integración, pero todavía no alimenta gráficos del dashboard; Spark no se inicia porque la integración está pendiente.
