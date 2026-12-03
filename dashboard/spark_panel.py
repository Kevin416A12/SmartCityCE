"""Panel Spark autónomo. Lee solo CSV agregados producidos por generar_resultados.py."""
import os
import re
import subprocess
from io import StringIO

import pandas as pd
import streamlit as st

ROOT = os.getenv('SMARTCITYCE_HDFS_ROOT', '/smartcityce').rstrip('/')
OUTPUTS = {
    'resumen': ('resumen',),
    'ranking': ('conteo_sensores',),
    'diario': ('mediciones_diarias',),
    'clima': ('temperatura_diaria',),
    'mensual': ('tendencia_mensual',),
    'sitios': ('actividad_sitio',),
    'categorias': ('categorias',),
    'anual': ('comparacion_anual',),
    'correlacion': ('correlacion_edificio',),
    'anomalias': ('anomalias_edificio',),
}


def _hdfs(*args, timeout=45):
    try:
        result = subprocess.run(['hdfs', 'dfs', *args], capture_output=True, text=True,
                                timeout=timeout, check=False)
    except FileNotFoundError as e:
        raise RuntimeError('No se encontró hdfs en PATH. Usa scripts/start_all.sh.') from e
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[:400])
    return result.stdout


@st.cache_data(ttl=120, show_spinner=False)
def read_result(key):
    folder = OUTPUTS[key][0]
    directory = f'{ROOT}/analytics/spark/{folder}'
    try:
        listing = _hdfs('-ls', directory)
    except RuntimeError as e:
        if any(t in str(e) for t in ('No such file', 'File does not exist', 'No such directory')):
            return None
        raise
    parts = []
    for line in listing.splitlines():
        columns = line.split()
        if len(columns) >= 8 and re.search(r'/part-[^/]+\.csv$', columns[-1]):
            parts.append((int(columns[4]), columns[-1]))
    if not parts:
        return None
    if sum(n for n, _ in parts) > 2_000_000:
        raise RuntimeError(f'{folder}: salida demasiado grande para la interfaz (>2 MB)')
    frames = [pd.read_csv(StringIO(_hdfs('-cat', path, timeout=50))) for _, path in sorted(parts)]
    return pd.concat(frames, ignore_index=True) if frames else None


def show_table(df, title, limit=500):
    with st.expander(f'📋 Detalle: {title}'):
        st.dataframe(df.head(limit), hide_index=True, use_container_width=True)
        if len(df) > limit:
            st.caption(f'Mostrando {limit} de {len(df)} filas agregadas.')


def chart(df, x, y, kind='line'):
    if x not in df.columns or y not in df.columns or df.empty:
        st.info('El resultado no contiene columnas compatibles.')
        return
    data = df[[x, y]].dropna()
    if kind == 'line':
        data = data.copy()
        data[x] = pd.to_datetime(data[x], errors='coerce')
        data = data.dropna(subset=[x]).sort_values(x)
        if not data.empty:
            st.line_chart(data.set_index(x)[y], use_container_width=True)
    else:
        st.bar_chart(data.set_index(x)[y], use_container_width=True)


