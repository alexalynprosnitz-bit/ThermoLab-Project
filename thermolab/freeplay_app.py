##-----Free Play Interface: Controls, sliders, layout, and simulation results-----##

#%% packages
from dataclasses import asdict
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from thermolab.option3_model import Plant, run_option3
from thermolab.option3_visual import plant
from thermolab.feasible_benchmark import search, benchmark_key, electrical_energy_kWh
from thermolab.energy_metrics import energy_weighted_efficiency
from thermolab.case_store import load_cases, record_case, label, remove_case
from thermolab.benchmark_store import get as load_benchmark, put as save_benchmark

#%% Freeplay specific page styling (general styling in app.py)
st.markdown('''<style>
.block-container{max-width:1620px;padding:3.5rem .8rem 1rem!important}
h1,h2,h3{letter-spacing:-.5px}
div[data-testid="stVerticalBlock"]{gap:.25rem} h4{font-size:15px!important;margin:.25rem 0!important}
div[data-testid="stForm"]{border:1px solid #dce8ef;border-radius:15px;background:#fbfdff;padding:.7rem .9rem;box-shadow:0 4px 14px #2853750b}
div[data-testid="stMetric"]{border:1px solid #deebf1;border-radius:12px;background:#f8fbff;padding:.6rem .9rem}
[data-testid="stPlotlyChart"]{background:#fff;border:1px solid #e1ebf1;border-radius:13px;padding:.2rem}
div[data-testid="stExpander"]{border:1px solid #e0eaf1;border-radius:11px}
[data-testid="stSlider"]{margin-bottom:-.4rem}
.stButton button[kind="primary"],button[data-testid="baseButton-primary"]{background:#1e8dba;border-radius:9px}
</style>''',unsafe_allow_html=True)

#%% ----------------------HELPER FUNCTIONS------------------------------

## Physics Simulation 
@st.cache_data(show_spinner=False,max_entries=18)
def solve(config):return run_option3(Plant(**json.loads(config)))

## Average ---- r = simulation results / k = variable name / s = conversion factor (optional) / invalid values exlcuded
def mean(r,k,s=1):
    a=np.asarray(r[k],float);a=a[np.isfinite(a)]
    return float(np.mean(a)/s) if len(a) else float('nan')

## Total Energy
def integral(r,k):
    ts=np.asarray(r['t'],float);y=np.asarray(r[k],float)
    # when condition violate rankine operating constraints output is set to zero to avoid invalid integration
    return float(np.trapezoid(np.nan_to_num(y,nan=0,posinf=0,neginf=0),ts)/3.6e6)

## Plotting (w/ respect to t)
def line_chart(r, specs, name, axis, height=198, bound=None):
    ts=np.asarray(r['t'],float);fig=go.Figure()
    for k,label,c,mul,off in specs:
        yy=np.asarray(r[k],float)*mul+off
        fig.add_trace(go.Scatter(x=ts,y=yy,mode='lines',name=label,line={'color':c,'width':2.5},connectgaps=False))
    if bound is not None:fig.add_hline(y=bound,line_color='#c94d5c',line_dash='dot',line_width=1.5,annotation_text='Min. operating limit')
    ttrip=r.get('rankine_trip_time_s')
    if ttrip is not None:fig.add_vline(x=ttrip,line_color='#c94d5c',line_dash='dash',line_width=1.6)
    fig.update_layout(title={'text':name,'font':{'size':14}},height=height,margin=dict(l=10,r=8,t=32,b=12),
        legend={'orientation':'h','y':-0.40,'font':{'size':10}},xaxis_title='Simulation time (s)',yaxis_title=axis,
        plot_bgcolor='#fff',paper_bgcolor='#fff',hovermode='x unified',font={'size':11},
        xaxis={'gridcolor':'#edf2f6'},yaxis={'gridcolor':'#edf2f6'})
    return fig

# ---------------------------------------------------------------------
#%% Simulation Settings: defaults + saving and restoring runs
p0=Plant()
if 'freeplay_config' not in st.session_state:
    st.session_state['freeplay_config']=asdict(p0)
# A saved run restores its inputs AND replays its validated solver result.
restore_id=st.session_state.pop('restore_freeplay_case',None)
if restore_id is not None:
    old=next((c for c in load_cases() if c['id']==restore_id),None)
    if old is not None:
        st.session_state['freeplay_config']=dict(old['config'])
        st.session_state['selected_source_profile']=old['config']['profile']
        st.session_state.pop('freeplay_run',None)
        st.session_state['restored_case_label']=label(old)
last=st.session_state['freeplay_config']

