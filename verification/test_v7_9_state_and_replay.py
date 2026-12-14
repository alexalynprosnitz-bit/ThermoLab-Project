"""v7.9 read-only plot/state/mission-history tests. No real CoolProp in this environment."""
from pathlib import Path
from dataclasses import asdict
import numpy as np
import pandas as pd
from thermolab.option3_model import Plant
from thermolab.rankine_states import snapshot,pv_figure
from thermolab.freeplay_plots import values, make_plot, plot_table, relationship_plot
from thermolab.mission_explorer import INPUTS,STAGE_VARIABLES,PRESET,GLOSSARY,run_summary_table,response_figure

p=asdict(Plant());N=5;t=np.arange(N,dtype=float)*2.5
r={ 't':t,'steam_T1_K':np.array([700,705,710,715,720.]),
    'steam_T2_K':np.array([400,402,404,406,408.]),
    'T_state3_K':np.full(N,340.),'T_state4_K':np.full(N,341.),
    'steam_h1':np.array([3.1,3.15,3.2,3.25,3.3])*1e6,
    'turbine_out_h2':np.array([2.5,2.52,2.54,2.56,2.58])*1e6,
    'rho_state1':np.full(N,12.), 'rho_state2':np.full(N,0.5),
    'rho_state3':np.full(N,1000.),'rho_state4':np.full(N,998.),
    'Qsteam':np.linspace(200,250,N)*1000,
    'hot_salt_kg':np.linspace(300,200,N), 'T_helium':np.linspace(800,850,N),
    'Qsource':np.full(N,290000.),'cycle_electric_W':np.full(N,65000.),
    'rankine_trip_time_s':None,'failure_time_s':None,
    'rankine_running':np.ones(N),'operating_status':np.array(['OK']*N),
    'turbine_x2':np.full(N,.94),
}
# Avoid CoolProp; the production helper normally uses it to reconstruct h3/h4.
from thermolab import rankine_states as rs
rs.pump_enthalpies=lambda cfg:(270000.,275000.)
for state in range(1,5):
    name=f'State {state} · specific volume (m³/kg)'
    v=values(r,p,name)
    assert np.allclose(v,1./r[f'rho_state{state}'])
frame=snapshot(r,p,2)
assert list(frame['State'])==[1,2,3,4]
assert np.isclose(frame.loc[0,'Specific volume (m³/kg)'],1/12,atol=1e-8)
assert np.isclose(frame.loc[2,'Enthalpy (kJ/kg)'],270.)
assert np.isclose(frame.loc[3,'Enthalpy (kJ/kg)'],275.)
assert len(pv_figure(frame).data)==2
assert pv_figure(frame).layout.xaxis.type=='log'
assert pv_figure(frame).layout.yaxis.type=='log'
assert np.allclose(values(r,p,'State 3 · condenser outlet enthalpy (kJ/kg)'),270.)
assert np.allclose(values(r,p,'State 4 · pump outlet enthalpy (kJ/kg)'),275.)
assert len(make_plot(r,p,['Steam inlet temperature (°C)']).data)==1
assert len(relationship_plot(r,p,'Helium temperature (°C)','Steam heating (kW)').data)==1
assert 'State 1 · specific volume (m³/kg)' in STAGE_VARIABLES[1]
assert len(PRESET[2])==2
assert any('Total salt mass' in explanation for _,explanation in GLOSSARY[2])
records=[
 {'params':dict(p,salt_mass_kg=600,initial_hot_fraction=.20),'metrics':dict(steam_heat_kW=245.,discharge_heat_kW=14.,hot_salt_final_kg=90.,trip='WET_TURBINE_EXHAUST')},
 {'params':dict(p,salt_mass_kg=1400,initial_hot_fraction=.60),'metrics':dict(steam_heat_kW=278.,discharge_heat_kW=24.,hot_salt_final_kg=500.,trip=None)},
]
metrics={2:[('steam_heat_kW','Mean steam heat','kW'),('discharge_heat_kW','Mean discharge heat','kW'),('hot_salt_final_kg','Hot salt left','kg')]}
table=run_summary_table(2,records,metrics)
assert table['Total salt inventory (kg)'].tolist()==[600.,1400.]
assert table['Initially hot salt (%)'].tolist()==[20.,60.]
assert table['Initially hot mass (kg)'].tolist()==[120.,840.]
assert len(response_figure(2,records,'initial_hot_fraction','steam_heat_kW','Heat (kW)').data)==1
trip=dict(r,rankine_trip_time_s=7.5)
assert rs.state_index(trip,4)==2
frozen=rs.snapshot(trip,p,4)
assert frozen.loc[0,'Temperature (°C)']==frame.loc[0,'Temperature (°C)']
print('PASS v7.9 P–v state nodes, v=1/rho, enthalpy/temperature series, run inputs, controlled response graph and trip freezing')
