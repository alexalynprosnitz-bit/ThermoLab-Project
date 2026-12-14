#Comparison mode
#allows side by comparison of runs saved in freeplay

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from thermolab.case_store import load_cases, label, remove_case
from thermolab.freeplay_plots import build_comparison_plot
from thermolab.freeplay_plots import VARIABLES

st.markdown('''<div class="guide-header"><div><span class="chapter-kicker">COMPARISON LAB</span><h2>Compare operating conditions and results</h2><p>Compare two saved Free Play simulations using the original calculated states and energy flows.</p></div><div class="guide-step">CASE A  vs  CASE B</div></div>''',unsafe_allow_html=True)
cases=load_cases()
if len(cases)<2:
    st.info(f'{len(cases)} saved simulation(s). Run Free Play with two sets of operating conditions to compare the results. Save and name two runs in Free Play to compare them.')
    st.page_link('thermolab/freeplay_app.py', label='Open Free Play', icon='⚡')
    st.stop()

names={c['id']:label(c) for c in cases}
left,right=st.columns(2)
with left:
    ida=st.selectbox('Case A',list(names),index=max(0,len(cases)-2),format_func=lambda i:names[i],key='compare_ida')
with right:
    idb=st.selectbox('Case B',list(names),index=len(cases)-1,format_func=lambda i:names[i],key='compare_idb')
a=next(c for c in cases if c['id']==ida)
b=next(c for c in cases if c['id']==idb)
if ida==idb:
    st.warning('Choose two different runs for a useful comparison.')

catalog={
    'Entire plant':[
        ('Total electrical energy','electricity_kWh','kWh'),('Mean electrical power','electric_mean_kW','kW'),
        ('Mean heat input to helium','helium_input_kW','kW'),('Mean total heat delivered to Rankine water','steam_heat_kW','kW'),
        ('Rankine electrical efficiency (energy basis)','thermal_eff_pct','%'),
        ('Source-to-electric efficiency (energy basis)','overall_eff_pct','%'),
        ('Turbine operating time','operating_duration_s','s'),('Minimum turbine exhaust quality','turbine_quality_min','fraction')],
    'Heat source & helium':[
        ('Mean heat input to helium','helium_input_kW','kW'),
        ('Mean steam-generator heat transfer','direct_heat_kW','kW'),
        ('Mean storage-charger heat transfer','charge_heat_kW','kW'),
        ('Final helium temperature','helium_final_C','°C'),
        ('Helium energy-balance residual','helium_balance_residual_J','J')],
    'Steam generator':[
        ('Mean steam-generator heat transfer','direct_heat_kW','kW'),
        ('Mean total heat delivered to Rankine water','steam_heat_kW','kW'),
        ('Mean turbine inlet temperature (state 1)','turbine_inlet_C','°C'),
        ('Mean electrical power','electric_mean_kW','kW')],
    'Molten-salt storage':[
        ('Mean storage-charger heat transfer','charge_heat_kW','kW'),
        ('Mean feedwater-preheater heat transfer','discharge_heat_kW','kW'),
        ('Final hot-tank salt mass','hot_tank_final_kg','kg'),
        ('Final hot-tank temperature','hot_tank_final_C','°C'),
        ('Final cold-tank temperature','cold_tank_final_C','°C')],
    'Feedwater preheater':[
        ('Mean feedwater-preheater heat transfer','discharge_heat_kW','kW'),
        ('Mean total heat delivered to Rankine water','steam_heat_kW','kW'),
        ('Mean turbine inlet temperature (state 1)','turbine_inlet_C','°C')],
    'Turbine & generator':[
        ('Total electrical energy','electricity_kWh','kWh'),
        ('Mean electrical power','electric_mean_kW','kW'),
        ('Mean turbine shaft power','turbine_shaft_kW','kW'),
        ('Minimum turbine exhaust quality','turbine_quality_min','fraction'),
        ('Rankine electrical efficiency (energy basis)','thermal_eff_pct','%'),
        ('Turbine operating time','operating_duration_s','s')],
    'Condenser':[
        ('Mean condenser heat rejection','condenser_reject_kW','kW'),
        ('Mean turbine exhaust temperature (state 2)','turbine_exhaust_C','°C'),
        ('Turbine operating time','operating_duration_s','s')],
    'Feedwater pump':[
        ('Mean feedwater-pump shaft power','pump_shaft_kW','kW'),
        ('Mean pump outlet temperature (state 4)','feedpump_out_C','°C'),
        ('Mean electrical power','electric_mean_kW','kW')],
}
selector=st.selectbox('Component / subsystem to compare',list(catalog),key='compare_component')
rows=[]
for display,key,unit in catalog[selector]:
    va=a['metrics'].get(key)
    vb=b['metrics'].get(key)
    rows.append({'Quantity':display,'Case A':f'{va:.3f}' if va is not None else 'N/A',
                 'Case B':f'{vb:.3f}' if vb is not None else 'N/A',
                 'Change (B − A)':f'{vb-va:+.3f}' if va is not None and vb is not None else '—',
                 'Units':unit})