# Dashboard: System Overview + Schematic, operating inputs, results.
st.markdown('''<div style="background:linear-gradient(103deg,#193c5e,#235676);border-radius:13px;color:white;padding:8px 15px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center">
<div><span style="letter-spacing:1.8px;font-size:10px;color:#9adce8;font-weight:850">INTERACTIVE ENERGY SYSTEM</span>
<div style="font-size:20px;font-weight:850;line-height:1.2">THERMOLAB <span style="font-size:12px;font-weight:600;color:#d7eaf4">/ Free Play</span></div>
<div style="font-size:12px;color:#d1e5f0">How changing heat input and plant design affect usable electricity.</div></div>
<div style="color:#b8e1f2;font-size:12px;text-align:right">Helium → Steam<br/>↕ Molten-salt storage</div></div>''',unsafe_allow_html=True)
with st.expander('System Overview and Assumptions',expanded=False):
    st.markdown('''**The system couples a helium-heated steam Rankine cycle with two-tank molten-salt thermal energy storage.** A heat source warms circulating helium. Some heat transfers directly from helium to water at the steam generator. A fraction of the helium mass flow is diverted through the storage-charging heat exchanger to charge a separate salt-storage loop containing two-tanks of molten-salt thermal storage. When direct heating falls below the controller target, stored heat can supplement Rankine-cycle heating. Hot salt in thermal storage discharge preheats pump feedwater to lower the heat exchange required at steam generator to maintain adequate turbine-inlet and exhaust conditions. Valve is open for charging and closed for discharging or Idle. In the Rankine Cycle, pressurized steam drives a turbine couple to an electrical generator. The condenser turns low pressure turbine exhaust fluid back into liquid, so the feedwater pump can more easily raise the fluid's pressure. Increasing boiler pressure raises saturation temperature and can improve thermal efficiency, subject to steam conditions and operating constraints. Various kinds of Thermal Energy Storage(TES) can be integrated into and improve Power Plants systems. Application is revelent in low-carbon and renewable energy sources such as nuclear and solar power. TES can help to mitigate fluctuation from transient heat sources and preserve excesss heat for periods of higher electrical power demand.

**Objective:** Investigate how adjustable operating conditions affect total electrical energy generation while satisfying the model's operating constraints. 

**Adjustable Operating Conditions:** 
- Heat Transfer rate into Helium including Constant or Time-varying (Ramp and Sinusoidal) Profile
- Rankine States: Pressure at State 1 (steam generator outlet / turbine inlet ), Pressure at State 2 (turbine outlet / condenser inlet)
- Turbine/Pump efficiencies (Advanced)
- Mass Flow Rates: Steam, Helium (before junction), Salt Maximum (salt mass flow rate is time-varing)
- Thermal Conductance, UA, in Heat Exchangers (Advanced): Helium-to-steam (steam generator), Helium-to-salt (storage charger), Salt-to-water (preheater)
- Thermal Storage Mass Controls: Total molten-salt mass, Initial Hot Tank mass fraction (of total salt mass)
- Thermal Storage Valve Controls: Maximum helium diversion to storage charger, Target total heat delivery to Rankine water (combined steam-generator and feedwater-preheater heating)

**Assumptions:** 
- Negligible pressure losses, kinetic energy changes, and potential energy changes.
- Quasi-steady Rankine cycle.
- Quasi-steady heat exchangers
- Well-mixed, insulated molten-salt tanks.
- Constant specific heats for helium and molten salt.
- Lumped helium-loop thermal capacitance: one independently evolving helium temperature state, with prescribed total mass flow and constant specific heat.
- Negligible environmental heat losses.
- Heat exchangers modeled using finite UA.
- Condenser outlet assumed to be saturated liquid.''')

hero=st.container()


# %% Adjustable Operating conditions
st.markdown('### Operating conditions')
profile=st.radio('Heat-input pattern',['constant','ramp','sinusoidal'],horizontal=True,
    index=['constant','ramp','sinusoidal'].index(last['profile']),key='selected_source_profile',
    help='Select a source profile, adjust its active parameters, then press Simulate.')

with st.form('settings',clear_on_submit=False):
    a,b,c=st.columns([1,1,1],gap='medium')
    with a:
        st.markdown('**01 · Heat source & helium**')
        source=st.slider('Q̇ entering helium · baseline (kW)',270.0,325.0,float(last['source_base_kW']),.5)
        if profile=='ramp':
            rf=st.slider('Final Heat-rate (kW)',240.0,315.0,float(last['ramp_target_kW']),5.0)
            rs=st.slider('Ramp start (s)',100,1100,int(last['ramp_start_s']),100)
            rd=st.slider('Ramp duration (s)',300,1400,int(last['ramp_duration_s']),100)
        else:rf,rs,rd=last['ramp_target_kW'],last['ramp_start_s'],last['ramp_duration_s']
        if profile=='sinusoidal':
            sa=st.slider('Heat-rate amplitude (kW)',0.0,50.0,float(last['source_amplitude_kW']),2.5)
            sp=st.slider('Oscillation period (s)',600,1800,int(last['period_s']),100)
        else:sa,sp=last['source_amplitude_kW'],last['period_s']
    with b:
        st.markdown('**02 · Molten-salt storage**')
        sm=st.slider('Total salt mass (kg)',600,3500,int(last['salt_mass_kg']),100)
        hot=st.slider('Initial Hot Tank mass fraction (%)',20,80,int(last['initial_hot_fraction']*100),5)
        sf=st.slider('Maximum Salt mass flow rate (kg/s)',.35,1.20,float(last['max_salt_flow_kg_s']),.05)
        maxch=st.slider('Maximum diversion of helium of mass flow rate through valve to charger (%)',0,40,int(last['max_helium_charge_fraction']*100),5)
    with c:
        st.markdown('**03 · Water / Rankine cycle**')
        wf=st.slider('Steam/Water mass flow rate (kg/s)',.080,.100,float(last['water_flow_kg_s']),.002,format='%.3f')
        bp=st.slider('Boiler pressure (MPa)',3.0,6.0,float(last['boiler_pressure_Pa']/1e6),.25)
        cp=st.slider('Condenser pressure (kPa)',25.0,50.0,float(last['condenser_pressure_Pa']/1e3),5.0)
        target=st.slider('Target Q̇ to steam (kW)',270.0,300.0,float(last['desired_steam_heat_kW']),2.5,help='Target for automatic salt charging/discharging. Actual heat delivered is computed.')
        st.caption('Turbine constraint: dry inlet (100% vapor or superheated), exhaust quality x₂ ≥ 0.90.')
    with st.expander('Advanced:component efficiency, Thermal Conductance in heat exchangers, & simulation duration',expanded=False):
        aa,bb,cc=st.columns(3)
        with aa:
            hf=st.slider('Helium mass flow rate (kg/s)',.55,.75,float(last['helium_flow_kg_s']),.05)
            ud=st.slider('Steam Generator(Helium → Steam) Thermal Conductance, UA (W/K)',2100,4400,int(last['UA_direct_W_K']),100)
            et=st.slider('Turbine isentropic efficiency',0.80,0.90,float(last['eta_turbine']),0.01,format='%.2f')
        with bb:
            uc=st.slider('Storage Charger(Helium → Salt) Thermal Conductance, UA (W/K)',1200,3200,int(last['UA_charge_W_K']),100)
            us=st.slider('Feedwater Preheater(Salt → Water) Thermal Conductance, UA (W/K)',1500,4000,int(last['UA_discharge_W_K']),100)
            ep=st.slider('Pump isentropic efficiency',0.75,0.90,float(last['eta_pump']),0.01,format='%.2f')
        with cc:
            dur=st.slider('Simulation duration (s)',1000,3600,int(last['simulation_duration_s']),200)
    action_left,action_right=st.columns([2,1],gap='small')
    with action_left:
        submit=st.form_submit_button('▶ Simulate new run',type='primary',use_container_width=True)
    with action_right:
        save_click=st.form_submit_button('Save current run',use_container_width=True) if 'freeplay_run' in st.session_state else False

