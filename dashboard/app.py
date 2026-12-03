"""SmartCityCE — primera etapa del dashboard (PostgreSQL + MongoDB)."""
import streamlit as st
from queries import (pg_counts, pg_sensors, pg_sensor_readings, pg_sensor_daily,
                     pg_weather, mongo_count, mongo_sensors, mongo_readings,
                     mongo_sensor_stats)

st.set_page_config(page_title='SmartCityCE', page_icon='🏙️', layout='wide')
st.title('🏙️ SmartCityCE')
st.caption('Panel de consulta · PostgreSQL y MongoDB · Datos reales de las bases')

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


pg_tab, mongo_tab = st.tabs(['🐘 PostgreSQL', '🍃 MongoDB'])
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

st.divider()
st.caption('Etapa 1: interfaz de solo lectura. HDFS, Spark, mapa y análisis integrados: pendientes para la etapa 2.')
