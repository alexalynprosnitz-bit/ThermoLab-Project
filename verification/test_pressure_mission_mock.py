"""Regression for the lesson 04 pressure-work UI: fake water properties only.

Checks that displayed pump input is the solver's feedpump_shaft_W, not a
fabricated pressure-based heuristic, and that parameter-only changes cannot
complete the pressure lesson.
"""
import contextlib
import io
from pathlib import Path
import sys
import types
import numpy as np

with contextlib.redirect_stdout(io.StringIO()):
    import test_envelope_mock  # registers deliberately NONPHYSICAL fake steam props
sys.modules['streamlit'] = types.ModuleType('streamlit')
root = Path(__file__).parent
app_root = Path(__file__).resolve().parents[1] / 'thermolab'
ns = {}
exec((app_root / 'mission_app.py').read_text().split("if 'missions' not in st.session_state:")[0], ns)
from thermolab.option3_model import Plant, run_option3

assert ns['PRESSURE_LESSON_REVISION'] == '4'
config = ns['config_for']
a_cfg = config(4, {'boiler_pressure_Pa': 4e6})
b_cfg = config(4, {'boiler_pressure_Pa': 5e6})
assert a_cfg['condenser_pressure_Pa'] == b_cfg['condenser_pressure_Pa']
assert a_cfg['water_flow_kg_s'] == b_cfg['water_flow_kg_s']

r_a = run_option3(Plant(**a_cfg))
r_b = run_option3(Plant(**b_cfg))
a = ns['metrics'](r_a, a_cfg)
b = ns['metrics'](r_b, b_cfg)
for result, measured, cfg in [(r_a, a, a_cfg), (r_b, b, b_cfg)]:
    ok = np.asarray(result['operating_status']) == 'OK'
    pump = np.mean(result['feedpump_shaft_W'][ok]) / 1000
    turbine = np.mean(result['turbine_shaft_W'][ok]) / 1000
    net = np.mean(result['cycle_electric_W'][ok]) / 1000
    assert np.isclose(measured['pump_shaft_kW'], pump)
    assert np.isclose(measured['pump_motor_kW'], pump/cfg['eta_feedpump_motor'])
    assert np.isclose(measured['pump_specific_kJ_kg'], pump/cfg['water_flow_kg_s'])
    assert np.isclose(measured['turbine_shaft_kW'], turbine)
    assert np.isclose(measured['electric_running_kW'], net)

records = [dict(params=a_cfg,metrics=a), dict(params=b_cfg,metrics=b)]
table=ns['pressure_lesson_table'](records)
assert table.iloc[1]['Pump ΔP (MPa)'] > table.iloc[0]['Pump ΔP (MPa)']
assert 'Pump shaft input (kW)' in table
assert 'Net electrical output (kW)' in table
assert not np.isclose(a['pump_shaft_kW'], b['pump_shaft_kW'])
assert ns['comparison_valid'](4, records)
assert 'pump shaft work' in ns['pressure_lesson_feedback'](records)

# Pressure setting alone is not enough if calculated physical response is unchanged.
same_work = dict(b)
for key in ('pump_shaft_kW','pump_motor_kW','turbine_shaft_kW','energy_kWh'):
    same_work[key] = a[key]
assert not ns['comparison_valid'](4,[records[0],dict(params=b_cfg,metrics=same_work)])
print('PASS mission 04 pressure, pump, turbine, and net power linkage (mock data ONLY)')