changes=dict(profile=profile,source_base_kW=source,source_amplitude_kW=sa,period_s=sp,ramp_target_kW=rf,ramp_start_s=rs,
    ramp_duration_s=rd,water_flow_kg_s=wf,boiler_pressure_Pa=bp*1e6,condenser_pressure_Pa=cp*1e3,
    desired_steam_heat_kW=target,salt_mass_kg=sm,initial_hot_fraction=hot/100,
    max_salt_flow_kg_s=sf,max_helium_charge_fraction=maxch/100,helium_flow_kg_s=hf,
    UA_direct_W_K=ud,UA_charge_W_K=uc,UA_discharge_W_K=us,eta_turbine=et,eta_pump=ep,simulation_duration_s=dur,
    continue_thermal_after_trip=True)
current=asdict(p0);current.update(changes)

if submit or 'freeplay_run' not in st.session_state:
    try:
        with st.spinner('Calculating heat transfer, storage response and CoolProp steam states…'):
            r=solve(json.dumps(current,sort_keys=True))
        st.session_state['freeplay_run']=r
        st.session_state['freeplay_config']=current
        st.session_state['restored_case_label']=None
        st.session_state['show_freeplay_save']=False
    except ImportError:
        st.error('Install the requirements, including CoolProp: `python3 -m pip install -r requirements.txt`')
        st.stop()
    except Exception as exc:
        st.error('Simulation could not complete: '+str(exc))
        st.stop()

r=st.session_state['freeplay_run'];cfg=st.session_state['freeplay_config']
# score calculated for the whole completed run.
score_key=benchmark_key(cfg)
bmark=st.session_state.get('benchmark') if st.session_state.get('benchmark_key')==score_key else None
if bmark is None:
    bmark=load_benchmark(cfg)
if bmark is None and st.button("Run optional optimization benchmark"):
    with st.status('Finding a feasible operating benchmark · first time for these fixed conditions',expanded=False) as opt_status:
        bar=st.progress(0.,text='Searching candidate operating conditions…')
        def show_progress(i,total):
            bar.progress(min(1.,i/total),text=f'Solved {i}/{total} candidate configurations')
        try:
            bmark=search(cfg,n_candidates=32,max_evaluations=48,progress=show_progress)
            bar.progress(1.0,text=f'Compared {bmark["evaluated"]} distinct operating designs')
            if bmark.get('best_energy_kWh') is not None:
                save_benchmark(cfg,bmark)
                opt_status.update(label=f'Best feasible found from {bmark["evaluated"]} candidates',state='complete')
            else:
                opt_status.update(label='No feasible benchmark found in sampled candidates',state='complete')
        except Exception as exc:
            bmark=None
            opt_status.update(label='Benchmark unavailable; the simulation itself remains usable',state='error')
            st.caption(f'Optimizer: {exc}')
# %Optimal, optimal = best found result.
if bmark and bmark.get('best_energy_kWh') is not None:
    live_energy=electrical_energy_kWh(r)
    if live_energy is not None and live_energy > float(bmark['best_energy_kWh']) + 1e-9:
        bmark=dict(bmark)
        bmark['best_energy_kWh']=live_energy
        bmark['best_design']=dict(cfg)
        bmark['best_peak_W']=float(np.nanmax(np.asarray(r['cycle_electric_W'],float)))
        bmark['evaluated']=int(bmark.get('evaluated',0))+1
        bmark['feasible']=int(bmark.get('feasible',0))+1
        try: save_benchmark(cfg,bmark)
        except OSError: pass
st.session_state['benchmark']=bmark
st.session_state['benchmark_key']=score_key
if save_click:
    if not st.session_state.get('show_freeplay_save'):
        st.session_state.pop('freeplay_save_name',None)
    st.session_state['show_freeplay_save']=True