st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)

# Show precise design choices, avoiding false implications from mismatched inputs.
with st.expander('Show input settings for both runs',expanded=False):
    fields=[
        ('Heat-input pattern','profile','',1),
        ('Q̇ entering helium · baseline','source_base_kW','kW',1),
        ('Final heat rate (ramp)','ramp_target_kW','kW',1),
        ('Ramp start','ramp_start_s','s',1),
        ('Ramp duration','ramp_duration_s','s',1),
        ('Heat-rate amplitude (sinusoidal)','source_amplitude_kW','kW',1),
        ('Oscillation period','period_s','s',1),
        ('Total salt mass','salt_mass_kg','kg',1),
        ('Initial hot-tank salt mass','initial_hot_fraction','%',100),
        ('Maximum salt mass flow rate','max_salt_flow_kg_s','kg/s',1),
        ('Maximum helium diversion to storage charger','max_helium_charge_fraction','%',100),
        ('Steam/water mass flow rate','water_flow_kg_s','kg/s',1),
        ('Boiler pressure','boiler_pressure_Pa','MPa',1e-6),
        ('Condenser pressure','condenser_pressure_Pa','kPa',1e-3),
        ('Target heat delivery to Rankine water','desired_steam_heat_kW','kW',1),
        ('Helium mass flow rate','helium_flow_kg_s','kg/s',1),
        ('Steam-generator thermal conductance, UA','UA_direct_W_K','W/K',1),
        ('Storage-charger thermal conductance, UA','UA_charge_W_K','W/K',1),
        ('Feedwater-preheater thermal conductance, UA','UA_discharge_W_K','W/K',1),
        ('Turbine isentropic efficiency','eta_turbine','fraction',1),
        ('Pump isentropic efficiency','eta_pump','fraction',1),
        ('Simulation duration','simulation_duration_s','s',1),
    ]
    def input_value(config,key,factor):
        val=config.get(key)
        return round(float(val)*factor,4) if isinstance(val,(int,float,np.number)) else val if val is not None else 'N/A'
    st.dataframe(pd.DataFrame([{'Input':name,'Case A':input_value(a['config'],key,factor),
                                'Case B':input_value(b['config'],key,factor),'Units':unit}
                               for name,key,unit,factor in fields]),hide_index=True,use_container_width=True)
    if a['config']['profile']!=b['config']['profile'] or a['config']['simulation_duration_s']!=b['config']['simulation_duration_s']:
        st.warning('The source profiles or simulated durations differ; comparing the numerical results is possible, but differences cannot be attributed to one component alone.')

