#Plotting code for Freeplay

from dataclasses import dataclass
from thermolab.option3_model import Plant, run_option3
import json
from functools import lru_cache
import numpy as np
import pandas as pd
import plotly.graph_objects as go


@dataclass(frozen=True)
class Variable:
    key: str | None
    factor: float
    offset: float
    unit: str


VARIABLES = {
    'Steam inlet temperature (°C)': Variable('steam_T1_K', 1.0, -273.15, '°C'),
    'Steam exhaust temperature (°C)': Variable('steam_T2_K', 1.0, -273.15, '°C'),
    'State 3 · condenser outlet temperature (°C)': Variable('T_state3_K', 1.0, -273.15, '°C'),
    'State 4 · pump outlet temperature (°C)': Variable('T_state4_K', 1.0, -273.15, '°C'),
    'Turbine inlet margin above saturation (°C)': Variable(None, 1.0, 0.0, '°C'),
    'Helium temperature (°C)': Variable('T_helium', 1.0, -273.15, '°C'),
    'Hot tank temperature (°C)': Variable('T_hot_tank', 1.0, -273.15, '°C'),
    'Cold tank temperature (°C)': Variable('T_cold_tank', 1.0, -273.15, '°C'),
    'Hot tank mass (kg)': Variable('hot_salt_kg', 1.0, 0.0, 'kg'),
    'Cold tank mass (kg)': Variable(None, 1.0, 0.0, 'kg'),
    'Hot salt inventory (%)': Variable(None, 1.0, 0.0, '%'),
    'Helium charging fraction (%)': Variable('helium_charge_fraction', 100.0, 0.0, '%'),
    'Salt charging flow (kg/s)': Variable('salt_charge_flow', 1.0, 0.0, 'kg/s'),
    'Salt discharging flow (kg/s)': Variable('salt_discharge_flow', 1.0, 0.0, 'kg/s'),
    'Turbine exhaust quality x₂': Variable('turbine_x2', 1.0, 0.0, 'fraction'),
    'Rankine electrical efficiency (%)': Variable('rankine_electric_efficiency', 100.0, 0.0, '%'),
    'Rankine running (1 = on, 0 = off)': Variable('rankine_running', 1.0, 0.0, '0/1'),
    'State 1 · turbine inlet enthalpy (kJ/kg)': Variable('steam_h1', 0.001, 0.0, 'kJ/kg'),
    'State 2 · turbine exhaust enthalpy (kJ/kg)': Variable('turbine_out_h2', 0.001, 0.0, 'kJ/kg'),
    'State 3 · condenser outlet enthalpy (kJ/kg)': Variable(None, 0.001, 0.0, 'kJ/kg'),
    'State 4 · pump outlet enthalpy (kJ/kg)': Variable(None, 0.001, 0.0, 'kJ/kg'),
    'State 1 · specific volume (m³/kg)': Variable('rho_state1', 1.0, 0.0, 'm³/kg'),
    'State 2 · specific volume (m³/kg)': Variable('rho_state2', 1.0, 0.0, 'm³/kg'),
    'State 3 · specific volume (m³/kg)': Variable('rho_state3', 1.0, 0.0, 'm³/kg'),
    'State 4 · specific volume (m³/kg)': Variable('rho_state4', 1.0, 0.0, 'm³/kg'),
    'Specific turbine work (kJ/kg)': Variable(None, 1.0, 0.0, 'kJ/kg'),
    'Specific pump work (kJ/kg)': Variable(None, 1.0, 0.0, 'kJ/kg'),
    'Helium heat input (kW)': Variable('Qsource', 0.001, 0.0, 'kW'),
    'Steam heating (kW)': Variable('Qsteam', 0.001, 0.0, 'kW'),
    'Salt charging (kW)': Variable('Qcharge', 0.001, 0.0, 'kW'),
    'Salt discharging (kW)': Variable('Qdischarge', 0.001, 0.0, 'kW'),
    'Electrical power (kW)': Variable('cycle_electric_W', 0.001, 0.0, 'kW'),
    'Turbine shaft power (kW)': Variable('turbine_shaft_W', 0.001, 0.0, 'kW'),
    'Feedwater pump shaft power (kW)': Variable('feedpump_shaft_W', 0.001, 0.0, 'kW'),
    'Condenser heat rejection (kW)': Variable('condenser_heat_W', 0.001, 0.0, 'kW'),
    'Water mass flow (kg/s)': Variable(None, 1.0, 0.0, 'kg/s'),
}


