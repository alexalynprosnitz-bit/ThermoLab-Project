"""V7.7 display-only regression: doesn't independently verify steam physics."""
import json,re,runpy
from dataclasses import asdict
import numpy as np
from pathlib import Path
root=Path(__file__).resolve().parent
# Temporary CoolProp property mock for input generation only.
runpy.run_path(str(root/'test_envelope_mock.py'))
from thermolab.option3_model import Plant,run_option3
from thermolab.option3_visual import render_markup
from thermolab.freeplay_plots import values,make_plot,controller_switching_diagnostics
p=Plant();r=run_option3(p);cfg=asdict(p)
E=float(np.trapezoid(np.nan_to_num(r['cycle_electric_W']),r['t'])/3.6e6)
benchmark={'best_energy_kWh':E/.864,'best_peak_W':float(np.max(r['cycle_electric_W']))}
markup=render_markup(r,cfg,benchmark=benchmark)
jsmatch=re.search(r'<script>window.PLANT=(.*?);\(\(\)=>',markup,re.DOTALL)
assert jsmatch,'Missing plant model payload'
model=json.loads(jsmatch.group(1))
assert abs(model['benchmark_score_pct']-86.4)<1.e-5,model['benchmark_score_pct']
assert '% of best feasible found' in markup and 'OPTIMIZATION SCORE' in markup
assert 'thermalStop()' in markup
assert 'Simulation terminated' in markup
assert np.allclose(values(r,cfg,'Hot salt inventory (%)'),100*r['hot_salt_kg']/p.salt_mass_kg)
assert np.allclose(values(r,cfg,'Helium charging fraction (%)'),100*r['helium_charge_fraction'])
assert np.allclose(values(r,cfg,'Rankine electrical efficiency (%)'),100*r['rankine_electric_efficiency'])
fig=make_plot(r,cfg,['State 3 · condenser outlet temperature (°C)','State 4 · pump outlet temperature (°C)'])
assert len(fig.data)==2
# Synthetic on/off changes at the solver step frequency should be detected.
fake={'t':np.arange(0,100,2.5),'Qcharge':np.tile([0.,9000.],20)}
assert controller_switching_diagnostics(fake)['possible_chatter']
steady={'t':np.arange(0,100,2.5),'Qcharge':np.full(40,9000.)}
assert not controller_switching_diagnostics(steady)['possible_chatter']
trip=dict(r,rankine_trip_time_s=100.0,rankine_trip_reason='STEAM_TEMPERATURE_LIMIT',
          failure_time_s=120.0,failure_reason='HELIUM_TEMPERATURE_LIMIT',stopped_early=True)
tripmarkup=render_markup(trip,cfg,benchmark=benchmark)
trippayload=re.search(r'<script>window.PLANT=(.*?);\(\(\)=>',tripmarkup,re.DOTALL)
tripdata=json.loads(trippayload.group(1))
assert tripdata['benchmark_score_pct'] is None
assert tripdata['thermal_time']==120.0
assert tripdata['thermal_reason']=='HELIUM_TEMPERATURE_LIMIT'
print('PASS: constant full-run benchmark score; four added fields; alert markers; controller chatter diagnostic')
