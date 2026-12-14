# Mission mode main code interface
# Guided missions for the actual thermo solver. 
# Each adjustable control has an explicit governing-equation connection and each challenge requires a *measured effect* in two model runs, not merely two slightly different slider positions.

from dataclasses import asdict
import json
import numpy as np
import pandas as pd
import streamlit as st
from thermolab.option3_model import Plant, run_option3
from thermolab.option3_visual import plant
from thermolab.freeplay_plots import VARIABLES, make_plot, relationship_plot, plot_table
from thermolab.mission_explorer import INPUTS, STAGE_VARIABLES, PRESET, run_summary_table, response_figure
from thermolab.progress_store import load as load_progress, save as save_progress, restart_with_backup, backup_available, restore_backup

REVISION = '4'
PRESSURE_LESSON_REVISION = '4'
# %% Mission directions, equations, and symbols
TASKS = [
    dict(title='Orientation · The optimization problem', profile='constant', focus='all',
         prompt='Run the reference setup. Look at the heat entering helium, the heat reaching Rankine water, and the electricity produced.',
         question='Which outcome is the correct optimization objective when all designs receive the same heat-input history and run for the same required duration?',
         answer='Total net electrical energy over the required interval',
         choices=['Highest instantaneous turbine power', 'Total net electrical energy over the required interval', 'Highest initial stored salt mass'],
         objective='Record its total electrical energy and check whether the turbine runs for the full test.'),
    dict(title='01 · Heat transport and steam heating', profile='constant', focus='helium_water',
         prompt='Make two runs. Change only helium mass flow, steam-generator UA, or water mass flow. Compare the results.',
         question='At similar heat-transfer rate into water, why can raising water mass flow reduce turbine-inlet temperature?',
         answer='The same heat is distributed over more kilograms per second',
         choices=['The same heat is distributed over more kilograms per second', 'A higher water flow directly raises pump outlet pressure', 'Helium temperature must always increase'],
         objective='Find how your change affects steam heating, turbine-inlet temperature, or electrical energy.'),
    dict(title='02 · Store and release variable heat', profile='ramp', focus='storage',
         prompt='The source heat decreases over time. Change the initial hot-tank mass, total salt mass, maximum salt flow, or feedwater-preheater UA.',
         question='Why might a larger initial hot-salt inventory improve electricity generated during a declining heat-input profile?',
         answer='It can sustain supplementary heat delivery longer before depletion',
         choices=['It increases the heat source power', 'It can sustain supplementary heat delivery longer before depletion', 'It directly raises turbine efficiency'],
         objective='Compare two runs to see how long stored heat can support Rankine water heating.'),
    dict(title='03 · Manage fluctuating heat', profile='sinusoidal', focus='storage',
         prompt='The heat source rises and falls. Change the target heat delivery, maximum helium diversion, or storage-charger UA.',
         question='Why is setting the maximum helium charging fraction to a high value not a guarantee that charging occurs?',
         answer='Charging also requires available excess heat, temperature difference, tank capacity and controller permission',
         choices=['Higher flow fractions always produce charging', 'Only condenser pressure controls charging', 'Charging also requires available excess heat, temperature difference, tank capacity and controller permission'],
         objective='Compare charging, steam heating, and electrical energy between two runs.'),
    dict(title='04 · Rankine pressure, efficiency and limits', profile='constant', focus='rankine',
         prompt='First, change only boiler pressure. Keep condenser pressure and water flow the same. Compare pump work. Then try the other controls.',
         question='At fixed condenser pressure, feedwater flow and pump efficiency, why does increasing boiler pressure raise feedwater pump work?',
         answer='The pump must produce a larger liquid pressure rise',
         choices=['The pump must produce a larger liquid pressure rise', 'The steam generator mechanically compresses the water', 'Pressure is a state property and cannot affect work'],
         objective='Show how boiler pressure changes pump work. Then compare turbine power and electricity.'),
    dict(title='05 · Integrated feasible optimization', profile='sinusoidal', focus='all',
         prompt='Choose a working setup. Adjust helium flow, salt controls, water flow, or pressure, and compare total electrical energy over the same test.',
         question='Which comparison fairly evaluates two integrated operating strategies?',
         answer='Net electrical energy over the same heat input, stored energy and duration, provided neither design trips',
         choices=['Peak power alone, even if the turbine trips early', 'Net electrical energy over the same heat input, stored energy and duration, provided neither design trips', 'Whichever design has the most salt at the start'],
         objective='Find a setup that produces more total electrical energy than your first run without a trip.'),
]