def values(result, config, name):
    spec = VARIABLES[name]
    if name == 'Cold tank mass (kg)':
        a = np.asarray(config['salt_mass_kg'] - np.asarray(result['hot_salt_kg'], dtype=float))
    elif name == 'Hot salt inventory (%)':
        a = 100 * np.asarray(result['hot_salt_kg'],dtype=float) / config['salt_mass_kg']
    elif name == 'Turbine inlet margin above saturation (°C)':
        from CoolProp.CoolProp import PropsSI
        sat = PropsSI('T','P',float(config['boiler_pressure_Pa']),'Q',1,'Water')
        a = np.asarray(result['steam_T1_K'],dtype=float) - sat
    elif name.startswith('State ') and 'specific volume' in name:
        rho=np.asarray(result[spec.key],dtype=float)
        a=np.full(rho.shape,np.nan,dtype=float)
        np.divide(1.,rho,out=a,where=np.isfinite(rho)&(rho>0))
    elif name in ('State 3 · condenser outlet enthalpy (kJ/kg)',
                  'State 4 · pump outlet enthalpy (kJ/kg)','Specific pump work (kJ/kg)'):
        from thermolab.rankine_states import pump_enthalpies
        h3,h4=pump_enthalpies(config)
        h={'State 3 · condenser outlet enthalpy (kJ/kg)':h3,
           'State 4 · pump outlet enthalpy (kJ/kg)':h4,
           'Specific pump work (kJ/kg)':(h4-h3)/1000}[name]
        a=np.full(len(result['t']),h,dtype=float)
        if name=='Specific pump work (kJ/kg)':return a
    elif name=='Specific turbine work (kJ/kg)':
        a=(np.asarray(result['steam_h1'],dtype=float)-np.asarray(result['turbine_out_h2'],dtype=float))/1000
        return a
    elif spec.key is None:
        a = np.full(len(result['t']), config['water_flow_kg_s'], dtype=float)
    else:
        a = np.asarray(result[spec.key], dtype=float)
    return a * spec.factor + spec.offset


def plot_table(result, config, names):
    frame = pd.DataFrame({'Time (s)': np.asarray(result['t'], dtype=float)})
    for name in names:
        frame[name] = values(result, config, name)
    return frame


def make_plot(result, config, names, height=395):
    """Plot up to three variables with one consistent physical unit per chart."""
    if not names:
        raise ValueError('Select at least one variable.')
    if len(names) > 3:
        raise ValueError('Select no more than three variables per chart.')
    units = {VARIABLES[name].unit for name in names}
    if len(units) != 1:
        raise ValueError('Cannot mix units on a common y-axis.')
    unit = next(iter(units))
    fig = go.Figure()
    palette = ['#2383a9', '#d38b41', '#40a27a']
    ts = np.asarray(result['t'], dtype=float)
    for i, name in enumerate(names):
        # Time-step oscillations, controller switching and phase boundaries are
        # deliberately preserved; no artificial interpolation or smoothing.
        vals = values(result, config, name)
        hover = '%{y:.3f} '+unit+'<extra>%{fullData.name}</extra>'
        fig.add_trace(go.Scatter(x=ts, y=vals, name=name, mode='lines',
                                 line=dict(color=palette[i], width=2),
                                 connectgaps=False, hovertemplate=hover))
    if 'Steam exhaust temperature (°C)' in names:
        sat = np.asarray(result.get('T_state3_K', []), dtype=float)
        sat = sat[np.isfinite(sat)]
        if sat.size:
            fig.add_hline(y=float(sat[0]-273.15), line_dash='dot',
                          line_color='#9b9fa9', annotation_text='Saturation T',
                          annotation_position='top left')
    if 'Turbine exhaust quality x₂' in names:
        fig.add_hline(y=0.9, line_dash='dot', line_color='#b95358',
                      annotation_text='Minimum x₂ = 0.90', annotation_position='bottom left')
    if 'Turbine inlet margin above saturation (°C)' in names:
        fig.add_hline(y=0., line_dash='dot', line_color='#b95358',
                      annotation_text='Saturation boundary', annotation_position='top left')
    trip = result.get('rankine_trip_time_s')
    if trip is not None:
        fig.add_vline(x=float(trip), line_dash='dash', line_color='#b95358')
    thermal_stop = result.get('failure_time_s')
    if thermal_stop is not None and (trip is None or abs(float(thermal_stop)-float(trip)) > 1e-4):
        fig.add_vline(x=float(thermal_stop), line_dash='dash', line_color='#ca8d32')
    title = names[0] if len(names) == 1 else ' / '.join(names)
    fig.update_layout(title={'text':title,'font':{'size':13}},
                      height=height,margin={'l':46,'r':18,'t':43,'b':48},
                      xaxis_title='Time (s)', yaxis_title=unit,
                      paper_bgcolor='white',plot_bgcolor='white',
                      font={'size':11}, hovermode='x unified',
                      legend={'orientation':'h','y':-0.32,'font':{'size':10}},
                      xaxis={'gridcolor':'#edf2f6','zeroline':False},
                      yaxis={'gridcolor':'#edf2f6','zeroline':False})
    return fig


def exhaust_temperature_explanation(result, config):
    sat = np.asarray(result.get('T_state3_K', []), dtype=float)
    sat = sat[np.isfinite(sat)]
    sat_temp = f'{sat[0]-273.15:.1f}°C' if sat.size else 'the saturation temperature'
    return (f'At {config["condenser_pressure_Pa"]/1000:.0f} kPa, two-phase turbine exhaust stays at '
            f'about {sat_temp} (dotted line); peaks above it indicate calculated superheat. '
            'Very rapid repeated peaks may reflect simplified controller switching or numerical behavior, '
            'not real measured turbine dynamics. No smoothing has been applied.')


