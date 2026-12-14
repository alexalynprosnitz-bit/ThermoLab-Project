"""Regression for minimum-closed-dwell controller (MOCK steam properties only)."""
from dataclasses import asdict, replace
import numpy as np
import test_envelope_mock  # installs explicitly unrealistic water-property stub
from thermolab import option3_model as model
from thermolab.option3_visual import render_markup
from thermolab.freeplay_plots import controller_switching_diagnostics

p=replace(model.Plant(), profile='constant', source_base_kW=274.5,
          salt_mass_kg=3400, initial_hot_fraction=.8,
          max_salt_flow_kg_s=1.15, max_helium_charge_fraction=.4,
          water_flow_kg_s=.08, boiler_pressure_Pa=3e6,
          condenser_pressure_Pa=25e3, desired_steam_heat_kW=270,
          helium_flow_kg_s=.55, UA_direct_W_K=2200,
          UA_charge_W_K=1300, UA_discharge_W_K=1500,
          eta_turbine=.8, eta_pump=.75, simulation_duration_s=1000)
r=model.run_option3(p)
d=controller_switching_diagnostics(r)
assert d['switches']<=20,d
assert not d['possible_chatter'],d
assert d['switches']>=2,d # still allows charging where it can
active=np.asarray(r['Qcharge'],dtype=float)>100
starts=np.flatnonzero(np.diff(active.astype(np.int8))==1)+1
ends=np.flatnonzero(np.diff(active.astype(np.int8))==-1)+1
for i in starts:
    prev_ends=ends[ends<i]
    if len(prev_ends):
        assert r['t'][i]-r['t'][prev_ends[-1]]>=30-1e-7
assert abs(r['energy_balance_residual_J'])<1e-2
assert abs(r['helium_balance_residual_J'])<1e-2
assert np.nanmax(r['helium_charge_fraction'])<=.4+1e-12
assert not np.any((r['Qcharge']>1)&(r['Qdischarge']>1))
# Both separate warning overlays must be in the standalone rendered schematic.
html=render_markup(r,asdict(p))
for part in ['id="he-limit-popup"','id="he-limit-badge"',
             'heliumStop()','id="failure-popup"','id="trip-badge"']:
    assert part in html,part
print(f'PASS: controller transitions={d["switches"]}, 30-second closed dwell, energy balance, independent helium+Rankine overlays')