st.markdown('##### Build comparison plots · both saved runs on the same axes')
st.caption('Create up to six plots, two per row, just like Free Play. Blue = selected Case A; orange = selected Case B. A plotted variable must use the same units as the others on its axis. Each curve is recalculated from its own saved inputs using the physics solver.')
if 'comparison_plot_count' not in st.session_state:
    st.session_state['comparison_plot_count']=2
coladd,colremove,_=st.columns([1,1,3])
with coladd:
    if st.button('＋ Add comparison plot',key='compare_add_plot',disabled=st.session_state['comparison_plot_count']>=6):
        st.session_state['comparison_plot_count']+=1
with colremove:
    if st.button('− Remove plot',key='compare_remove_plot',disabled=st.session_state['comparison_plot_count']<=1):
        st.session_state['comparison_plot_count']-=1
plot_names={
    'Steam inlet temperature (°C)':'Turbine inlet temperature (state 1, °C)',
    'Steam exhaust temperature (°C)':'Turbine exhaust temperature (state 2, °C)',
    'Steam heating (kW)':'Total heat delivered to Rankine water (kW)',
    'Salt charging (kW)':'Storage-charger heat transfer (kW)',
    'Salt discharging (kW)':'Feedwater-preheater heat transfer (kW)',
    'Helium heat input (kW)':'Heat input to helium (kW)',
    'Water mass flow (kg/s)':'Steam/water mass flow rate (kg/s)',
    'Steam inlet margin above saturation (°C)':'Turbine inlet margin above saturation (°C)',
    'Hot salt inventory (%)':'Hot-tank salt mass (%)',
    'Helium charging fraction (%)':'Helium mass flow diverted to storage charger (%)',
    'Salt charging flow (kg/s)':'Salt flow through storage charger (kg/s)',
    'Salt discharging flow (kg/s)':'Salt flow through feedwater preheater (kg/s)',
}
presets=[['Electrical power (kW)'],['Steam heating (kW)'],['Steam inlet temperature (°C)'],
         ['Hot tank mass (kg)'],['Turbine exhaust quality x₂'],['Helium charging fraction (%)']]
for first in range(0,st.session_state['comparison_plot_count'],2):
    cc=st.columns(2,gap='medium')
    for offset,col in enumerate(cc):
        j=first+offset
        if j>=st.session_state['comparison_plot_count']:break
        with col:
            chosen=st.multiselect(f'Comparison plot {j+1} · variables',list(VARIABLES),
                default=presets[j],key=f'compare_plot_variables_{j}',max_selections=3,
                format_func=lambda name: plot_names.get(name,name))
            if not chosen:
                st.caption('Choose a variable.');continue
            if len({VARIABLES[n].unit for n in chosen})!=1:
                st.warning('Use variables with matching physical units.');continue
            try:
                fig=build_comparison_plot(a,b,chosen)
                for trace in fig.data:
                    for old,new in plot_names.items():
                        if trace.name and trace.name.endswith(' · '+old):
                            trace.name=trace.name[:-len(old)]+new
                            break
                st.plotly_chart(fig,use_container_width=True)
            except Exception as exc:
                st.warning(f'Cannot draw these traces: {exc}')