if st.session_state.get('show_freeplay_save'):
    with st.container(border=True):
        st.markdown('**Name this simulation**')
        run_name=st.text_input('Name',value=f'{cfg["profile"].title()} · {cfg["boiler_pressure_Pa"]/1e6:.2f} MPa',key='freeplay_save_name')
        save_yes,save_no=st.columns([1,1])
        with save_yes:
            if st.button('Save named run',type='primary',key='confirm_named_save',disabled=not run_name.strip()):
                try:
                    entry=record_case(cfg,r,name=run_name)
                    st.success(f'Saved: {label(entry)}')
                    st.session_state['show_freeplay_save']=False
                    st.rerun()
                except Exception as exc:st.error(f'Unable to save: {exc}')
        with save_no:
            if st.button('Cancel',key='cancel_named_save'):
                st.session_state['show_freeplay_save']=False
                st.rerun()
if current!=cfg and not submit:st.caption('Controls have changed! The schematic and charts still show the last simulated run. Select **Simulate new run** to update them.')

# %% Physics explanations: interactive symbol highlighting------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
with st.expander('Physics Equations', expanded=False):
    st.caption('Select any symbol below to highlight where it appears in equations. Bold symbols are adjustable operating conditions; other symbols are calculated outputs or fixed model quantities.')
    physics_symbols = {
        'Qbase': ('Heat-source baseline', r'\dot Q_{\mathrm{source,base}}', True),
        'Qamp': ('Sinusoidal heat amplitude', r'A_{\mathrm{source}}', True),
        'period': ('Sinusoidal period', r'P_{\mathrm{source}}', True),
        'Qramp': ('Ramp final heat rate', r'\dot Q_{\mathrm{ramp,final}}', True),
        'rampstart': ('Ramp start time', r't_{\mathrm{ramp,start}}', True),
        'rampduration': ('Ramp duration', r'\Delta t_{\mathrm{ramp}}', True),
        'mHe': ('Total helium mass flow', r'\dot m_{\mathrm{He,total}}', True),
        'UAcharge': ('Storage-charger conductance', r'UA_{\mathrm{storage\ charger}}', True),
        'UAsteam': ('Steam-generator conductance', r'UA_{\mathrm{steam\ generator}}', True),
        'UApreheat': ('Feedwater-preheater conductance', r'UA_{\mathrm{feedwater\ preheater}}', True),
        'mSalt': ('Total molten-salt mass', r'm_{\mathrm{salt,total}}', True),
        'fHot': ('Initial hot-tank mass fraction', r'f_{\mathrm{salt,hot,initial}}', True),
        'mSaltMax': ('Maximum salt mass flow', r'\dot m_{\mathrm{salt,max}}', True),
        'fDivMax': ('Maximum helium diversion', r'f_{\mathrm{He,charge,max}}', True),
        'Qtarget': ('Target heat delivery to water', r'\dot Q_{\mathrm{target}}', True),
        'mWater': ('Rankine water mass flow', r'\dot m_{\mathrm{water}}', True),
        'Pboiler': ('Boiler pressure', r'P_{\mathrm{boiler}}', True),
        'Pcond': ('Condenser pressure', r'P_{\mathrm{condenser}}', True),
        'etaturb': ('Turbine isentropic efficiency', r'\eta_{\mathrm{turbine}}', True),
        'etapump': ('Pump isentropic efficiency', r'\eta_{\mathrm{pump}}', True),
        'tfinal': ('Simulation duration', r't_{\mathrm{final}}', True),
        'Qsource': ('Actual source heat rate', r'\dot Q_{\mathrm{source}}', False),
        'Qcharge': ('Storage-charger heat rate', r'\dot Q_{\mathrm{storage\ charger}}', False),
        'Qpreheat': ('Feedwater-preheater heat rate', r'\dot Q_{\mathrm{feedwater\ preheater}}', False),
        'Qsteamgen': ('Steam-generator heat rate', r'\dot Q_{\mathrm{steam\ generator}}', False),
        'Qsteam': ('Total heat into Rankine water', r'\dot Q_{\mathrm{steam}}', False),
        'THe': ('Helium-loop temperature', r'T_{\mathrm{He}}', False),
        'mHot': ('Hot-tank salt mass', r'm_{\mathrm{salt,hot}}', False),
        'h1': ('Turbine-inlet enthalpy', r'h_{\mathrm{state\,1}}', False),
        'T1': ('Turbine-inlet temperature', r'T_{\mathrm{state\,1}}', False),
        'h2': ('Turbine-outlet enthalpy', r'h_{\mathrm{state\,2}}', False),
        'h3': ('Condenser-outlet enthalpy', r'h_{\mathrm{state\,3}}', False),
        'h4': ('Pump-outlet enthalpy', r'h_{\mathrm{state\,4}}', False),
        'Wt': ('Turbine shaft power', r'\dot W_{\mathrm{turbine}}', False),
        'Wp': ('Pump shaft power', r'\dot W_{\mathrm{pump}}', False),
        'We': ('Electrical power', r'\dot W_{\mathrm{electric}}', False),
    }
    left_table, right_table = st.columns(2, gap='medium')
    items = list(physics_symbols.items())
    half = (len(items) + 1) // 2
    for container, entries in [(left_table, items[:half]), (right_table, items[half:])]:
        with container:
            name_col, symbol_col, highlight_col = st.columns([3, 2, 0.8])
            name_col.markdown('**Name**')
            symbol_col.markdown('**Symbol**')
            highlight_col.markdown('**Highlight**')
            for key, (name, latex, adjustable) in entries:
                name_col, symbol_col, highlight_col = st.columns([3, 2, 0.8])
                name_col.markdown(('**' + name + '**') if adjustable else name)
                ink = r'\color{#c22c4f}{' + latex + '}' if st.session_state.get('physics_highlight_' + key, False) else latex
                symbol_col.markdown('$' + ink + '$')
                highlight_col.checkbox('Highlight ' + name, key='physics_highlight_' + key, label_visibility='collapsed')
    def physics_text(source):
        for key, (_, latex, adjustable) in physics_symbols.items():
            symbol = r'\boldsymbol{' + latex + '}' if adjustable else latex
            if st.session_state.get('physics_highlight_' + key, False): symbol = r'\color{#c22c4f}{' + symbol + '}'
            source = source.replace('[[' + key + ']]', symbol)
        st.markdown(source)
    st.divider()
    st.caption('The source profile and controller select operating conditions; the heat exchangers calculate the resulting heat-transfer rates. Water properties come from CoolProp (State Tables).')
    left, right = st.columns(2, gap='large')
    with left:
        physics_text('\n\n'.join((
            r'**00 · Heat exchangers (HX)**',
            r'The **storage charger**, **feedwater preheater**, and **steam generator** are all heat exchangers. Their heat-transfer rates are calculated from current fluid inlet conditions, mass flows, and conductance. Heat lost by the hot fluid equals heat gained by the cold fluid within each modeled exchanger.',
            r'**Storage charger (helium heats molten salt; constant specific heats)**',
            r'$$\dot Q_{\mathrm{storage\ charger}}= \frac{\Delta T_{\mathrm{in}}}{1/C_{\mathrm{He,charge}}+1/C_{\mathrm{salt,charge}}} \left[1-e^{-[[UAcharge]](1/C_{\mathrm{He,charge}}+1/C_{\mathrm{salt,charge}})}\right]$$',
            r'$$C_{\mathrm{He,charge}}=\dot m_{\mathrm{He,charger}}c_{p,\mathrm{He}},\qquad C_{\mathrm{salt,charge}}=\dot m_{\mathrm{salt,charger}}c_{p,\mathrm{salt}}$$',
            r'**Feedwater preheater (hot salt heats water; segmented calculation)**',
            r'$$\dot Q_{\mathrm{feedwater\ preheater},j}= \frac{[[UApreheat]]}{N}\, \frac{\Delta T_{\mathrm{in},j}+\Delta T_{\mathrm{out},j}}{2}$$',
            r'$$[[Qpreheat]]=\sum_{j=1}^{N}\dot Q_{\mathrm{feedwater\ preheater},j}$$',
            r'**Steam generator (helium heats water; segmented calculation)**',
            r'$$\dot Q_{\mathrm{steam\ generator},j}= \frac{[[UAsteam]]}{N}\, \frac{\Delta T_{\mathrm{in},j}+\Delta T_{\mathrm{out},j}}{2}$$',
            r'$$[[Qsteamgen]]=\sum_{j=1}^{N}\dot Q_{\mathrm{steam\ generator},j}$$',
            r'**Symbols:** $C=\dot m c_p$ = flowing-fluid heat-capacity rate (W/K); $N$ = number of heat-exchanger segments; $\Delta T$ = hot-minus-cold local temperature difference.    is  in  segm.',
        )))
        physics_text('\n\n'.join((
            r'**01 · Heat source and helium**',
            r'**Prescribed source profiles** (rates below in consistent power units; sliders display kW):',
            r'Constant:',
            r'$$[[Qsource]](t)=[[Qbase]]$$',
            r'Sinusoidal:',
            r'$$[[Qsource]](t)=[[Qbase]]+[[Qamp]]\sin\!\left(\frac{2\pi t}{[[period]]}\right)$$',
            r'Linear ramp:',
            r'$$[[Qsource]](t)=[[Qbase]]+f(t)\big([[Qramp]]-[[Qbase]]\big)$$',
            r'$$f(t)=\operatorname{clip}\!\left(\frac{t-[[rampstart]]}{[[rampduration]]},0,1\right)$$',
            r'**Helium balance (transient lumped thermal state)**',
            r'$$C_{\mathrm{He,loop}}\frac{d[[THe]]}{dt}=[[Qsource]]-[[Qsteamgen]]-[[Qcharge]]$$',
            r'**At the helium valve junction**',
            r'$$[[mHe]]=\dot m_{\mathrm{He,steam\ generator}}+\dot m_{\mathrm{He,storage\ charger}}$$',
            r'$$\dot m_{\mathrm{He,storage\ charger}}=f_{\mathrm{He,charge}}(t)\,[[mHe]]$$',
            r'**Symbols:** $C_{\mathrm{He,loop}}$ = effective loop thermal capacitance; $f_{\mathrm{He,charge}}$ = actual fraction diverted to the storage charger.',
        )))
        physics_text('\n\n'.join((
            r'**02 · Molten-salt thermal energy storage**',
            r'**Initial hot-tank inventory**',
            r'$$m_{\mathrm{salt,hot,initial}}=[[fHot]]\,[[mSalt]]$$',
            r'**Hot-tank mass balance**',
            r'$$\frac{d[[mHot]]}{dt}=\dot m_{\mathrm{salt,charger}}-\dot m_{\mathrm{salt,preheater}}$$',
            r'**Hot-tank energy balance (constant salt $c_p$)**',
            r'$$\frac{d\big([[mHot]]c_{p,\mathrm{salt}}T_{\mathrm{salt,hot}}\big)}{dt} =\dot m_{\mathrm{salt,charger}}c_{p,\mathrm{salt}}T_{\mathrm{charger,out}} -\dot m_{\mathrm{salt,preheater}}c_{p,\mathrm{salt}}T_{\mathrm{salt,hot}}$$',
            r'**Approximate usable sensible energy**',
            r'$$E_{\mathrm{salt,usable}}\approx [[mHot]]c_{p,\mathrm{salt}}(T_{\mathrm{salt,hot}}-T_{\mathrm{salt,cold}})$$',
            r'**Charging / discharging flow limits**',
            r'$$0\leq \dot m_{\mathrm{salt,charger}}\leq [[mSaltMax]]$$',
            r'$$0\leq \dot m_{\mathrm{salt,preheater}}\leq [[mSaltMax]]$$',
            r'$$0\leq f_{\mathrm{He,charge}}(t)\leq [[fDivMax]]$$',
            r'**Thermal-storage control target**',
            r'$$[[Qtarget]]\quad\text{compared with}\quad [[Qsteamgen]]+[[Qpreheat]]$$',
            r'**Symbols:** $\dot m_{\mathrm{salt,charger}}$ = cold-to-hot salt transfer through the **storage charger**; $\dot m_{\mathrm{salt,preheater}}$ = hot-to-cold salt transfer through the **feedwater preheater**; $T_{\mathrm{charger,out}}$ = heated salt outlet temperature; The controller target guides routing; it is not a guaranteed heating rate.',
        )))
    with right:
        physics_text('\n\n'.join((
            r'**03 · Steam heating and Rankine inlet conditions**',
            r'**Heat delivered through both water-side exchangers**',
            r'$$[[Qsteam]]=[[Qpreheat]]+[[Qsteamgen]]$$',
            r'**Enthalpy after the salt feedwater preheater**',
            r'$$h_{\mathrm{after\ preheater}}=[[h4]]+\frac{[[Qpreheat]]}{[[mWater]]}$$',
            r'**Turbine-inlet enthalpy after the helium steam generator**',
            r'$$[[h1]]=h_{\mathrm{after\ preheater}}+\frac{[[Qsteamgen]]}{[[mWater]]}$$',
            r'**Turbine-inlet temperature and phase**',
            r'$$[[T1]]=T\!\left([[Pboiler]],[[h1]]\right)$$',
            r'**Symbols:** $h_{\mathrm{after\ preheater}}$ = water enthalpy after salt heating.',
        )))
        physics_text('\n\n'.join((
            r'**04 · Rankine pressures, pump, turbine, and electricity**',
            r'**Prescribed high and low pressures (no pressure losses)**',
            r'$$P_{\mathrm{state\,1}}=P_{\mathrm{state\,4}}=[[Pboiler]]$$',
            r'$$P_{\mathrm{state\,2}}=P_{\mathrm{state\,3}}=[[Pcond]]$$',
            r'**Pump outlet enthalpy and pump work**',
            r'$$[[h4]]=[[h3]]+\frac{h_{\mathrm{state\,4s}}-[[h3]]}{[[etapump]]}$$',
            r'$$[[Wp]]=[[mWater]]\left([[h4]]-[[h3]]\right)$$',
            r'**Turbine outlet enthalpy and shaft work**',
            r'$$[[h2]]=[[h1]]-[[etaturb]]\left([[h1]]-h_{\mathrm{state\,2s}}\right)$$',
            r'$$[[Wt]]=[[mWater]]\left([[h1]]-[[h2]]\right)$$',
            r'**Modeled electric power (fixed generator and pump-motor efficiencies)**',
            r'$$[[We]]=\eta_{\mathrm{generator}}[[Wt]]-\frac{[[Wp]]}{\eta_{\mathrm{motor}}}$$',
            r'**Condenser heat rejection**',
            r'$$\dot Q_{\mathrm{condenser}}=[[mWater]]\left([[h2]]-[[h3]]\right)$$',
            r"**Symbols:** $\eta$ denotes efficiency. $[[Wp]]$ is shaft power consumed; $[[Wt]]$ is turbine shaft power produced.",
        )))
        physics_text('\n\n'.join((
            r'**05 · Integrated optimization and operating conditions**',
            r'**Total modeled electrical energy**',
            r'$$E_{\mathrm{electric}}=\int_0^{[[tfinal]]}[[We]](t)\,dt$$',
            r'**Turbine moisture requirement (when exhaust is two-phase)**',
            r'$$x_{\mathrm{turbine,exhaust}}\geq0.90$$',
            r'**Symbols:** $t_{\mathrm{final}}$ = selected simulation duration; $E_{\mathrm{electric}}$ = integrated modeled electric output; $x_{\mathrm{turbine,exhaust}}$ = exhaust vapor mass fraction.',
        )))

    st.info('Model scope: heat exchangers and Rankine components are quasi-steady; helium-loop and salt-tank energy storage are transient.')