EQUATIONS = [
    [r'\dot Q_{\mathrm{steam}}=\dot Q_{\mathrm{feedwater\ preheater}}+\dot Q_{\mathrm{steam\ generator}}',
     r'\dot W_{\mathrm{electric}}=\eta_{\mathrm{generator}}\dot W_{\mathrm{turbine}}-\frac{\dot W_{\mathrm{pump}}}{\eta_{\mathrm{motor}}}',
     r'E_{\mathrm{electric}}=\int_0^{t_{\mathrm{final}}}\dot W_{\mathrm{electric}}(t)\,dt'],
    [r'C_{\mathrm{He,loop}}\frac{dT_{\mathrm{He}}}{dt}=\dot Q_{\mathrm{source}}-\dot Q_{\mathrm{steam\ generator}}-\dot Q_{\mathrm{storage\ charger}}',
     r'\boldsymbol{\dot m}_{\mathrm{He,total}}=\dot m_{\mathrm{He,steam\ generator}}+\dot m_{\mathrm{He,storage\ charger}}',
     r'\dot Q_{\mathrm{steam\ generator},j}=\frac{\boldsymbol{UA}_{\mathrm{steam\ generator}}}{N}\frac{\Delta T_{\mathrm{in},j}+\Delta T_{\mathrm{out},j}}{2}',
     r'\dot Q_{\mathrm{steam\ generator}}=\sum_{j=1}^{N}\dot Q_{\mathrm{steam\ generator},j}',
     r'h_{\mathrm{state\,1}}=h_{\mathrm{after\ preheater}}+\frac{\dot Q_{\mathrm{steam\ generator}}}{\boldsymbol{\dot m}_{\mathrm{water}}}',
     r'T_{\mathrm{state\,1}}=T\left(P_{\mathrm{boiler}},h_{\mathrm{state\,1}}\right)'],
    [r'm_{\mathrm{salt,hot,initial}}=\boldsymbol{f}_{\mathrm{salt,hot,initial}}\,\boldsymbol{m}_{\mathrm{salt,total}}',
     r'\frac{dm_{\mathrm{salt,hot}}}{dt}=\dot m_{\mathrm{salt,charger}}-\dot m_{\mathrm{salt,preheater}}',
     r'\frac{d(m_{\mathrm{salt,hot}}c_{p,\mathrm{salt}}T_{\mathrm{salt,hot}})}{dt}=\dot m_{\mathrm{salt,charger}}c_{p,\mathrm{salt}}T_{\mathrm{charger,out}}-\dot m_{\mathrm{salt,preheater}}c_{p,\mathrm{salt}}T_{\mathrm{salt,hot}}',
     r'0\leq\dot m_{\mathrm{salt,preheater}}\leq\boldsymbol{\dot m}_{\mathrm{salt,max}}',
     r'\dot Q_{\mathrm{feedwater\ preheater},j}=\frac{\boldsymbol{UA}_{\mathrm{feedwater\ preheater}}}{N}\frac{\Delta T_{\mathrm{in},j}+\Delta T_{\mathrm{out},j}}{2}',
     r'\dot Q_{\mathrm{feedwater\ preheater}}=\sum_{j=1}^{N}\dot Q_{\mathrm{feedwater\ preheater},j}'],
    [r'\dot Q_{\mathrm{source}}(t)=\dot Q_{\mathrm{source,base}}+A_{\mathrm{source}}\sin\left(\frac{2\pi t}{P_{\mathrm{source}}}\right)',
     r'\dot m_{\mathrm{He,storage\ charger}}=f_{\mathrm{He,charge}}(t)\dot m_{\mathrm{He,total}}',
     r'0\leq f_{\mathrm{He,charge}}(t)\leq\boldsymbol{f}_{\mathrm{He,charge,max}}',
     r'\dot Q_{\mathrm{storage\ charger}}=\frac{\Delta T_{\mathrm{in}}}{1/C_{\mathrm{He,charge}}+1/C_{\mathrm{salt,charge}}}\left[1-e^{-\boldsymbol{UA}_{\mathrm{storage\ charger}}(1/C_{\mathrm{He,charge}}+1/C_{\mathrm{salt,charge}})}\right]',
     r'\boldsymbol{\dot Q}_{\mathrm{target}}\quad\text{compared with}\quad\dot Q_{\mathrm{steam\ generator}}+\dot Q_{\mathrm{feedwater\ preheater}}'],
    [r'P_{\mathrm{state\,1}}=P_{\mathrm{state\,4}}=\boldsymbol P_{\mathrm{boiler}}',
     r'P_{\mathrm{state\,2}}=P_{\mathrm{state\,3}}=\boldsymbol P_{\mathrm{condenser}}',
     r'h_{\mathrm{state\,4}}=h_{\mathrm{state\,3}}+\frac{h_{\mathrm{state\,4s}}-h_{\mathrm{state\,3}}}{\boldsymbol\eta_{\mathrm{pump}}}',
     r'\dot W_{\mathrm{pump}}=\boldsymbol{\dot m}_{\mathrm{water}}(h_{\mathrm{state\,4}}-h_{\mathrm{state\,3}})',
     r'h_{\mathrm{state\,2}}=h_{\mathrm{state\,1}}-\boldsymbol\eta_{\mathrm{turbine}}(h_{\mathrm{state\,1}}-h_{\mathrm{state\,2s}})',
     r'\dot W_{\mathrm{turbine}}=\boldsymbol{\dot m}_{\mathrm{water}}(h_{\mathrm{state\,1}}-h_{\mathrm{state\,2}})',
     r'\dot W_{\mathrm{electric}}=\eta_{\mathrm{generator}}\dot W_{\mathrm{turbine}}-\frac{\dot W_{\mathrm{pump}}}{\eta_{\mathrm{motor}}}'],
    [r'\dot Q_{\mathrm{steam}}=\dot Q_{\mathrm{feedwater\ preheater}}+\dot Q_{\mathrm{steam\ generator}}',
     r'h_{\mathrm{after\ preheater}}=h_{\mathrm{state\,4}}+\frac{\dot Q_{\mathrm{feedwater\ preheater}}}{\boldsymbol{\dot m}_{\mathrm{water}}}',
     r'h_{\mathrm{state\,1}}=h_{\mathrm{after\ preheater}}+\frac{\dot Q_{\mathrm{steam\ generator}}}{\boldsymbol{\dot m}_{\mathrm{water}}}',
     r'\dot W_{\mathrm{electric}}=\eta_{\mathrm{generator}}\dot W_{\mathrm{turbine}}-\frac{\dot W_{\mathrm{pump}}}{\eta_{\mathrm{motor}}}',
     r'E_{\mathrm{electric}}=\int_0^{t_{\mathrm{final}}}\dot W_{\mathrm{electric}}(t)\,dt',
     r'\max\ E_{\mathrm{electric}}'],
]