with st.expander('Across saved designs · input condition vs calculated outcome',expanded=False):
    st.caption('Each marker is one saved Free Play run, not a time-step. Hold other settings (including heat profile and duration) fixed to identify the effect of a single input; otherwise this is an association, not a controlled experiment.')
    input_choices={
        'Q̇ entering helium · baseline (kW)':('source_base_kW',1),
        'Final heat rate (ramp, kW)':('ramp_target_kW',1),
        'Ramp start (s)':('ramp_start_s',1),
        'Ramp duration (s)':('ramp_duration_s',1),
        'Heat-rate amplitude (sinusoidal, kW)':('source_amplitude_kW',1),
        'Oscillation period (s)':('period_s',1),
        'Boiler pressure (MPa)':('boiler_pressure_Pa',1e-6),
        'Condenser pressure (kPa)':('condenser_pressure_Pa',1e-3),
        'Steam/water mass flow rate (kg/s)':('water_flow_kg_s',1),
        'Helium mass flow rate (kg/s)':('helium_flow_kg_s',1),
        'Total salt mass (kg)':('salt_mass_kg',1),
        'Initial hot-tank salt mass (%)':('initial_hot_fraction',100),
        'Maximum salt mass flow rate (kg/s)':('max_salt_flow_kg_s',1),
        'Maximum helium diversion to storage charger (%)':('max_helium_charge_fraction',100),
        'Target heat delivery to Rankine water (kW)':('desired_steam_heat_kW',1),
        'Steam-generator UA (W/K)':('UA_direct_W_K',1),
        'Storage-charger UA (W/K)':('UA_charge_W_K',1),
        'Feedwater-preheater UA (W/K)':('UA_discharge_W_K',1),
        'Turbine isentropic efficiency':('eta_turbine',1),
        'Pump isentropic efficiency':('eta_pump',1),
        'Simulation duration (s)':('simulation_duration_s',1),
    }
    outcome_choices={
        'Total electrical energy (kWh)':'electricity_kWh',
        'Mean electrical power (kW)':'electric_mean_kW',
        'Mean total heat delivered to Rankine water (kW)':'steam_heat_kW',
        'Mean steam-generator heat transfer (kW)':'direct_heat_kW',
        'Mean storage-charger heat transfer (kW)':'charge_heat_kW',
        'Mean feedwater-preheater heat transfer (kW)':'discharge_heat_kW',
        'Mean turbine inlet temperature (state 1, °C)':'turbine_inlet_C',
        'Final hot-tank salt mass (kg)':'hot_tank_final_kg',
        'Rankine electrical efficiency (%)':'thermal_eff_pct',
        'Mean feedwater-pump shaft power (kW)':'pump_shaft_kW',
    }
    cx,cy=st.columns(2)
    with cx: xname=st.selectbox('Input to vary',list(input_choices),key='compare_response_x')
    with cy: yname=st.selectbox('Calculated result',list(outcome_choices),key='compare_response_y')
    input_key,factor=input_choices[xname];output_key=outcome_choices[yname]
    points=[]
    for c in cases:
        xx=c['config'].get(input_key);yy=c['metrics'].get(output_key)
        try:
            if xx is not None and yy is not None and np.isfinite(float(xx)) and np.isfinite(float(yy)):
                points.append((float(xx)*factor,float(yy),c['seq'],bool(c.get('trip_reason'))))
        except (ValueError,TypeError):pass
    scatter=go.Figure()
    if points:
        x,y,run,trip=map(list,zip(*points))
        scatter.add_trace(go.Scatter(x=x,y=y,mode='markers+text',
            text=[f'Run {i}' for i in run],textposition='top center',
            marker=dict(size=12,color=['#c65364' if stop else '#258bb2' for stop in trip]),
            hovertemplate='%{text}<br>Input: %{x:.4g}<br>Output: %{y:.4g}<extra></extra>'))
    scatter.update_layout(height=380,xaxis_title=xname,yaxis_title=yname,
          margin=dict(l=55,r=20,t=25,b=55),plot_bgcolor='white',paper_bgcolor='white',font=dict(size=11))
    st.plotly_chart(scatter,use_container_width=True)
    st.caption('Red markers indicate runs with a turbine trip. All values are from the saved calculated case summaries; results from different durations are not directly comparable by energy.')

for label_,case in [('Case A',a),('Case B',b)]:
    if case['trip_reason']:
        st.warning(f'{label_}: Rankine trip due to {case["trip_reason"].replace("_"," ").lower()}')

st.caption('Comparisons are based on the actual saved solver results. Pressure-loss hydraulics, capital costs and external auxiliary loads are not modeled.')
st.caption('Named saved runs are managed at the bottom of Free Play. The graphs use replayed physical model results; no smoothing is applied.')