# %% Result Summary Plots-------------------------------------------------------------------------------------------------------------------------------------------------
st.markdown('### Key trends: Heat, Power, and Operating Constraints')


left, heat_col, power_col, right = st.columns([0.001, 1, 1, 0.299], gap='small')
with heat_col:
    st.plotly_chart(line_chart(r, [
        ('Qsource', 'Heat entering helium', '#df8f4b', .001, 0),
        ('Qsteam', 'Heat into Rankine water', '#2e93bd', .001, 0),
        ('Qcharge', 'Heat charging salt', '#4ba979', .001, 0),
        ('Qdischarge', 'Heat from storage', '#8958af', .001, 0)
    ], 'Heat Transfer Rates', 'Heat rate (kW)', height=390), use_container_width=True)

with power_col:
    st.plotly_chart(line_chart(r, [
        ('cycle_electric_W', 'Electrical power', '#d3a430', .001, 0),
        ('turbine_shaft_W', 'Turbine power', '#a67a45', .001, 0),
        ('Qsteam', 'Heat into Rankine water', '#2e93bd', .001, 0),
        ('condenser_heat_W', 'Condenser heat rejection', '#c94d5c', .001, 0)
    ], 'Rankine Heat and Work Rates', 'Power / heat rate (kW)', height=390),use_container_width=True)