MISSION_SYMBOLS = [
    [(r'\dot Q_{\mathrm{steam}}','Total heat delivered to Rankine water'),
     (r'\dot Q_{\mathrm{feedwater\ preheater}}','Heat transferred from salt to water in the feedwater preheater'),
     (r'\dot Q_{\mathrm{steam\ generator}}','Heat transferred from helium to water in the steam generator'),
     (r'\dot W_{\mathrm{electric}}','Net electrical power'),
     (r'\dot W_{\mathrm{turbine}},\ \dot W_{\mathrm{pump}}','Turbine shaft output and pump shaft input'),
     (r'\eta_{\mathrm{generator}},\ \eta_{\mathrm{motor}}','Generator and pump-motor efficiencies'),
     (r'E_{\mathrm{electric}},\ t_{\mathrm{final}}','Total electrical energy and simulation duration')],
    [(r'C_{\mathrm{He,loop}},\ T_{\mathrm{He}}','Helium-loop thermal capacitance and temperature'),
     (r'\dot Q_{\mathrm{source}}','Prescribed heat rate entering helium'),
     (r'\dot Q_{\mathrm{steam\ generator}}','Heat transferred to water in the steam generator'),
     (r'\dot Q_{\mathrm{storage\ charger}}','Heat transferred from helium to salt in the storage charger'),
     (r'\dot m_{\mathrm{He,total}}','Total circulating helium mass flow rate'),
     (r'UA_{\mathrm{steam\ generator}}','Steam-generator heat-transfer conductance'),
     (r'N,\ \Delta T','Exchanger segment count and local fluid temperature difference'),
     (r'\dot m_{\mathrm{water}}','Rankine water mass flow rate'),
     (r'h_{\mathrm{after\ preheater}},\ h_{\mathrm{state\,1}}','Water enthalpy after the preheater and at the turbine inlet'),
     (r'T_{\mathrm{state\,1}},\ P_{\mathrm{boiler}}','Turbine-inlet temperature and boiler pressure')],
    [(r'm_{\mathrm{salt,total}}','Mass of salt in both tanks'),
     (r'f_{\mathrm{salt,hot,initial}}','Initial fraction of salt mass in the hot tank'),
     (r'm_{\mathrm{salt,hot}}','Salt mass in the hot tank'),
     (r'\dot m_{\mathrm{salt,charger}}','Salt flow from cold to hot tank through the storage charger'),
     (r'\dot m_{\mathrm{salt,preheater}}','Salt flow from hot to cold tank through the feedwater preheater'),
     (r'\dot m_{\mathrm{salt,max}}','Maximum permitted salt mass flow rate'),
     (r'T_{\mathrm{salt,hot}},\ T_{\mathrm{charger,out}}','Hot-tank and charging heat-exchanger outlet temperatures'),
     (r'c_{p,\mathrm{salt}}','Molten-salt specific heat'),
     (r'UA_{\mathrm{feedwater\ preheater}}','Feedwater-preheater heat-transfer conductance'),
     (r'\dot Q_{\mathrm{feedwater\ preheater}}','Heat transferred from salt to water'),
     (r'N,\ \Delta T','Exchanger segment count and local fluid temperature difference')],
    [(r'\dot Q_{\mathrm{source,base}},\ A_{\mathrm{source}},\ P_{\mathrm{source}}','Baseline heat rate, sinusoidal amplitude, and period'),
     (r'f_{\mathrm{He,charge}}(t)','Fraction of helium flow actually sent to the storage charger'),
     (r'f_{\mathrm{He,charge,max}}','Maximum permitted helium diversion fraction'),
     (r'\dot m_{\mathrm{He,total}}','Total circulating helium mass flow rate'),
     (r'C_{\mathrm{He,charge}},\ C_{\mathrm{salt,charge}}','Flow heat-capacity rates (mass flow × specific heat)'),
     (r'UA_{\mathrm{storage\ charger}}','Storage-charger heat-transfer conductance'),
     (r'\Delta T_{\mathrm{in}}','Helium minus salt inlet temperature'),
     (r'\dot Q_{\mathrm{storage\ charger}}','Heat transferred from helium to salt'),
     (r'\dot Q_{\mathrm{target}}','Target total heat delivered to water'),
     (r'\dot Q_{\mathrm{steam\ generator}},\ \dot Q_{\mathrm{feedwater\ preheater}}','Heat reaching water from the two exchangers')],
    [(r'P_{\mathrm{boiler}},\ P_{\mathrm{condenser}}','High and low Rankine-cycle pressures'),
     (r'h_{\mathrm{state\,1}},\ h_{\mathrm{state\,2}}','Turbine inlet and outlet enthalpy'),
     (r'h_{\mathrm{state\,3}},\ h_{\mathrm{state\,4}}','Pump inlet and outlet enthalpy'),
     (r'h_{\mathrm{state\,2s}},\ h_{\mathrm{state\,4s}}','Isentropic turbine and pump outlet enthalpy'),
     (r'\eta_{\mathrm{turbine}},\ \eta_{\mathrm{pump}}','Turbine and pump isentropic efficiencies'),
     (r'\dot m_{\mathrm{water}}','Rankine water mass flow rate'),
     (r'\dot W_{\mathrm{pump}},\ \dot W_{\mathrm{turbine}}','Pump shaft input and turbine shaft output'),
     (r'\eta_{\mathrm{generator}},\ \eta_{\mathrm{motor}}','Generator and pump-motor efficiencies'),
     (r'\dot W_{\mathrm{electric}}','Net electrical power')],
    [(r'\dot Q_{\mathrm{steam}}','Total heat delivered to Rankine water'),
     (r'\dot Q_{\mathrm{feedwater\ preheater}},\ \dot Q_{\mathrm{steam\ generator}}','Heat from salt and helium transferred to water'),
     (r'\dot m_{\mathrm{water}}','Rankine water mass flow rate'),
     (r'h_{\mathrm{state\,4}},\ h_{\mathrm{after\ preheater}},\ h_{\mathrm{state\,1}}','Pump-outlet, preheater-outlet, and turbine-inlet enthalpies'),
     (r'\dot W_{\mathrm{turbine}},\ \dot W_{\mathrm{pump}}','Turbine shaft output and pump shaft input'),
     (r'\eta_{\mathrm{generator}},\ \eta_{\mathrm{motor}}','Generator and pump-motor efficiencies'),
     (r'\dot W_{\mathrm{electric}}','Net electrical power'),
     (r'E_{\mathrm{electric}},\ t_{\mathrm{final}}','Total electrical energy and simulation duration')],
]

