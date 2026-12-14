# Purpose: calculates Rankine cycle state properties and related calculations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

STATE_KEYS = (('steam_T1_K','steam_h1','rho_state1'),
              ('steam_T2_K','turbine_out_h2','rho_state2'),
              ('T_state3_K',None,'rho_state3'),
              ('T_state4_K',None,'rho_state4'))
STATE_NAMES = ('Turbine inlet','Turbine outlet','Condenser outlet','Pump outlet')


def pump_enthalpies(config):
    from CoolProp.CoolProp import PropsSI
    low,high = float(config['condenser_pressure_Pa']),float(config['boiler_pressure_Pa'])
    h3 = PropsSI('H','P',low,'Q',0,'Water')
    s3 = PropsSI('S','P',low,'Q',0,'Water')
    h4s = PropsSI('H','P',high,'S',s3,'Water')
    return float(h3),float(h3+(h4s-h3)/float(config['eta_pump']))


def _valid(v):
    try:
        return float(v) if np.isfinite(float(v)) else None
    except (ValueError, TypeError, OverflowError):
        return None


def state_index(result,index):
    """Do not label the post-trip states as newly computed steam states."""
    trip=result.get('rankine_trip_time_s')
    if trip is not None and float(result['t'][index])>=trip:
        return max(0,int(np.searchsorted(result['t'],trip,side='left'))-1)
    return index


def snapshot(result,config,index):
    ix = state_index(result,index)
    try:
        h3,h4=pump_enthalpies(config)
    except (ImportError,ValueError,OverflowError):
        h3=h4=float('nan')
    pressures=[float(config['boiler_pressure_Pa']),float(config['condenser_pressure_Pa']),
               float(config['condenser_pressure_Pa']),float(config['boiler_pressure_Pa'])]
    output=[]
    for n,((tkey,hkey,rhokey),label,pres) in enumerate(zip(STATE_KEYS,STATE_NAMES,pressures),1):
        # The model freezes the last valid inlet/outlet states on trip. Ignore
        # terminal NaNs and do not fabricate a fluid state after shutdown.
        sample=ix if n in (1,2) else min(index,len(result['t'])-1)
        Tk=_valid(result[tkey][sample])
        h=_valid(result[hkey][sample]) if hkey else (h3 if n==3 else h4)
        rho=_valid(result[rhokey][sample]);v=(1./rho if rho is not None and rho>0 else None)
        output.append({'State':n,'Location':label,'Pressure (MPa)':round(pres/1e6,4),
                       'Temperature (°C)':round(Tk-273.15,3) if Tk is not None else None,
                       'Enthalpy (kJ/kg)':round(h/1000,3) if h is not None else None,
                       'Specific volume (m³/kg)':round(v,8) if v is not None else None})
    return pd.DataFrame(output)


def pv_figure(frame):
    """State point map; dashed connections only indicate component order."""
    fig=go.Figure()
    frame=frame.copy()
    ok=frame['Specific volume (m³/kg)'].notna() & (frame['Specific volume (m³/kg)']>0)
    ok &= frame['Pressure (MPa)'].notna() & (frame['Pressure (MPa)']>0)
    good=frame.loc[ok]
    if len(good):
        d=good.set_index('State')
        if all(i in d.index for i in (1,2,3,4)):
            xx=[d.loc[i,'Specific volume (m³/kg)'] for i in (1,2,3,4,1)]
            yy=[d.loc[i,'Pressure (MPa)'] for i in (1,2,3,4,1)]
            fig.add_trace(go.Scatter(x=xx,y=yy,mode='lines',name='Sequence guide (not process path)',
                                     line=dict(color='#aab6c4',width=1.5,dash='dot'),hoverinfo='skip'))
        fig.add_trace(go.Scatter(x=good['Specific volume (m³/kg)'],y=good['Pressure (MPa)'],
            text=['State '+str(i) for i in good['State']],mode='markers+text',textposition='top center',
            marker=dict(size=12,color=[{1:'#e2a04c',2:'#39a1c0',3:'#47a88d',4:'#697fb5'}[i] for i in good['State']],
                        line=dict(width=1,color='#fff')),
            customdata=good[['Temperature (°C)','Enthalpy (kJ/kg)']].to_numpy(),
            hovertemplate='%{text}<br>v = %{x:.6g} m³/kg<br>P = %{y:.4f} MPa<br>T = %{customdata[0]:.1f} °C<br>h = %{customdata[1]:.2f} kJ/kg<extra></extra>',
            showlegend=False))
    fig.update_layout(title=dict(text='Rankine P–v state points',font=dict(size=14)),height=385,
         margin=dict(l=38,r=20,t=43,b=43),xaxis=dict(title='Specific volume v (m³/kg)',type='log',dtick=1,gridcolor='#edf2f6'),
         yaxis=dict(title='Pressure P (MPa)',type='log',dtick=1,gridcolor='#edf2f6'),
         plot_bgcolor='white',paper_bgcolor='white',font=dict(size=11),showlegend=False)
    return fig