left, quality_col, helium_col, right = st.columns([0.001, 1, 1, 0.299], gap='small')
with quality_col:
    st.plotly_chart(line_chart(r, [
        ('turbine_x2', 'Turbine exhaust quality', '#438e84', 1, 0)
    ], 'Turbine exhaust quality', 'Dryness fraction',
    height=340, bound=.90), use_container_width=True)

with helium_col:
    helium_fig = line_chart(r, [
        ('T_helium', 'Helium temperature', '#df8f4b', 1, -273.15)
    ], 'Helium temperature', 'Temperature (°C)', height=340)

    helium_fig.add_hline(
        y=900,
        line_color='#c94d5c',
        line_dash='dot',
        annotation_text='Maximum: 900°C'
    )
    st.plotly_chart(helium_fig, use_container_width=True)

with hero:
    plant(result=r,params=cfg,benchmark=bmark)
    if r.get('rankine_trip_time_s') is not None:
        st.error(f"**System Failure: Turbine exhaust quality(x) < 0.9 at {r['rankine_trip_time_s']:.0f} s:** {r['rankine_trip_reason'].replace('_',' ').lower()}. Rankine cycle values not computed after failure; helium and salt flow continue for inspection.")
    if r['stopped_early']:
        reason=r['failure_reason'].replace('_',' ').lower()
        st.error(f"**Simulation terminated at {r['failure_time_s']:.0f} s** (requested {r['requested_duration_s']:.0f} s): {reason}. After the turbine shuts down, heat continues entering helium; when the thermal system cannot reject or store enough heat, its operating limit is reached.")
    elif r.get('rankine_trip_time_s') is None:
        st.success(f"**Complete:** {r['completed_duration_s']:.0f} s simulated within modeled operating limits.")
    m1,m2,m3,m4=st.columns(4,gap='small')
    m1.metric('Mean electrical power',f"{mean(r,'cycle_electric_W',1000):.1f} kW")
    m2.metric('Total electrical energy',f"{integral(r,'cycle_electric_W'):.2f} kWh")
    m3.metric('Average heat to steam',f"{mean(r,'Qsteam',1000):.1f} kW")
    m4.metric('Rankine electric efficiency',f"{100*energy_weighted_efficiency(r,'Qsteam'):.1f}%",
              help='Total net electrical energy divided by total heat transferred into the Rankine water loop. Energy-weighted over the complete run; does not include auxiliary loads outside the modeled cycle.')
    st.caption('Select **Save current run** to name and preserve this result. Only SAVED runs are available in Compare Runs.')


