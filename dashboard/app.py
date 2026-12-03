"""SmartCityCE — primera etapa del dashboard (PostgreSQL + MongoDB)."""
import streamlit as st
from queries import (pg_counts, pg_sensors, pg_sensor_readings, pg_sensor_daily,
                     pg_weather, mongo_count, mongo_sensors, mongo_readings,
                     mongo_sensor_stats)
from hdfs_data import hdfs_size, hdfs_files, hdfs_preview, spark_result, SPARK_RESULTS

st.set_page_config(page_title='SmartCityCE', page_icon='🏙️', layout='wide')
st.title('🏙️ SmartCityCE')
st.caption('Panel de consulta · PostgreSQL, MongoDB, HDFS y resultados de Spark')

if st.button('🔄 Actualizar datos'):
    st.cache_data.clear()
    st.rerun()


@st.cache_data(ttl=120, show_spinner=False)
def counts():
    return pg_counts()


@st.cache_data(ttl=120, show_spinner=False)
def sensors():
    return pg_sensors()


@st.cache_data(ttl=120, show_spinner=False)
def pg_daily(sensor_id):
    return pg_sensor_daily(sensor_id)


@st.cache_data(ttl=120, show_spinner=False)
def weather():
    return pg_weather()


@st.cache_data(ttl=120, show_spinner=False)
def mcount():
    return mongo_count()


@st.cache_data(ttl=120, show_spinner=False)
def msensors():
    return mongo_sensors()


pg_tab, mongo_tab, hdfs_tab, spark_tab = st.tabs(
    ['🐘 PostgreSQL', '🍃 MongoDB', '🗄️ Hadoop HDFS', '📈 Spark'])
with pg_tab:
    try:
        total = counts()
        cols = st.columns(4)
        for col, (label, key) in zip(cols, [('Edificios', 'edificios'), ('Sensores', 'sensores'),
                                           ('Lecturas eléctricas', 'lecturas'), ('Registros de clima', 'clima')]):
            col.metric(label, f"{int(total[key]):,}")

        items = sensors()
        st.subheader('Sensores y ubicaciones')
        st.dataframe(items, hide_index=True, use_container_width=True)
        if not items.empty:
            selected_name = st.selectbox('Selecciona un sensor (PostgreSQL)', items['nombre'].tolist())
            sensor_id = int(items.loc[items['nombre'] == selected_name, 'id_sensor'].iloc[0])
            st.subheader('Promedio diario · últimos 30 días disponibles')
            by_day = pg_daily(sensor_id)
            if by_day.empty:
                st.info('Este sensor no tiene lecturas registradas.')
            else:
                st.line_chart(by_day.set_index('dia')['promedio'])
                st.caption('Valores en la unidad registrada en PostgreSQL. Promedio, no consumo acumulado.')
            st.subheader('Últimas lecturas del sensor')
            st.dataframe(pg_sensor_readings(sensor_id), hide_index=True, use_container_width=True)
        st.subheader('Temperatura histórica · últimos 30 días disponibles')
        w = weather()
        if w.empty:
            st.info('No hay registros meteorológicos en PostgreSQL.')
        else:
            st.line_chart(w.set_index('dia')['temperatura_media_c'])
            st.caption('Temperatura promedio diaria (°C), calculada sobre los registros disponibles.')
    except Exception as error:
        st.error('No fue posible consultar PostgreSQL. Comprueba el servicio, .env y las tablas.')
        st.caption(f'Detalle técnico: {error}')

with mongo_tab:
    try:
        st.metric('Documentos en lecturas', f'{mcount():,}')
        names = msensors()
        if not names:
            st.info('La colección lecturas está vacía o no contiene identificadores de sensores.')
        else:
            chosen = st.selectbox('Selecciona un sensor (MongoDB)', names)
            stats = mongo_sensor_stats(chosen)
            if stats:
                cols = st.columns(4)
                for col, (label, key) in zip(cols, [('Documentos', 'cantidad'), ('Promedio', 'promedio'),
                                                   ('Mínimo', 'minimo'), ('Máximo', 'maximo')]):
                    val = stats.get(key)
                    col.metric(label, f'{val:,.2f}' if isinstance(val, (float, int)) and key != 'cantidad'
                               else (f'{val:,}' if val is not None else '—'))
            st.subheader('Últimas 100 mediciones del sensor')
            df = mongo_readings(chosen)
            if df.empty:
                st.info('No existen mediciones para el sensor seleccionado.')
            else:
                st.dataframe(df, hide_index=True, use_container_width=True)
                st.caption('MongoDB almacena las fechas como UTC. Esta tabla muestra el dato del documento.')
    except Exception as error:
        st.error('No fue posible consultar MongoDB. Comprueba Docker, .env y la colección lecturas.')
        st.caption(f'Detalle técnico: {error}')


with hdfs_tab:
    st.subheader('Archivos almacenados en Hadoop HDFS')
    st.caption('Se consultan los tamaños y la disponibilidad directamente desde HDFS.')
    try:
        logical_bytes, disk_bytes = hdfs_size()
        a, b = st.columns(2)
        a.metric('Tamaño lógico HDFS', f'{logical_bytes / (1024**2):,.2f} MiB')
        b.metric('Espacio usado (replicación)', f'{disk_bytes / (1024**2):,.2f} MiB')
        st.caption('El tamaño lógico incluye originales y procesados; no equivale a volumen de observaciones únicas.')
        found = hdfs_files()
        st.dataframe(found, hide_index=True, use_container_width=True)
        choice = st.selectbox('Previsualizar CSV procesado en HDFS',
                              ['Edificios procesados', 'Electricidad procesada', 'Clima procesado'])
        if st.button('Ver primeras filas de HDFS'):
            try:
                st.dataframe(hdfs_preview(choice), hide_index=True, use_container_width=True)
            except Exception as error:
                st.warning(f'No se pudo previsualizar el archivo: {error}')
    except Exception as error:
        st.error('No fue posible consultar HDFS. Comprueba que Hadoop esté iniciado y accesible.')
        st.caption(f'Detalle técnico: {error}')

with spark_tab:
    st.subheader('Resultados de Apache Spark')
    st.caption('Los gráficos usan únicamente CSV generados por Spark y almacenados en HDFS.')
    available = 0
    for title, (_directory, x_col, y_col) in SPARK_RESULTS.items():
        try:
            data = spark_result(title)
            if data is None:
                st.info(f'{title}: aún no hay resultados de Spark en HDFS.')
                continue
            if data.empty or not {x_col, y_col}.issubset(data.columns):
                st.warning(f'{title}: salida vacía o columnas no reconocidas.')
                continue
            available += 1
            st.markdown(f'**{title}**')
            if title == 'Mediciones por sensor':
                view = data.sort_values(y_col, ascending=False).head(15)
                st.bar_chart(view.set_index(x_col)[y_col])
            else:
                st.line_chart(data.sort_values(x_col).set_index(x_col)[y_col])
            with st.expander(f'Ver tabla: {title}'):
                st.dataframe(data.head(1000), hide_index=True, use_container_width=True)
        except Exception as error:
            st.warning(f'{title}: no se pudo leer la salida de HDFS: {error}')
    if available == 0:
        st.markdown('Para generar resultados reales, instala/configura Spark y ejecuta:  \n'
                    '`spark-submit Spark/scripts/generar_resultados.py`')

st.divider()
st.caption('Etapa 2: consultas de solo lectura. Spark muestra resultados calculados y guardados en HDFS; no genera datos ficticios.')