# %% Run metrics and mission checks
STAGE_METRICS = {
    0: [('steam_heat_kW','Mean heat to steam','kW'),('energy_kWh','Electrical energy','kWh')],
    1: [('direct_heat_kW','Mean steam-generator heat','kW'),('steam_inlet_C','Steam inlet temperature','°C'),('energy_kWh','Electrical energy','kWh')],
    2: [('steam_heat_kW','Mean heat to steam','kW'),('discharge_heat_kW','Mean feedwater-preheater heat','kW'),('hot_salt_final_kg','Hot salt left','kg'),('operating_s','Operating duration','s')],
    3: [('charge_heat_kW','Mean storage-charger heat','kW'),('steam_variation_kW','Steam-heat variation','kW'),('energy_kWh','Electrical energy','kWh')],
    4: [('pump_shaft_kW','Pump shaft input while running','kW'),('turbine_shaft_kW','Turbine output while running','kW'),('energy_kWh','Electrical energy','kWh')],
    5: [('energy_kWh','Electrical energy','kWh'),('steam_heat_kW','Mean steam heat','kW'),('operating_s','Turbine operating time','s')],
}
THRESHOLDS = { 'steam_heat_kW':0.25,'steam_inlet_C':1.0,'energy_kWh':0.05,
    'discharge_heat_kW':0.3,'charge_heat_kW':0.3,'direct_heat_kW':0.3,'steam_variation_kW':0.2,
    'operating_s':2.5,'hot_salt_final_kg':1.0,
    'pump_shaft_kW':0.01,'pump_motor_kW':0.01,'turbine_shaft_kW':0.1 }


def kwh(r):
    t=np.asarray(r['t'],float)
    w=np.asarray(r['cycle_electric_W'],float)
    return float(np.trapezoid(np.nan_to_num(w,nan=0,posinf=0,neginf=0),t)/3.6e6)


def _mean(r,key,scale=1.0):
    a=np.asarray(r[key],float)
    a=a[np.isfinite(a)]
    return float(a.mean()/scale) if len(a) else float('nan')


def _operating_mean(r,key,scale=1.0):
    """Mean of the *calculated* running state, excluding trip/off samples."""
    values=np.asarray(r[key],float)
    running=np.asarray(r['operating_status'])=='OK'
    mask=running & np.isfinite(values)
    return float(np.mean(values[mask])/scale) if np.any(mask) else float('nan')


def _finite_or_none(value):
    """JSON-safe calculated value. No running cycle means unavailable, not zero."""
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if np.isfinite(value) else None


def _finite(value):
    return _finite_or_none(value) is not None


def metrics(r, cfg=None):
    power=np.asarray(r['cycle_electric_W'],float)/1000
    power=power[np.isfinite(power)&(power>0)]
    duration=float(r['rankine_trip_time_s']) if r.get('rankine_trip_time_s') is not None else float(r['completed_duration_s'])
    pump_shaft=_operating_mean(r,'feedpump_shaft_W',1000)
    turbine_shaft=_operating_mean(r,'turbine_shaft_W',1000)
    motor_eff=float(cfg['eta_feedpump_motor']) if cfg else Plant().eta_feedpump_motor
    water_flow=float(cfg['water_flow_kg_s']) if cfg else float('nan')
    raw=dict(energy_kWh=kwh(r),operating_s=duration,
        steam_heat_kW=_mean(r,'Qsteam',1000),
        direct_heat_kW=_mean(r,'Qdirect',1000),
        charge_heat_kW=_mean(r,'Qcharge',1000),
        discharge_heat_kW=_mean(r,'Qdischarge',1000),
        steam_variation_kW=float(np.nanstd(r['Qsteam'])/1000),
        steam_inlet_C=_mean(r,'steam_T1_K')-273.15,
        hot_salt_final_kg=float(r['hot_salt_kg'][-1]),
        hot_salt_initial_kg=float(r['hot_salt_kg'][0]),
        electric_kW=_mean(r,'cycle_electric_W',1000),
        electric_running_kW=_operating_mean(r,'cycle_electric_W',1000),
        pump_shaft_kW=pump_shaft,
        pump_motor_kW=pump_shaft/motor_eff,
        pump_specific_kJ_kg=pump_shaft/water_flow if water_flow>0 else float('nan'),
        turbine_shaft_kW=turbine_shaft,
        electric_std_kW=float(np.std(power)) if len(power) else float('nan'),
        trip=r.get('rankine_trip_reason'),
        thermal_limit=r.get('thermal_limit'),
        completed_s=float(r['completed_duration_s']),
        requested_s=float(r['requested_duration_s']))
    return {k: (_finite_or_none(v) if isinstance(v,(int,float,np.number)) and not isinstance(v,bool) else v)
            for k,v in raw.items()}


def config_for(i,chosen):
    cfg=asdict(Plant())
    cfg.update(profile=TASKS[i]['profile'],simulation_duration_s=1600.0,
        continue_thermal_after_trip=True)
    if i==1:
        cfg.update(max_helium_charge_fraction=0.0,desired_steam_heat_kW=270.0)
    if i==2:
        cfg.update(ramp_target_kW=245.0,source_base_kW=293.5,
            desired_steam_heat_kW=300.0,salt_mass_kg=600,
            initial_hot_fraction=.20,simulation_duration_s=2800.0)
    if i==3:
        cfg.update(source_amplitude_kW=50.0,source_base_kW=293.5)
    if i==5:
        cfg.update(source_amplitude_kW=50.0,source_base_kW=293.5)
    cfg.update(chosen)
    return cfg


def effect_deltas(index,records):
    """Return visible physics effects, not just changed slider counts."""
    if len(records)<2:return []
    current,prior=records[-1],records[-2]
    changes=[]
    for key,label,unit in STAGE_METRICS[index]:
        a=prior.get('metrics',{}).get(key)
        b=current.get('metrics',{}).get(key)
        if a is None or b is None or not np.isfinite(a) or not np.isfinite(b): continue
        changes.append(dict(key=key,label=label,unit=unit,before=float(a),after=float(b),delta=float(b-a),
           meaningful=abs(b-a)>=THRESHOLDS.get(key,.1)))
    return changes


