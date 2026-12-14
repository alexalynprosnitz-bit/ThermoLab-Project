"""Regression: infeasible high-pressure mission run must not become a JSON error."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import numpy as np

with contextlib.redirect_stdout(io.StringIO()):
    import test_envelope_mock  # a deliberately simplified properties stub, not real CoolProp
sys.modules['streamlit'] = types.ModuleType('streamlit')
root = Path(__file__).parent
app_root = Path(__file__).resolve().parents[1] / 'thermolab'
ns = {}
exec((app_root / 'mission_app.py').read_text().split("if 'missions' not in st.session_state:")[0], ns)
from thermolab.option3_model import Plant, run_option3
from thermolab import progress_store
from thermolab.mission_explorer import run_summary_table, response_figure

cfg=ns['config_for'](4, {'boiler_pressure_Pa':5.5e6,'water_flow_kg_s':.09})
r=run_option3(Plant(**cfg))
# Force a physically infeasible early turbine trip, where no samples have
# valid turbine/pump operation (the state that exposed the bug on user's Mac).
n=len(r['operating_status'])
r['operating_status']=np.array(['NO_DRY_STEAM']*n)
for key in ('feedpump_shaft_W','turbine_shaft_W','cycle_electric_W'):
    r[key]=np.full(n, np.nan)
r['rankine_trip_reason']='NO_DRY_STEAM'
r['rankine_trip_time_s']=0.0
m=ns['metrics'](r,cfg)
for key in ('pump_shaft_kW','pump_motor_kW','pump_specific_kJ_kg',
            'turbine_shaft_kW','electric_running_kW','electric_std_kW'):
    assert m[key] is None, (key, m[key])
assert m['trip']=='NO_DRY_STEAM'
json.dumps(m,allow_nan=False)

cfg2=ns['config_for'](4,{'boiler_pressure_Pa':4e6,'water_flow_kg_s':.09})
base_m=ns['metrics'](run_option3(Plant(**cfg2)),cfg2)
records=[dict(params=cfg2,metrics=base_m),dict(params=cfg,metrics=m)]
assert not ns['comparison_valid'](4,records)
assert 'unavailable' in ns['pressure_lesson_feedback'](records)
assert run_summary_table(4,records,ns['STAGE_METRICS']).shape[0]==2
assert response_figure(4,records,'boiler_pressure_Pa','pump_shaft_kW','kW') is not None

with tempfile.TemporaryDirectory() as directory:
    old_file=progress_store.FILE
    progress_store.FILE=Path(directory)/'.thermolab_missions.json'
    try:
        data=progress_store.load_default()
        data['records']['4']=records
        # Historic invalid samples should also be normalized rather than
        # blocking future saves.
        data['records']['4'][1]['metrics']['legacy_nan']=float('nan')
        progress_store.save(data)
        loaded=progress_store.load()
        assert loaded['records']['4'][1]['metrics']['legacy_nan'] is None
        assert loaded['records']['4'][1]['metrics']['pump_shaft_kW'] is None
        progress_store.restart_with_backup(data)
        restored=progress_store.restore_backup()
        assert len(restored['records']['4'])==2
    finally:
        progress_store.FILE=old_file
print('PASS: infeasible pressure run preserved with missing numeric metrics; strict JSON, summaries, plots, backup and restore work')
