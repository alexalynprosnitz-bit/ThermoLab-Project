"""Plot explorer regression: unit safety, values, sizes, saturation context.

Uses synthetic arrays; no claims about CoolProp simulation physics.
"""
from pathlib import Path
import numpy as np
from thermolab.freeplay_plots import VARIABLES, make_plot, values, plot_table, exhaust_temperature_explanation

r = {
 't':np.array([0.0,2.5,5.0,7.5]),
 'steam_T1_K':np.array([730.,740.,735.,732.]),
 'steam_T2_K':np.array([349.,350.,354.,349.]),
 'T_helium':np.array([810.,813.,814.,809.]),
 'hot_salt_kg':np.array([500.,502.,505.,504.]),
 'T_state3_K':np.array([349.,349.,349.,349.]),
 'rankine_trip_time_s':None,
 'turbine_x2':np.array([0.92,0.94,np.nan,0.91]),
 'Qsource':np.array([293500.]*4),
 'Qsteam':np.array([275000.,277000.,279000.,278000.]),
}
cfg={'water_flow_kg_s':0.09,'salt_mass_kg':1000.0,'condenser_pressure_Pa':40000.0}
assert np.allclose(values(r,cfg,'Steam inlet temperature (°C)'),[456.85,466.85,461.85,458.85])
assert np.allclose(values(r,cfg,'Cold tank mass (kg)'),[500,498,495,496])
assert np.allclose(values(r,cfg,'Water mass flow (kg/s)'),[.09]*4)
plot=make_plot(r,cfg,['Steam inlet temperature (°C)','Steam exhaust temperature (°C)'],height=480)
assert plot.layout.height==480 and len(plot.data)==2
assert plot.layout.yaxis.title.text=='°C'
assert len(plot.layout.shapes)==1, 'exhaust saturation marker required'
assert np.allclose(plot.data[0].y,[456.85,466.85,461.85,458.85])
assert '40 kPa' in exhaust_temperature_explanation(r,cfg)
assert '75.9°C' in exhaust_temperature_explanation(r,cfg)
try:
 make_plot(r,cfg,['Steam inlet temperature (°C)','Hot tank mass (kg)'])
except ValueError as exc:
 assert 'mix units' in str(exc)
else:raise AssertionError('Mixed units must be rejected')
frame=plot_table(r,cfg,['Steam inlet temperature (°C)','Steam exhaust temperature (°C)'])
assert frame.shape==(4,3)
assert set(VARIABLES['Steam inlet temperature (°C)'].unit)=={'°','C'}
print('PASS: 2-up plot logic, individual unit labels, saturation marker, raw values, data table, and unit-mismatch refusal')

freeplay=(Path(__file__).resolve().parents[1] / 'thermolab' / 'freeplay_app.py').read_text()
assert freeplay.index('**01 · Heat source & helium**')<freeplay.index('**02 · Molten-salt storage**')<freeplay.index('**03 · Water / Rankine cycle**')
assert '＋ Add plot' in freeplay and '− Remove plot' in freeplay
assert "height=480" in freeplay
assert 'Understand the physics · input → equation → effect' in freeplay
assert 'Finding a feasible operating benchmark' in freeplay
assert 'Save current run' in freeplay
print('PASS: matching schematic numbering, multi-plot controls, and explained optimization')