def comparison_valid(index,records):
    if index==0:return len(records)>0
    if len(records)<2:return False
    a,b=records[-2]['params'],records[-1]['params']
    adjustable={1:('helium_flow_kg_s','UA_direct_W_K','water_flow_kg_s'),
                2:('initial_hot_fraction','salt_mass_kg','max_salt_flow_kg_s','UA_discharge_W_K'),
                3:('desired_steam_heat_kW','max_helium_charge_fraction','UA_charge_W_K'),
                4:('boiler_pressure_Pa','condenser_pressure_Pa','water_flow_kg_s','eta_turbine','eta_pump'),
                5:('desired_steam_heat_kW','max_helium_charge_fraction','helium_flow_kg_s',
                   'max_salt_flow_kg_s','water_flow_kg_s','boiler_pressure_Pa','condenser_pressure_Pa')}.get(index,())
    changed=any(not np.isclose(float(a[k]),float(b[k]),atol=1e-12,rtol=1e-12) for k in adjustable)
    physical_deltas=effect_deltas(index,records)
    if index==4:
        changed_boiler=not np.isclose(a['boiler_pressure_Pa'],b['boiler_pressure_Pa'],rtol=1e-12,atol=1e-12)
        same_condenser=np.isclose(a['condenser_pressure_Pa'],b['condenser_pressure_Pa'],rtol=1e-12,atol=1e-12)
        same_flow=np.isclose(a['water_flow_kg_s'],b['water_flow_kg_s'],rtol=1e-12,atol=1e-12)
        return bool(changed_boiler and same_condenser and same_flow and
                    any(d['meaningful'] for d in physical_deltas
                        if d['key'] in ('pump_shaft_kW','pump_motor_kW')))
    return changed and any(d['meaningful'] for d in physical_deltas)


def metric_table(index,history):
    rows=[]
    for j,r in enumerate(history):
        m=r['metrics'];row={'Run':j+1}
        for key,label,unit in STAGE_METRICS[index]:
            v=m.get(key)
            row[label + ' (' + unit + ')']=round(float(v),2) if v is not None and np.isfinite(v) else '—'
        row['Turbine']='OK' if not m.get('trip') else str(m['trip']).replace('_',' ').title()
        rows.append(row)
    return pd.DataFrame(rows)



def pressure_lesson_table(records):
    """Actual pump and turbine duties under each prescribed Rankine operating point."""
    rows=[]
    for i,rec in enumerate(records):
        p=rec['params'];m=rec['metrics']
        def show(key):
            value=m.get(key)
            return round(float(value),4) if value is not None and np.isfinite(value) else None
        rows.append({
            'Run':i+1,
            'Boiler (MPa)':round(p['boiler_pressure_Pa']/1e6,3),
            'Condenser (kPa)':round(p['condenser_pressure_Pa']/1e3,2),
            'Pump ΔP (MPa)':round((p['boiler_pressure_Pa']-p['condenser_pressure_Pa'])/1e6,4),
            'Water flow (kg/s)':round(p['water_flow_kg_s'],4),
            'Specific pump work (kJ/kg)':show('pump_specific_kJ_kg'),
            'Pump shaft input (kW)':show('pump_shaft_kW'),
            'Pump motor input (kW)':show('pump_motor_kW'),
            'Turbine shaft output (kW)':show('turbine_shaft_kW'),
            'Net electrical output (kW)':show('electric_running_kW'),
            'Electrical energy (kWh)':show('energy_kWh'),
            'Turbine status':'TRIPPED' if m.get('trip') else 'OK',
        })
    return pd.DataFrame(rows)


def pressure_lesson_feedback(records):
    if len(records)<2:return None
    a,b=records[-2],records[-1]
    ap,bp=a['params'],b['params']
    changed=[k for k in ('boiler_pressure_Pa','condenser_pressure_Pa','water_flow_kg_s')
             if not np.isclose(ap[k],bp[k],rtol=1e-12,atol=1e-12)]
    if len(changed)!=1:
        return 'For a clean cause-and-effect test, change **one** pressure control at a time and hold water flow fixed.'
    label={'boiler_pressure_Pa':'Boiler pressure','condenser_pressure_Pa':'Condenser pressure',
           'water_flow_kg_s':'Water flow'}[changed[0]]
    old=a['metrics'].get('pump_shaft_kW',float('nan'))
    new=b['metrics'].get('pump_shaft_kW',float('nan'))
    if not _finite(old) or not _finite(new):
        return f'{label} changed, but the pump-work comparison is unavailable because the cycle did not run at both operating points. Check the trip warning.'
    pump_change=new-old
    net_a=a['metrics'].get('electric_running_kW',float('nan'))
    net_b=b['metrics'].get('electric_running_kW',float('nan'))
    comparison=(f' Net electrical power changed by **{net_b-net_a:+.3f} kW** (while running).'
                if _finite(net_a) and _finite(net_b) else '')
    return (f'{label} changed; calculated pump shaft work changed by **{pump_change:+.3f} kW**.'
            +comparison+' Net power also depends on the turbine enthalpy drop, not just pump consumption.')



# %% Mission navigation and directions
if 'missions' not in st.session_state:
    st.session_state.missions=load_progress()
state=st.session_state.missions
idx=min(int(state['current']),int(state['unlocked']))
task=TASKS[idx]
all_records=state['records'].setdefault(str(idx),[])
active_revision=PRESSURE_LESSON_REVISION if idx==4 else REVISION
records=[r for r in all_records if r.get('revision')==active_revision]

st.markdown('''<div class="guide-header"><div><span class="chapter-kicker">GUIDED THERMODYNAMICS LAB</span><h2>Maximize energy within limits.</h2><p>Predict → change one condition → simulate → observe the effect.</p></div><div class="guide-step">CHAPTER %02d / %02d</div></div>'''%(idx+1,len(TASKS)),unsafe_allow_html=True)
st.progress(len(state['completed'])/len(TASKS),text=f"{len(state['completed'])} of {len(TASKS)} experiments completed")
nav1,nav2=st.columns([.7,.3])
with nav1:
    seen=[f"{'✓ ' if j in state['completed'] else ''}{j+1}. {t['title']}" for j,t in enumerate(TASKS[:state['unlocked']+1])]
    selected=st.selectbox('Current or completed experiment',range(len(seen)),format_func=lambda j:seen[j],index=idx)
    if selected!=idx:
        state['current']=int(selected);save_progress(state);st.rerun()
