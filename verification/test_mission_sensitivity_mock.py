"""Show that mission controls change relevant solved quantities using MOCK properties.
This is a sensitivity regression test, not real-water/CoolProp validation.
"""
from pathlib import Path
import contextlib
import io
import types
import sys
import numpy as np
root=Path(__file__).parent
app_root=Path(__file__).resolve().parents[1]/'thermolab'
sys.path.insert(0,str(root))
with contextlib.redirect_stdout(io.StringIO()):
    import test_envelope_mock
sys.modules['streamlit']=types.ModuleType('streamlit')
source=(app_root/'mission_app.py').read_text()
namespace={}
exec(source.split("if 'missions' not in st.session_state:")[0],namespace)
from thermolab.option3_model import Plant,run_option3
cfg=namespace['config_for'];calc=namespace['metrics'];effect=namespace['comparison_valid'];deltas=namespace['effect_deltas']

cases={
  1: ({'water_flow_kg_s':.09},{'water_flow_kg_s':.10},'steam_inlet_C'),
  2: ({'initial_hot_fraction':.20},{'initial_hot_fraction':.80},'steam_heat_kW'),
  3: ({'desired_steam_heat_kW':270},{'desired_steam_heat_kW':300},'charge_heat_kW'),
  4: ({'boiler_pressure_Pa':3e6},{'boiler_pressure_Pa':5e6},'pump_shaft_kW'),
  5: ({'water_flow_kg_s':.09},{'water_flow_kg_s':.10},'energy_kWh'),
}
for idx,(low,high,metric) in cases.items():
    r1=run_option3(Plant(**cfg(idx,low)))
    r2=run_option3(Plant(**cfg(idx,high)))
    h=[{'revision':'2','params':cfg(idx,low),'metrics':calc(r1)},
       {'revision':'2','params':cfg(idx,high),'metrics':calc(r2)}]
    assert effect(idx,h),(idx,[(e['label'],e['delta']) for e in deltas(idx,h)])
    a,b=h[0]['metrics'][metric],h[1]['metrics'][metric]
    assert np.isfinite(a) and np.isfinite(b) and abs(b-a)>namespace['THRESHOLDS'][metric]
    print(f'PASS mission {idx}: {metric} {a:.3f} -> {b:.3f} (mock property model)')
# No reward simply for adjusting an inactive/inert input.
h=[{'params':cfg(2,{'initial_hot_fraction':.2}),'metrics':{'steam_heat_kW':270,'discharge_heat_kW':10,'hot_salt_final_kg':12}},
   {'params':cfg(2,{'initial_hot_fraction':.8}),'metrics':{'steam_heat_kW':270,'discharge_heat_kW':10,'hot_salt_final_kg':12}}]
assert not effect(2,h)
print('PASS a slider-only change cannot unlock a mission')
