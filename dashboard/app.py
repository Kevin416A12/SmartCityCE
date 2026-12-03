"""SmartCityCE — interfaz analítica: PostgreSQL, MongoDB, HDFS, Spark.

Esta aplicación solo lee datos existentes. No presenta indicadores no respaldados
por los datasets: movilidad/eventos se señalan como no disponibles.
"""
from datetime import timedelta

import pandas as pd
import streamlit as st

from queries import (
    pg_counts, pg_sensors, pg_bounds, pg_sensor_series, pg_sensor_readings,
    pg_weather_bounds, pg_weather_series, pg_temperature_readings, pg_locations,
    mongo_count, mongo_sensors, mongo_bounds, mongo_series,
    mongo_readings, mongo_zones_for_sensor,
)
from hdfs_data import hdfs_size, hdfs_files, hdfs_preview, spark_result, SPARK_RESULTS

st.set_page_config(page_title='SmartCityCE | Analítica urbana', page_icon='🏙️', layout='wide')
st.markdown('''<style>
.block-container {padding-top:1.5rem; max-width:1460px;}
[data-testid="stMetric"] {background:#16213222; border:1px solid #80808033;
  border-radius:12px; padding:14px 16px;}
div[data-testid="stDataFrame"] {border-radius:10px;}
</style>''', unsafe_allow_html=True)


def fmt(value, decimals=0):
    if value is None or pd.isna(value):
        return '—'
    return f'{float(value):,.{decimals}f}'


def cached(ttl=120):
    return st.cache_data(ttl=ttl, show_spinner=False)


@cached(120)
def get_counts(): return pg_counts()


@cached(300)
def get_sensors(): return pg_sensors()


@cached(120)
def get_temperature_readings(begin, end): return pg_temperature_readings(begin, end)


@cached(300)
def get_locs(): return pg_locations()


@cached(300)
def get_pg_bounds(sensor_id): return pg_bounds(sensor_id)


@cached(120)
def get_pg_series(sensor_id, begin, end): return pg_sensor_series(sensor_id, begin, end)


@cached(120)
def get_pg_readings(sensor_id, begin, end): return pg_sensor_readings(sensor_id, begin, end)


@cached(300)
def get_weather_bounds(): return pg_weather_bounds()


@cached(120)
def get_weather(begin, end): return pg_weather_series(begin, end)


@cached(120)
def get_mcount(): return mongo_count()


@cached(300)
def get_msensors(): return mongo_sensors()


@cached(300)
def get_mbounds(sensor): return mongo_bounds(sensor)


@cached(120)
def get_mseries(sensor, begin, end): return mongo_series(sensor, begin, end)


@cached(120)
def get_mreadings(sensor, begin, end): return mongo_readings(sensor, begin, end)


@cached(120)
def get_mzones(sensor, begin, end): return mongo_zones_for_sensor(sensor, begin, end)


@cached(120)
def get_hdfs_info(): return hdfs_size(), hdfs_files()


@cached(120)
def get_spark(name): return spark_result(name)


def date_filter(label, first, last, key):
    """Rango de fechas visible, acotado a las fechas reales de la fuente."""
    if first is None or last is None or pd.isna(first) or pd.isna(last):
        st.info(f'{label}: no existen fechas disponibles para filtrar.')
        return None
    first = pd.Timestamp(first).date()
    last = pd.Timestamp(last).date()
    if first > last:
        st.warning('Los límites del período no son válidos.')
        return None
    default = max(first, last - timedelta(days=29))
    st.caption(f'Datos disponibles: {first.isoformat()} al {last.isoformat()}')
    selected = st.date_input(label, value=(default, last),
                             min_value=first, max_value=last,
                             key=key, format='DD/MM/YYYY')
    if not isinstance(selected, (tuple, list)) or len(selected) != 2:
        st.info('Selecciona una fecha inicial y una final.')
        return None
    a, b = selected
    if a > b:
        st.warning('La fecha inicial no puede ser posterior a la final.')
        return None
    if (b - a).days > 366:
        st.warning('Selecciona hasta 367 días por consulta para mantener la interfaz ágil.')
        return None
    return a, b


def line(df, x, y, title):
    if df.empty or x not in df or y not in df:
        st.info(f'Sin resultados para {title.lower()} en el período seleccionado.')
    else:
        chart = df[[x, y]].copy()
        chart[x] = pd.to_datetime(chart[x], errors='coerce')
        chart = chart.dropna(subset=[x, y])
        if chart.empty:
            st.info('No hay puntos válidos para graficar.')
        else:
            st.line_chart(chart.set_index(x)[y], use_container_width=True)