from thermolab.freeplay_plots import VARIABLES, make_plot, plot_table, exhaust_temperature_explanation, controller_switching_diagnostics, relationship_plot
from thermolab.rankine_states import snapshot, pv_figure

# %%  ----------------------Plotting------------------------------ 
with st.expander('Explore results and Make your own plots',expanded=False):
    st.caption('Create separate plots, two per row. Choose Rankine state temperatures/enthalpies, turbine limits, helium or salt controls. Only combine matching units; raw simulation values are not smoothed.')
    if 'freeplay_plot_count' not in st.session_state:
        st.session_state['freeplay_plot_count']=2
    add_col, remove_col, _=st.columns([1,1,2])
    with add_col:
        if st.button('＋ Add plot',disabled=st.session_state['freeplay_plot_count']>=6, use_container_width=True):
            st.session_state['freeplay_plot_count']+=1
    with remove_col:
        if st.button('− Remove plot',disabled=st.session_state['freeplay_plot_count']<=1,use_container_width=True):
            st.session_state['freeplay_plot_count']-=1
    preset=[['Steam inlet temperature (°C)'],['Steam exhaust temperature (°C)'],['Helium temperature (°C)'],['Hot tank mass (kg)'],['Helium heat input (kW)','Steam heating (kW)'],['Electrical power (kW)']]
    plotted=[]
    plot_count=st.session_state['freeplay_plot_count']
    for row_start in range(0,plot_count,2):
        left,right=st.columns(2,gap='medium')
        for offset,col in enumerate((left,right)):
            index=row_start+offset
            if index>=plot_count:break
            with col:
                chosen=st.multiselect(f'Plot {index+1} · variables',list(VARIABLES),default=preset[index],max_selections=3,key=f'freeplay_plot_{index}')
                if not chosen:
                    st.caption('Select a variable to draw this plot.')
                    continue
                units={VARIABLES[label].unit for label in chosen}
                if len(units)!=1:
                    st.warning('Different units cannot share one y-axis. Put these variables in separate plots.')
                    continue
                fig=make_plot(r,cfg,chosen,height=480)
                st.plotly_chart(fig,use_container_width=True)
                plotted.extend(label for label in chosen if label not in plotted)
                if 'Steam exhaust temperature (°C)' in chosen:
                    st.caption(exhaust_temperature_explanation(r,cfg))
    diagnostic=controller_switching_diagnostics(r)
    if diagnostic['possible_chatter']:
        st.warning(f"**Possible storage-charger control chatter:** {diagnostic['switches']} on/off transitions ({diagnostic['per_minute']:.1f}/minute). The controller has a 30-second minimum closed interval but can still switch repeatedly under some input conditions.")
    else:
        st.caption(f"Storage-charger switching diagnostic: {diagnostic['switches']} on/off transition(s). The simplified charger controller uses a 30-second minimum closed dwell before reopening.")
    with st.expander('Data table for plotted variables',expanded=False):
        if plotted:
            st.dataframe(plot_table(r,cfg,plotted),hide_index=True,use_container_width=True,height=260)
        else:
            st.caption('Select at least one variable above.')
    with st.expander('Rankine state conditions + P–v diagram · inspect a time',expanded=False):
        st.caption('**Quasi-steady:** pump, turbine and heat exchangers satisfy steady-flow balances at each instant. Their inlet conditions can still change because helium and salt store energy during the transient. Specified boiler/condenser pressures remain constant; state temperatures, enthalpies and specific volumes respond over time.')
        inspection=st.slider('Inspection time (s)',min_value=0.0,max_value=float(r['t'][-1]),value=0.0,step=float(cfg['dt_s']))
        ix=int(np.argmin(abs(np.asarray(r['t'],dtype=float)-inspection)))
        itime=float(r['t'][ix]);trip_t=r.get('rankine_trip_time_s')
        if trip_t is not None and itime>=trip_t:
            st.caption(f'Turbine stopped at {trip_t:.1f} s. States 1–2 use the last valid pre-trip sample; no new turbine states are calculated afterward.')
        frame=snapshot(r,cfg,ix)
        st.dataframe(frame,hide_index=True,use_container_width=True)
        left,right=st.columns([1,1],gap='medium')
        with left:st.plotly_chart(pv_figure(frame),use_container_width=True)
        with right:
            st.markdown('**State numbers and flow direction**')
            st.markdown('1. **Turbine inlet:** pressurized steam after the steam generator.\n2. **Turbine outlet:** expanded steam.\n3. **Condenser outlet:** saturated liquid.\n4. **Pump outlet:** pressurized liquid.')
            st.caption('P–v uses calculated state-point volumes v = 1/ρ. Dashed connectors show the sequence, **not** a resolved continuous thermodynamic path. The axes are logarithmic to show liquid and vapor together.')
            quality=float(r['turbine_x2'][ix]);status=str(r['operating_status'][ix])
            st.caption(f'System status: {status}. Exhaust quality x₂: {quality:.3f}' if np.isfinite(quality) else f'System status: {status}. Exhaust quality x₂ is undefined outside the two-phase region or after a trip.')
    with st.expander('Explore relationships · calculated variable vs calculated variable',expanded=False):
        st.caption('Go beyond time plots: plot one calculated quantity against another. Each point comes from the same simulation time; the color indicates when it occurred. This shows response/correlation, not proof of causation.')
        xcol,ycol=st.columns(2)
        with xcol:
            vx=st.selectbox('Horizontal axis',list(VARIABLES),index=list(VARIABLES).index('Helium temperature (°C)'),key='fp_relation_x')
        with ycol:
            vy=st.selectbox('Vertical axis',list(VARIABLES),index=list(VARIABLES).index('Steam heating (kW)'),key='fp_relation_y')
        if vx==vy:st.info('Choose different quantities for a useful relationship.')
        else:
            try:st.plotly_chart(relationship_plot(r,cfg,vx,vy),use_container_width=True)
            except (ValueError,ImportError) as exc:st.warning(f'Relationship unavailable for this run: {exc}')
    st.download_button('Download complete time-series (CSV)',pd.DataFrame({k:v for k,v in r.items() if isinstance(v,np.ndarray) and len(v)==len(r['t'])}).to_csv(index=False),file_name='thermolab_timeseries.csv',use_container_width=True,on_click='ignore')

# %% Saved Runs here
st.markdown('#### Saved runs')
st.caption('Only runs you explicitly name and save appear here. Select a run to restore its inputs and time histories; Compare Runs overlays any two saved designs.')
saved=load_cases()
if saved:
    for case in reversed(saved):
        col_name,col_open,col_delete=st.columns([6,1,1])
        with col_name:st.markdown(f"**{label(case)}**  ·  {case.get('created_at','')}" )
        with col_open:
            if st.button('Open',key=f"open_case_{case['id']}",use_container_width=True):
                st.session_state['restore_freeplay_case']=case['id']
                st.rerun()
        with col_delete:
            if st.button('Delete',key=f"delete_case_{case['id']}",use_container_width=True):
                remove_case(case['id'])
                st.rerun()
else:st.info('No named runs yet. Simulate a design and choose Save current run.')

# %% numerical check
with st.expander('Energy-balance residuals',expanded=False):
    st.markdown(f"**Helium energy residual:** {r['helium_balance_residual_J']:.3g} J · **combined helium/salt residual:** {r['energy_balance_residual_J']:.3g} J")
    st.caption('Low, effectively zero, residual indicates numerical calculations satisfy conservation of energy. It does not confirm model accuracy or feasibility.')

