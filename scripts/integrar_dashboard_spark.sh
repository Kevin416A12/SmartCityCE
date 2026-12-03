#!/usr/bin/env bash
# Parche conservador para dashboard/app.py en la rama Kevin.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
[[ -f dashboard/app.py && -f dashboard/spark_panel.py ]] || { echo 'Faltan dashboard/app.py o spark_panel.py' >&2; exit 1; }
python3 - <<'PY'
from pathlib import Path
import shutil
p=Path('dashboard/app.py')
s=p.read_text(encoding='utf8')
line='from spark_panel import render_spark_panel\n'
if line not in s:
    marker='st.set_page_config('
    i=s.find(marker)
    if i<0: raise SystemExit('No se encontró st.set_page_config: no se modifica app.py')
    s=s[:i]+line+'\n'+s[i:]
start=s.find('with spark_tab:\n')
end=s.find('\nst.divider()',start)
if start<0 or end<0 or end<=start:
    raise SystemExit('No se encontró el bloque Spark esperado: no se modifica app.py')
s=s[:start]+'with spark_tab:\n    render_spark_panel()\n'+s[end:]
shutil.copy2(p,'dashboard/app.py.bak_spark')
p.write_text(s,encoding='utf8')
print('OK: pestaña Spark integrada. Copia anterior: dashboard/app.py.bak_spark')
PY
python3 -m py_compile dashboard/app.py dashboard/spark_panel.py Spark/scripts/generar_resultados.py