st.title('🏙️ SmartCityCE | Analítica urbana')
st.caption('Exploración de datos reales · PostgreSQL · MongoDB · Hadoop HDFS · Apache Spark')
header_a, header_b = st.columns([4, 1])
with header_a:
    st.caption('Los filtros consultan los datos en su origen. Las tablas muestran muestras limitadas, no el histórico completo.')
with header_b:
    if st.button('🔄 Actualizar datos', use_container_width=True):
        st.cache_data.clear()
        st.rerun()

resumen, pg_tab, mongo_tab, hdfs_tab, spark_tab = st.tabs([
    '📊 Resumen', '🐘 PostgreSQL', '🍃 MongoDB', '🗄️ Hadoop HDFS', '📈 Spark'
])

with resumen:
    st.subheader('Estado de los indicadores urbanos')
    st.caption('Los indicadores se muestran únicamente donde hay datos disponibles y verificables.')
    c1, c2, c3, c4 = st.columns(4)
    try:
        c = get_counts()
        c1.metric('Energía · mediciones SQL', fmt(c['lecturas']))
        c2.metric('IoT · sensores SQL', fmt(c['sensores']))
        c3.metric('Ambiente · registros clima', fmt(c['clima']))
    except Exception as exc:
        st.warning(f'PostgreSQL no disponible para los KPIs: {exc}')
    c4.metric('Movilidad · eventos', 'N/D', help='No hay fuente de movilidad verificada en la carga actual.')
    st.info('**Cobertura de datos:** energía, ambiente e inventario de sensores. '
            'No se reportan eventos de movilidad ni zonas adicionales sin una fuente real.')
    st.subheader('Cobertura territorial disponible')
    try:
        points = get_locs()
        if points.empty:
            st.info('No se encontraron coordenadas geográficas válidas en PostgreSQL.')
        else:
            points = points.dropna(subset=['lat', 'lon'])
            st.map(points[['lat', 'lon']], size=100)
            st.dataframe(points, hide_index=True, use_container_width=True)
            st.caption(f'{len(points)} ubicaciones con coordenadas válidas; '
                       'cada marcador representa una ubicación registrada, no cada edificio.')
            if len(points[['lat', 'lon']].drop_duplicates()) < len(points):
                st.caption('Varias ubicaciones comparten coordenadas; pueden superponerse en el mapa.')
    except Exception as exc:
        st.warning(f'No fue posible cargar el mapa: {exc}')