with nav2:
    with st.popover('Your progress · help'):
        st.caption('Run summaries remain saved on this computer after refresh. Old mission histories are retained separately from the revised comparisons.')
        st.caption('Progress and experiment inputs are saved locally automatically; there is no need to export files.')
        if len(state['completed'])==len(TASKS):
            if st.checkbox('Restart missions from the beginning?',key='restart_mission_confirm'):
                if st.button('Confirm restart',key='restart_missions_action'):
                    st.session_state['missions']=restart_with_backup(state)
                    for k in list(st.session_state):
                        if k.startswith(('mission_result_','mission_config_','mission_answer_')): del st.session_state[k]
                    st.rerun()
        if backup_available() and st.button('Restore previous completed progress',key='restore_missions'):
            st.session_state['missions']=restore_backup();st.rerun()

st.markdown(f"""<div class="guide-task">
<div class="chapter-kicker">{task['title']}</div>
<h3 style="font-size:24px;margin:8px 0 12px">Directions</h3>
<p style="font-size:18px;line-height:1.55;margin:0 0 14px">{task['prompt']}</p>
<div class="guide-objective" style="font-size:17px;line-height:1.55"><b>Objective:</b> {task['objective']}</div>
</div>""", unsafe_allow_html=True)

with st.expander('Equations for this experiment', expanded=True):
    for equation in EQUATIONS[idx]: st.latex(equation)
    st.markdown('**Symbols in these equations**')
    symbol_lines=['| Symbol | Meaning |', '|:---|:---|']
    symbol_lines.extend(f'| ${latex}$ | {meaning} |' for latex, meaning in MISSION_SYMBOLS[idx])
    st.markdown('\n'.join(symbol_lines))

# %% Mission operating controls
base=config_for(idx,{})
last_cfg=records[-1]['params'] if records else base
chosen={}
st.markdown('##### Change the operating conditions')
st.caption('Sliders start with your latest inputs. Choose a saved run below to see its results.')
with st.form(f'mission_form_{idx}'):
    if idx==0:
        st.info('Run the starting system to see its results.')
    elif idx==1:
        c1,c2,c3=st.columns(3)
        with c1:
            chosen['helium_flow_kg_s']=st.slider('Helium mass flow rate (kg/s)',.55,.75,float(last_cfg['helium_flow_kg_s']),.05,key=f'm{idx}_hflow')
        with c2:
            chosen['UA_direct_W_K']=st.slider('Steam-generator conductance UA (W/K)',2100,4400,int(last_cfg['UA_direct_W_K']),100,key=f'm{idx}_UA')
        with c3:
            chosen['water_flow_kg_s']=st.slider('Water/steam mass flow rate (kg/s)',.080,.100,float(last_cfg['water_flow_kg_s']),.002,format='%.3f',key=f'm{idx}_waterflow')
        st.caption('Change one input per run to see which result it changes.')
    elif idx==2:
        c1,c2=st.columns(2)
        with c1:
            chosen['initial_hot_fraction']=st.slider('Initial hot-tank salt mass (%)',20,80,int(last_cfg['initial_hot_fraction']*100),5,key=f'm{idx}_hot')/100
        with c2:
            chosen['salt_mass_kg']=st.slider('Total salt mass (kg)',600,3500,int(last_cfg['salt_mass_kg']),100,key=f'm{idx}_saltmass')
        c3,c4=st.columns(2)
        with c3:
            chosen['max_salt_flow_kg_s']=st.slider('Maximum salt mass flow rate (kg/s)',.35,1.20,float(last_cfg['max_salt_flow_kg_s']),.05,key=f'm{idx}_sflow')
        with c4:
            chosen['UA_discharge_W_K']=st.slider('Feedwater-preheater conductance UA (W/K)',1500,4000,int(last_cfg['UA_discharge_W_K']),100,key=f'm{idx}_storageua')
        st.caption('Compare how much heat the salt can supply and how long it lasts.')
    elif idx==3:
        c1,c2=st.columns(2)
        with c1:
            chosen['desired_steam_heat_kW']=st.slider('Target heat delivery to water (kW)',270.0,300.0,float(last_cfg['desired_steam_heat_kW']),2.5,key=f'm{idx}_target')
        with c2:
            chosen['max_helium_charge_fraction']=st.slider('Maximum helium diversion to storage charger (%)',0,40,int(last_cfg['max_helium_charge_fraction']*100),5,key=f'm{idx}_charge')/100
        chosen['UA_charge_W_K']=st.slider('Storage-charger conductance UA (W/K)',1200,3200,int(last_cfg['UA_charge_W_K']),100,key=f'm{idx}_chargeua')
        st.caption('The storage charger only runs when the controller calls for charging.')
    elif idx==4:
        st.caption('**First comparison:** change boiler pressure only. Keep condenser pressure and water flow unchanged so you can isolate the pump pressure rise.')
        c1,c2,c3=st.columns(3)
        with c1:
            chosen['boiler_pressure_Pa']=st.slider('Boiler pressure (MPa)',3.0,6.0,float(last_cfg['boiler_pressure_Pa']/1e6),.25,key=f'm{idx}_ph')*1e6
        with c2:
            chosen['condenser_pressure_Pa']=st.slider('Condenser pressure (kPa)',25.,50.,float(last_cfg['condenser_pressure_Pa']/1000),5.,key=f'm{idx}_pl')*1000
        with c3:
            chosen['water_flow_kg_s']=st.slider('Water/steam mass flow rate (kg/s)',.080,.100,float(last_cfg['water_flow_kg_s']),.002,format='%.3f',key=f'm{idx}_wf')
        ec1,ec2=st.columns(2)
        with ec1:
            chosen['eta_turbine']=st.slider('Turbine isentropic efficiency',.80,.90,float(last_cfg['eta_turbine']),.01,key=f'm{idx}_et')
        with ec2:
            chosen['eta_pump']=st.slider('Pump isentropic efficiency',.75,.90,float(last_cfg['eta_pump']),.01,key=f'm{idx}_ep')
        st.caption('Change only boiler pressure for your first comparison.')
    else:
        c1,c2,c3=st.columns(3)
        with c1:
            chosen['helium_flow_kg_s']=st.slider('Helium mass flow rate (kg/s)',.55,.75,float(last_cfg['helium_flow_kg_s']),.05,key=f'm{idx}_hflow')
            chosen['max_salt_flow_kg_s']=st.slider('Maximum salt mass flow rate (kg/s)',.35,1.20,float(last_cfg['max_salt_flow_kg_s']),.05,key=f'm{idx}_sflow')
            chosen['max_helium_charge_fraction']=st.slider('Maximum helium diversion to storage charger (%)',0,40,int(last_cfg['max_helium_charge_fraction']*100),5,key=f'm{idx}_charge')/100
        with c2:
            chosen['desired_steam_heat_kW']=st.slider('Target heat delivery to water (kW)',270.0,300.0,float(last_cfg['desired_steam_heat_kW']),2.5,key=f'm{idx}_target')
            chosen['water_flow_kg_s']=st.slider('Water/steam mass flow rate (kg/s)',.080,.100,float(last_cfg['water_flow_kg_s']),.002,format='%.3f',key=f'm{idx}_wf')
        with c3:
            chosen['boiler_pressure_Pa']=st.slider('Boiler pressure (MPa)',3.0,6.0,float(last_cfg['boiler_pressure_Pa']/1e6),.25,key=f'm{idx}_ph')*1e6
            chosen['condenser_pressure_Pa']=st.slider('Condenser pressure (kPa)',25.,50.,float(last_cfg['condenser_pressure_Pa']/1000),5.,key=f'm{idx}_pl')*1000
        st.caption('Compare electrical energy over the same heat-input history and duration.')
    go=st.form_submit_button('▶ Run experiment',type='primary',use_container_width=True)