def render_spark_panel():
    st.subheader('Apache Spark · análisis de energía y ambiente')
    st.caption('Resultados reales calculados con Spark DataFrames y Spark SQL y guardados en HDFS.')
    try:
        results = {key: read_result(key) for key in OUTPUTS}
    except Exception as exc:
        st.error(f'No fue posible consultar los resultados Spark en HDFS: {exc}')
        return
    present = sum(df is not None and not df.empty for df in results.values())
    if not present:
        st.warning('Aún no hay resultados de análisis de Spark en HDFS.')
        st.code("spark-submit --master 'local[2]' Spark/scripts/generar_resultados.py", language='bash')
        st.info('Primero debe existir /smartcityce/curated/energia_clima. No se muestran valores simulados.')
        return
    st.progress(present / len(OUTPUTS), text=f'Análisis disponibles: {present}/{len(OUTPUTS)}')
    info = results['resumen']
    if info is not None and not info.empty:
        row = info.iloc[0]
        slots = st.columns(4)
        for slot, label, field in zip(slots,
                                     ['Mediciones integradas', 'Edificios', 'Sitios', 'Primer registro'],
                                     ['mediciones', 'edificios', 'sitios', 'primera_fecha']):
            v = row.get(field)
            slot.metric(label, f'{int(v):,}' if field != 'primera_fecha' and pd.notna(v) else str(v or '—'))
        st.caption(f"Último registro: {row.get('ultima_fecha', '—')}")

    sec1, sec2, sec3, sec4 = st.tabs(['📊 Actividad', '🌡️ Ambiente', '📈 Comparaciones', '🚨 Anomalías'])
    with sec1:
        rank = results['ranking']
        if rank is not None and not rank.empty:
            st.markdown('#### Edificios con más mediciones')
            n = st.slider('Edificios en el ranking', 1, min(40, len(rank)), min(15, len(rank)))
            chart(rank.sort_values('mediciones', ascending=False).head(n), 'sensor', 'mediciones', 'bar')
            st.caption('El identificador corresponde al edificio/medidor eléctrico, no a un sensor de temperatura.')
            show_table(rank, 'Ranking de edificios')
        daily = results['diario']
        if daily is not None and not daily.empty:
            st.markdown('#### Evolución de las mediciones diarias')
            # Compatibilidad con resultados Spark antiguos sin columna 'anio'.
            # El año se obtiene de la fecha real en 'dia'; no se inventa información.
            if 'dia' not in daily.columns or 'mediciones' not in daily.columns:
                st.warning('La salida mediciones_diarias no incluye las columnas dia y mediciones.')
                st.caption(f'Columnas recibidas: {list(daily.columns)}')
            else:
                daily = daily.copy()
                daily['dia'] = pd.to_datetime(daily['dia'], errors='coerce')
                daily = daily.dropna(subset=['dia'])
                if daily.empty:
                    st.info('No existen fechas válidas para mostrar la evolución diaria.')
                else:
                    daily['anio'] = daily['dia'].dt.year.astype(int)
                    years = sorted(daily['anio'].unique().tolist())
                    selected = st.multiselect('Años', years, default=years, key='spark_anios')
                    selected_daily = daily[daily['anio'].isin(selected)] if selected else daily.iloc[:0]
                    chart(selected_daily, 'dia', 'mediciones')
                    show_table(selected_daily, 'Mediciones diarias')
        sites = results['sitios']
        if sites is not None and not sites.empty:
            st.markdown('#### Actividad por sitio')
            chart(sites.head(20), 'site_id', 'mediciones', 'bar')
            show_table(sites, 'Sitios')
        cat = results['categorias']
        if cat is not None and not cat.empty:
            st.markdown('#### Agrupación por uso del edificio')
            chart(cat.head(20), 'primaryspaceusage', 'mediciones', 'bar')
            show_table(cat, 'Categorías')
    with sec2:
        temp = results['clima']
        if temp is not None and not temp.empty:
            st.markdown('#### Temperatura diaria (°C)')
            chart(temp, 'dia', 'temperatura_media_c')
            st.caption('Promedio de observaciones meteorológicas únicas por hora, no repetidas por edificio.')
            show_table(temp, 'Temperatura diaria')
        st.info('Datos de Open-Meteo: referencia ambiental de Orlando; no son sensores físicos instalados en cada edificio.')
    with sec3:
        month = results['mensual']
        if month is not None and not month.empty:
            st.markdown('#### Tendencia mensual del valor eléctrico')
            chart(month, 'mes', 'valor_medio')
            show_table(month, 'Tendencias mensuales')
        annual = results['anual']
        if annual is not None and not annual.empty:
            st.markdown('#### Comparación histórica entre años')
            chart(annual, 'anio', 'mediciones', 'bar')
            show_table(annual, 'Comparación anual')
        correlations = results['correlacion']
        if correlations is not None and not correlations.empty:
            st.markdown('#### Correlación de Pearson: temperatura y valor eléctrico')
            min_count = int(correlations['mediciones'].min())
            max_count = int(correlations['mediciones'].max())
            threshold = st.number_input('Mínimo de observaciones por edificio', min_value=1,
                                        max_value=max_count, value=min(100, max_count), step=1)
            filtered = correlations[correlations['mediciones'] >= threshold].copy()
            filtered = filtered.sort_values('correlacion').head(30)
            chart(filtered, 'building_id', 'correlacion', 'bar')
            show_table(correlations, 'Correlaciones por edificio')
            st.caption('Correlación descriptiva, no demuestra causalidad ni valida la equivalencia temporal de las fuentes.')
    with sec4:
        anomalies = results['anomalias']
        if anomalies is not None and not anomalies.empty:
            st.markdown('#### Detección estadística de valores atípicos')
            view = anomalies.sort_values('anomalias', ascending=False)
            chart(view.head(30), 'building_id', 'anomalias', 'bar')
            show_table(view, 'Anomalías por edificio')
            st.caption('Criterio: |z-score| > 3 calculado por edificio. Son valores estadísticamente atípicos, no fallos confirmados.')

    missing = [OUTPUTS[k][0] for k, v in results.items() if v is None]
    if missing:
        st.warning(f"Resultados todavía no disponibles: {', '.join(missing)}")
    st.caption('No se atribuye unidad kWh a value: pendiente de confirmar la unidad BDG2. '
               'Fechas interpretadas según la sesión Spark America/Costa_Rica; '
               'la equivalencia horaria física entre fuentes no ha sido validada.')