with pg_tab:
    st.subheader('PostgreSQL · indicadores y consultas temporales')
    try:
        c = get_counts()
        slots = st.columns(4)
        for slot, label, field in zip(slots,
                                      ['Edificios', 'Sensores', 'Mediciones eléctricas', 'Registros de clima'],
                                      ['edificios', 'sensores', 'lecturas', 'clima']):
            slot.metric(label, fmt(c[field]))

        st.subheader('Sensores y mediciones · electricidad y temperatura')
        tipo_medicion = st.radio(
            'Tipo de medición', ['⚡ Electricidad · sensores IoT', '🌡️ Temperatura · estación meteorológica'],
            horizontal=True, key='pg_tipo_medicion')
        if tipo_medicion.startswith('⚡'):
            all_sensors = get_sensors()
            if all_sensors.empty:
                st.info('No hay sensores registrados.')
            else:
                a, b, ccol = st.columns([1, 1, 2])
                zones = sorted(str(v) for v in all_sensors['nombre_zona'].dropna().unique())
                categories = sorted(str(v) for v in all_sensors['categoria'].dropna().unique())
                zone = a.selectbox('Zona', ['Todas'] + zones, key='pg_zone')
                category = b.selectbox('Categoría IoT', ['Todas'] + categories, key='pg_cat')
                filtered = all_sensors
                if zone != 'Todas': filtered = filtered[filtered['nombre_zona'] == zone]
                if category != 'Todas': filtered = filtered[filtered['categoria'] == category]
                st.caption(f'Sensores que coinciden con los filtros: {len(filtered):,}')
                if filtered.empty:
                    st.info('No hay sensores para esta combinación de filtros.')
                else:
                    choices = {f"{row.nombre} · {row.id_sensor}": int(row.id_sensor)
                               for row in filtered.itertuples()}
                    chosen = ccol.selectbox('Sensor', list(choices), key='pg_sensor')
                    sensor_id = choices[chosen]
                    period = date_filter('Período de mediciones', *get_pg_bounds(sensor_id), key=f'pg_dates_{sensor_id}')
                    if period:
                        data = get_pg_series(sensor_id, *period)
                        if data.empty:
                            st.info('Este sensor no tiene mediciones en el período.')
                        else:
                            k1, k2, k3 = st.columns(3)
                            k1.metric('Mediciones en el período', fmt(data['mediciones'].sum()))
                            k2.metric('Promedio de promedios diarios', fmt(data['promedio'].mean(), 2))
                            k3.metric('Días con registros', fmt(len(data)))
                            st.caption('El promedio mostrado resume los promedios diarios; no equivale a energía acumulada.')
                            line(data, 'dia', 'promedio', 'Promedio diario')
                            with st.expander('Mediciones por día y tabla de detalle', expanded=False):
                                st.bar_chart(data.set_index('dia')['mediciones'])
                                st.dataframe(data, hide_index=True, use_container_width=True)
                        st.markdown('**Lecturas individuales (máximo 150)**')
                        st.dataframe(get_pg_readings(sensor_id, *period), hide_index=True,
                                     use_container_width=True)
            with st.expander('Inventario de sensores y ubicaciones'):
                st.dataframe(all_sensors, hide_index=True, use_container_width=True)
        else:
            st.info('La temperatura proviene de **Open-Meteo**, almacenada en '
                    '`registro_meteorologico`. Se muestra junto a los sensores para explorar '
                    'mediciones, pero no se registra como un dispositivo IoT físico.')
            wp = date_filter('Período de temperatura', *get_weather_bounds(), key='pg_temperature_dates')
            if wp:
                weather = get_weather(*wp)
                if weather.empty or weather['temperatura_media_c'].notna().sum() == 0:
                    st.info('No hay mediciones de temperatura para el período seleccionado.')
                else:
                    detail = get_temperature_readings(*wp)
                    k1, k2, k3 = st.columns(3)
                    k1.metric('Temperatura media del período',
                              fmt(weather['temperatura_media_c'].mean(), 2) + ' °C',
                              help='Promedio de los promedios diarios del período seleccionado.')
                    k2.metric('Días con mediciones', fmt(weather['temperatura_media_c'].count()))
                    k3.metric('Últimas mediciones mostradas', fmt(len(detail)))
                    st.markdown('**Evolución diaria de temperatura (°C)**')
                    line(weather, 'dia', 'temperatura_media_c', 'Temperatura ambiental')
                    with st.expander('Clima diario · temperatura, humedad y precipitación'):
                        st.dataframe(weather, hide_index=True, use_container_width=True)
                    st.markdown('**Mediciones individuales de temperatura (máximo 150)**')
                    st.dataframe(detail, hide_index=True, use_container_width=True)
                    st.caption('Las mediciones son registros históricos meteorológicos, '
                               'no sensores eléctricos ni dispositivos de temperatura instalados en edificios.')
    except Exception as exc:
        st.error('No fue posible consultar PostgreSQL. Comprueba servicio, credenciales y esquema.')
        st.caption(f'Detalle técnico: {exc}')

with mongo_tab:
    st.subheader('MongoDB · mediciones de sensores')
    try:
        st.metric('Documentos totales en lecturas', fmt(get_mcount()))
        sensor_names = get_msensors()
        if not sensor_names:
            st.info('No hay identificadores de sensores en la colección.')
        else:
            chosen = st.selectbox('Sensor MongoDB', sensor_names, key='mongo_sensor')
            period = date_filter('Período UTC', *get_mbounds(chosen), key=f'mongo_dates_{chosen}')
            if period:
                series = get_mseries(chosen, *period)
                if series.empty:
                    st.info('No hay mediciones numéricas para el sensor en el intervalo.')
                else:
                    a, b, c, d = st.columns(4)
                    a.metric('Mediciones', fmt(series['mediciones'].sum()))
                    b.metric('Promedio diario (media)', fmt(series['promedio'].mean(), 2))
                    c.metric('Valor mínimo', fmt(series['minimo'].min(), 2))
                    d.metric('Valor máximo', fmt(series['maximo'].max(), 2))
                    line(series, 'dia', 'promedio', 'Tendencia diaria')
                    with st.expander('Cantidad de mediciones diarias'):
                        st.bar_chart(series.set_index('dia')['mediciones'])
                        st.dataframe(series, hide_index=True, use_container_width=True)
                    st.caption('Los promedios diarios pueden tener cantidades distintas de registros; '
                               'no representan necesariamente un promedio ponderado global.')
                st.subheader('Distribución de documentos por zona')
                zone_data = get_mzones(chosen, *period)
                if not zone_data.empty:
                    st.bar_chart(zone_data.set_index('zona')['mediciones'])
                    st.dataframe(zone_data, hide_index=True, use_container_width=True)
                else:
                    st.info('No hay zonas registradas para el período.')
                st.subheader('Tabla de detalle · últimas 150 mediciones del filtro')
                st.dataframe(get_mreadings(chosen, *period), hide_index=True,
                             use_container_width=True)
                st.caption('Fechas interpretadas como UTC; resultados limitados a 150 filas.')
    except Exception as exc:
        st.error('No fue posible consultar MongoDB. Comprueba Docker, .env y los índices.')
        st.caption(f'Detalle técnico: {exc}')