# %% Run history, results, and plots
cache_key=f'mission_result_cache_{active_revision}_{idx}'
if cache_key not in st.session_state: st.session_state[cache_key]={}
run_cache=st.session_state[cache_key]
selection_key=f'mission_inspect_run_{active_revision}_{idx}'
if go:
    try:
        cfg=config_for(idx,chosen)
        with st.spinner('Solving thermodynamic states and transient energy balances…'):
            result=run_option3(Plant(**cfg))
        m=metrics(result,cfg)
        all_records.append({'revision':active_revision,'params':cfg,'metrics':m})
        save_progress(state)
        records=[entry for entry in all_records if entry.get('revision')==active_revision]
        run_cache[len(records)-1]=result
        st.session_state[selection_key]=len(records)-1
    except Exception as exc:
        st.error(f'Simulation could not complete: {exc}')

res=None
config=None
if records:
    selected_run=st.selectbox('Inspect saved run and its plots',list(range(len(records))),
        index=len(records)-1,
        format_func=lambda j: f'Run {j+1} · {records[j]["metrics"].get("energy_kWh",0):.2f} kWh'
                              + (' · turbine trip' if records[j]['metrics'].get('trip') else ''),
        key=selection_key)
    config=records[selected_run]['params']
    res=run_cache.get(selected_run)
    if res is None:
        try:
            with st.spinner('Restoring the selected experiment from its saved conditions…'):
                res=run_option3(Plant(**config))
            run_cache[selected_run]=res
        except Exception as exc:
            st.warning(f'Could not restore the selected experiment: {exc}')