def controller_switching_diagnostics(result, *, min_heat_W=100.0):
    """Count sustained on/off salt-charger switching in the *raw* solver output.

    Reporting only: no filtering, hysteresis, or alteration of the model.
    """
    t = np.asarray(result['t'], dtype=float)
    q = np.asarray(result['Qcharge'], dtype=float)
    valid = np.isfinite(t) & np.isfinite(q)
    t, q = t[valid], q[valid]
    active = q > min_heat_W
    change_indices = np.flatnonzero(np.diff(active.astype(np.int8)) != 0) + 1
    switches = int(len(change_indices))
    if len(t) < 3 or switches == 0:
        return {'switches': switches, 'per_minute': 0.0, 'possible_chatter': False, 'minimum_dwell_s': None}
    duration = max(t[-1] - t[0], 1.)
    dt = float(np.median(np.diff(t)))
    dwell = np.diff(t[np.r_[0, change_indices, len(t)-1]])
    minimum_dwell = float(np.min(dwell)) if len(dwell) else None
    # Flag a high-frequency regime relative to the sample period, not a
    # slow, intentional on/off response to an oscillating heat input.
    closely_spaced = np.sum(np.diff(t[change_indices]) <= 3.01*dt) if switches > 1 else 0
    chatter = switches >= 8 and closely_spaced >= 5
    return {'switches': switches, 'per_minute': 60*switches/duration,
            'possible_chatter': bool(chatter), 'minimum_dwell_s': minimum_dwell}


def relationship_plot(result, config, x_name, y_name):
    """Explore one *run's* response as a relationship, rather than vs time."""
    x,y=values(result,config,x_name),values(result,config,y_name)
    t=np.asarray(result['t'],float)
    usable=np.isfinite(x)&np.isfinite(y)&np.isfinite(t)
    fig=go.Figure()
    if np.any(usable):
        fig.add_trace(go.Scatter(x=x[usable],y=y[usable],mode='lines+markers',
           line=dict(color='#8ca8b7',width=1),marker=dict(size=5,color=t[usable],
           colorscale='Viridis',colorbar=dict(title='Time (s)',thickness=10)),
           customdata=t[usable],
           hovertemplate='x: %{x:.4g}<br>y: %{y:.4g}<br>t: %{customdata:.1f} s<extra></extra>'))
    fig.update_layout(height=405,margin=dict(l=56,r=24,t=28,b=58),
         xaxis_title=x_name,yaxis_title=y_name,plot_bgcolor='white',paper_bgcolor='white',font=dict(size=11))
    return fig


# ----- Two-run comparison plots (formerly comparison_plots.py) -----
# Replays each saved configuration with the same unmodified physics solver;
# the small bounded cache avoids recomputing data for multiple plot panels.
@lru_cache(maxsize=8)
def replay(config_json):
    return run_option3(Plant(**json.loads(config_json)))


def build_comparison_plot(a, b, names, *, height=420):
    if not names: raise ValueError('Select at least one variable.')
    if len(names)>3: raise ValueError('Use no more than three variables per plot.')
    units={VARIABLES[n].unit for n in names}
    if len(units)!=1: raise ValueError('Use one physical unit per chart.')
    fig=go.Figure()
    for run_idx,case in enumerate([a,b]):
        cfg=case['config']
        result=replay(json.dumps(cfg,sort_keys=True))
        tt=np.asarray(result['t'],float)
        for j,name in enumerate(names):
            yy=values(result,cfg,name)
            fig.add_trace(go.Scatter(x=tt,y=yy,name=f'{case.get("name") or "Run " + str(case["seq"])} · {name}',
                mode='lines',connectgaps=False,
                line=dict(color=('#218db6' if run_idx==0 else '#d88949'),width=2.5,dash=['solid','dash','dot'][j]),
                hovertemplate='%{y:.3f} '+next(iter(units))+'<extra>%{fullData.name}</extra>'))
        if result.get('rankine_trip_time_s') is not None:
            fig.add_vline(x=float(result['rankine_trip_time_s']),line_dash='dot',
                          line_color=('#218db6' if run_idx==0 else '#d88949'))
    if 'Turbine exhaust quality x₂' in names:
        fig.add_hline(y=.90,line_color='#c75a66',line_dash='dash',annotation_text='Minimum exhaust quality = 0.90')
    if 'Turbine inlet margin above saturation (°C)' in names:
        fig.add_hline(y=0,line_color='#c75a66',line_dash='dash',annotation_text='Dry inlet threshold')
    fig.update_layout(height=height,plot_bgcolor='white',paper_bgcolor='white',
        margin=dict(l=50,r=12,t=30,b=54),xaxis_title='Time (s)',yaxis_title=next(iter(units)),
        legend=dict(orientation='h',y=-.33,font=dict(size=10)),hovermode='x unified',
        font=dict(size=11))
    return fig