with hdfs_tab:
    st.subheader('Hadoop HDFS · explorador de almacenamiento')
    st.caption('Estado obtenido mediante comandos HDFS de solo lectura.')
    try:
        (logical, used), files = get_hdfs_info()
        a, b, c = st.columns(3)
        a.metric('Tamaño lógico', f'{logical / 1024**2:,.2f} MiB')
        b.metric('Espacio replicado', f'{used / 1024**2:,.2f} MiB')
        c.metric('Archivos disponibles', f"{int((files['estado'] == 'Disponible').sum())}/{len(files)}")
        st.caption('Incluye archivos originales y procesados; no son observaciones únicas.')
        available = st.selectbox('Estado del archivo', ['Todos', 'Disponible', 'No disponible'], key='hdfs_state')
        shown = files if available == 'Todos' else files[files['estado'] == available]
        st.dataframe(shown, hide_index=True, use_container_width=True)
        st.divider()
        choice = st.selectbox('CSV procesado para inspeccionar',
                              ['Edificios procesados', 'Electricidad procesada', 'Clima procesado'])
        if st.button('Ver primeras filas de HDFS'):
            try:
                st.dataframe(hdfs_preview(choice), hide_index=True, use_container_width=True)
            except Exception as exc:
                st.warning(f'No se pudo previsualizar el archivo: {exc}')
        st.caption('La previsualización es limitada: no se transfiere el CSV completo.')
    except Exception as exc:
        st.error('HDFS no responde. Verifica Hadoop y PATH.')
        st.caption(f'Detalle técnico: {exc}')

with spark_tab:
    st.subheader('Apache Spark · resultados analíticos verificados')
    st.caption('Solo se muestran resultados que existan físicamente en HDFS.')
    found = 0
    for name, (_folder, x, y) in SPARK_RESULTS.items():
        try:
            df = get_spark(name)
            if df is None:
                st.info(f'Pendiente: {name}. No hay salida de Spark en HDFS.')
                continue
            if df.empty or not {x, y}.issubset(df.columns):
                st.warning(f'{name}: salida vacía o formato distinto al esperado.')
                continue
            found += 1
            st.markdown(f'**{name}**')
            if name == 'Mediciones por sensor':
                maximum = min(30, len(df))
                n = st.slider('Cantidad de sensores en el ranking', 5, max(5, maximum),
                              min(15, max(5, maximum)), key='spark_top') if maximum >= 5 else maximum
                st.bar_chart(df.sort_values(y, ascending=False).head(n).set_index(x)[y])
            else:
                d = df.copy()
                d[x] = pd.to_datetime(d[x], errors='coerce')
                d = d.dropna(subset=[x]).sort_values(x)
                if not d.empty:
                    st.line_chart(d.set_index(x)[y])
            with st.expander(f'Detalle de {name}'):
                st.dataframe(df.head(1000), hide_index=True, use_container_width=True)
        except Exception as exc:
            st.warning(f'{name}: no se pudo recuperar desde HDFS: {exc}')
    if found == 0:
        st.warning('Spark aún no tiene resultados verificados. Esta pestaña no muestra datos simulados.')
        st.code("spark-submit --master 'local[*]' Spark/scripts/generar_resultados.py", language='bash')

st.divider()
st.caption('SmartCityCE · datos reales · interfaz de solo lectura · caché de hasta 120–300 s · '
           'los resultados corresponden exclusivamente a las fuentes disponibles.')