if res is not None and config is not None:
    plant(result=res,params=dict(config,_mission_focus=task['focus']),benchmark=None)
    m=records[selected_run]['metrics']
    fields=STAGE_METRICS[idx]
    cols=st.columns(len(fields))
    for col,(key,label,unit) in zip(cols,fields):
        x=m.get(key,float('nan'))
        col.metric(label, f'{x:,.2f} {unit}' if _finite(x) else '—')
    if m['trip']:
        st.warning(f"Selected run {selected_run+1}: turbine tripped: {m['trip'].replace('_',' ').lower()}. This is a calculated operating limit, not a successful design.")
    if idx==4 and not _finite(m.get('pump_shaft_kW')):
        st.info('No valid turbine-running samples at this operating point, so running pump and turbine work are unavailable—not zero. This is an infeasible comparison point. Try lowering boiler pressure or water flow, then compare two runs that operate successfully.')
    if idx==4:
        st.markdown('**Pressure → pump work → electricity (actual calculated results)**')
        st.dataframe(pressure_lesson_table(records),hide_index=True,use_container_width=True)
        st.caption('Pump and turbine powers are means **while the turbine is operating**. Net electricity subtracts pump motor draw from generator electrical output. A tripped cycle may produce no valid operating average.')
        message=pressure_lesson_feedback(records)
        if message:st.info(message)
    if records:
        st.markdown('**Run history · actual input settings and calculated results**')
        st.dataframe(run_summary_table(idx,records,STAGE_METRICS),hide_index=True,use_container_width=True)
        if len(records)>=2:
            st.caption('Differences and mission completion refer to the **two most recent** runs. Selecting an earlier run changes the playback and plots, not the comparison criterion.')
        effects=effect_deltas(idx,records)
        if effects:
            st.markdown(' · '.join(f"**{e['label']}: {e['delta']:+.2f} {e['unit']}**" for e in effects))
        if len(records)>=2 and not comparison_valid(idx,records):
            if idx==4:
                st.info('To complete the pressure lesson, compare two runs that change **only boiler pressure**, keeping condenser pressure and water flow fixed. The calculated pump work must measurably change.')
            else:
                st.info('The last change did not cause a large enough physical response under these conditions. Try a larger adjustment, or a different unlocked control. The app will not credit a change that only moves a slider.')
        elif len(records)>=2:
            st.success('A measurable physical change was detected. Compare the trends and answer the concept question.')
    with st.expander('Time histories · select variables and compare plots',expanded=True):
        st.caption(f"Plots below belong to **selected Run {selected_run+1}**. All curves come from that run's actual solver output; you can switch runs using the selector above. Only variables connected to this mission's equations and controls are offered.")
        allowed=STAGE_VARIABLES[idx]
        count_key=f'mission_plot_count_{idx}'
        if count_key not in st.session_state: st.session_state[count_key]=2
        cadd,cremove,_=st.columns([1,1,3])
        with cadd:
            if st.button('＋ Add plot',key=f'mission_add_plot_{idx}',disabled=st.session_state[count_key]>=4):
                st.session_state[count_key]+=1
        with cremove:
            if st.button('− Remove plot',key=f'mission_del_plot_{idx}',disabled=st.session_state[count_key]<=1):
                st.session_state[count_key]-=1
        selected_plot_variables=[]
        for first in range(0,st.session_state[count_key],2):
            cols=st.columns(2,gap='medium')
            for offset,col in enumerate(cols):
                j=first+offset
                if j>=st.session_state[count_key]:break
                with col:
                    defaults=PRESET[idx][j] if j < len(PRESET[idx]) else [allowed[min(j,len(allowed)-1)]]
                    picked=st.multiselect(f'Plot {j+1} · variables',allowed,default=defaults,
                                         key=f'mission_plot_{idx}_{j}',max_selections=3)
                    if picked is None:picked=defaults
                    if not picked:
                        st.caption('Choose a variable to show this plot.')
                        continue
                    if len({VARIABLES[name].unit for name in picked})!=1:
                        st.warning('Different units need different plots.')
                        continue
                    try:
                        st.plotly_chart(make_plot(res,config,picked,height=375),use_container_width=True)
                        selected_plot_variables.extend(name for name in picked if name not in selected_plot_variables)
                    except (ImportError,ValueError,KeyError) as exc:
                        st.warning(f'Plot unavailable: {exc}')
        with st.expander('Data for chosen curves',expanded=False):
            if selected_plot_variables:
                try:st.dataframe(plot_table(res,config,selected_plot_variables),hide_index=True,use_container_width=True,height=250)
                except (ImportError,ValueError,KeyError) as exc:st.warning(f'Table unavailable: {exc}')
        with st.expander('Variable against variable · explore physical relationships',expanded=False):
            st.caption('For this selected run, compare two calculated quantities directly instead of plotting each against time. Color shows time; this is a response plot, not evidence of causation.')
            xcol,ycol=st.columns(2)
            with xcol:xname=st.selectbox('Horizontal quantity',allowed,index=0,key=f'mission_pair_x_{idx}')
            with ycol:yname=st.selectbox('Vertical quantity',allowed,index=min(1,len(allowed)-1),key=f'mission_pair_y_{idx}')
            if xname!=yname:
                try:st.plotly_chart(relationship_plot(res,config,xname,yname),use_container_width=True)
                except (ImportError,ValueError,KeyError) as exc:st.warning(f'Plot unavailable: {exc}')
            else:st.caption('Choose different quantities.')
    if len(records)>=2:
        with st.expander('Across runs · how changing an input affects a result',expanded=True):
            st.caption('Each point is a separate experiment. Change one input at a time for a meaningful cause-and-effect comparison; the curve simply connects your tested designs.')
            a,b=st.columns(2)
            with a:choice_x=st.selectbox('Input condition', [k for k,_,_ in INPUTS[idx]],
                  format_func=lambda k:next(label for key,label,_ in INPUTS[idx] if key==k),
                  key=f'mission_response_input_{idx}')
            with b:choice_y=st.selectbox('Calculated output',[key for key,_,_ in STAGE_METRICS[idx]],
                  format_func=lambda k:next(label+' ('+unit+')' for key,label,unit in STAGE_METRICS[idx] if key==k),
                  key=f'mission_response_output_{idx}')
            y_label=next(label+' ('+unit+')' for key,label,unit in STAGE_METRICS[idx] if key==choice_y)
            st.plotly_chart(response_figure(idx,records,choice_x,choice_y,y_label),use_container_width=True)
            xvals=[float(rec['params'][choice_x]) for rec in records]
            if np.ptp(xvals)<1e-12:
                st.caption('This input has not changed across the saved runs; try varying it while keeping other inputs fixed.')

# %% Concept check and completion
if records:
    st.markdown('##### Concept check')
    reply=st.radio(task['question'],task['choices'],key=f'mission_answer_v{active_revision}_{idx}',index=None)
    comparable=comparison_valid(idx,records)
    feasible=True
    if idx==5:
        firstE=records[0]['metrics']['energy_kWh']
        feasible=any(r['metrics'].get('trip') is None and r['metrics'].get('thermal_limit') is None and r['metrics'].get('completed_s',0)>=r['metrics'].get('requested_s',float('inf'))-1e-6 and r['metrics']['energy_kWh']>=firstE+0.05 for r in records[1:])
    if reply is not None:
        if reply==task['answer'] and comparable and feasible:
            st.success('Correct. You have demonstrated the required physical effect.')
            if idx not in state['completed']:state['completed'].append(idx)
            state['unlocked']=max(state['unlocked'],min(idx+1,len(TASKS)-1))
            save_progress(state)
            if idx<len(TASKS)-1 and st.button('Continue to next investigation →',type='primary',key=f'mission_continue_{idx}'):
                state['current']=idx+1;save_progress(state);st.rerun()
            elif idx==len(TASKS)-1:
                st.success('All missions complete. You can now compare your own designs in Free Play.')
        elif reply!=task['answer']:
            st.info('Check the displayed governing equations and try again.')
        elif not comparable:
            st.info('Change boiler pressure alone and verify the change in pump work.' if idx==4
                    else 'Run two different settings that measurably change the output shown above.')
        elif not feasible:
            st.info('For the final challenge, find a feasible run producing at least 0.05 kWh more than your first trial.')
else:
    st.caption('Start by running the model. The schematic replays saved results; Play is not a substitute for a new calculation.')
