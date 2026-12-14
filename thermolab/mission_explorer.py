"""Read-only mission plotting choices, definitions and across-run sensitivity.

All figures use actual solver outputs. Mission restrictions and success criteria
remain in mission_app.py. Neither module modifies the thermodynamic model.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from thermolab.freeplay_plots import VARIABLES, make_plot, relationship_plot

INPUTS = {
    0: [('source_base_kW','Source heating (kW)',1.)],
    1: [('helium_flow_kg_s','Helium flow (kg/s)',1.),('UA_direct_W_K','Steam-generator UA (W/K)',1.),('water_flow_kg_s','Water flow (kg/s)',1.)],
    2: [('initial_hot_fraction','Initially hot salt (%)',100.),('salt_mass_kg','Total salt inventory (kg)',1.),('max_salt_flow_kg_s','Salt flow limit (kg/s)',1.),('UA_discharge_W_K','Preheater UA (W/K)',1.)],
    3: [('desired_steam_heat_kW','Steam-heat target (kW)',1.),('max_helium_charge_fraction','Maximum helium to charger (%)',100.),('UA_charge_W_K','Charger UA (W/K)',1.)],
    4: [('boiler_pressure_Pa','Boiler pressure (MPa)',1e-6),('condenser_pressure_Pa','Condenser pressure (kPa)',1e-3),('water_flow_kg_s','Water flow (kg/s)',1.),('eta_turbine','Turbine efficiency',1.),('eta_pump','Pump efficiency',1.)],
    5: [('desired_steam_heat_kW','Steam-heat target (kW)',1.),('max_helium_charge_fraction','Maximum helium to charger (%)',100.),('helium_flow_kg_s','Helium flow (kg/s)',1.),('max_salt_flow_kg_s','Salt flow capacity (kg/s)',1.),('boiler_pressure_Pa','Boiler pressure (MPa)',1e-6),('condenser_pressure_Pa','Condenser pressure (kPa)',1e-3),('water_flow_kg_s','Water flow (kg/s)',1.)],
}
STAGE_VARIABLES = {
    0: ['Helium heat input (kW)','Steam heating (kW)','Electrical power (kW)','Helium temperature (°C)','Turbine inlet margin above saturation (°C)'],
    1: ['Helium temperature (°C)','Helium heat input (kW)','Water mass flow (kg/s)','Steam inlet temperature (°C)','State 1 · turbine inlet enthalpy (kJ/kg)','State 4 · pump outlet enthalpy (kJ/kg)','Steam heating (kW)','Electrical power (kW)','State 1 · specific volume (m³/kg)'],
    2: ['Hot tank mass (kg)','Salt discharging flow (kg/s)','Hot salt inventory (%)','Salt discharging flow (kg/s)','Salt discharging (kW)','Steam heating (kW)','Hot tank temperature (°C)'],
    3: ['Helium charging fraction (%)','Helium temperature (°C)','Salt charging (kW)','Salt discharging (kW)','Steam heating (kW)','Hot tank mass (kg)','Helium temperature (°C)'],
    4: ['Feedwater pump shaft power (kW)','Specific pump work (kJ/kg)','Turbine shaft power (kW)','Electrical power (kW)','State 1 · turbine inlet enthalpy (kJ/kg)','State 2 · turbine exhaust enthalpy (kJ/kg)','State 3 · condenser outlet enthalpy (kJ/kg)','State 4 · pump outlet enthalpy (kJ/kg)','Steam inlet temperature (°C)','Turbine exhaust quality x₂','State 4 · specific volume (m³/kg)'],
    5: ['Electrical power (kW)','Helium temperature (°C)','Steam heating (kW)','Helium charging fraction (%)','Turbine exhaust quality x₂','Steam inlet temperature (°C)','Hot tank mass (kg)','Rankine electrical efficiency (%)'],
}
PRESET = {
    0: [['Helium heat input (kW)','Steam heating (kW)'],['Electrical power (kW)']],
    1: [['Steam inlet temperature (°C)'],['Steam heating (kW)']],
    2: [['Steam heating (kW)','Salt discharging (kW)'],['Hot tank mass (kg)']],
    3: [['Steam heating (kW)','Salt charging (kW)','Salt discharging (kW)'],['Helium charging fraction (%)']],
    4: [['Turbine shaft power (kW)','Electrical power (kW)'],['Feedwater pump shaft power (kW)']],
    5: [['Electrical power (kW)'],['Turbine exhaust quality x₂']],
}
GLOSSARY = {
    0: [('Q̇steam','Rate of heat added to Rankine working fluid'),('Q̇direct','Heat transferred directly from helium'),('Q̇discharge','Heat transferred from hot salt to water'),('Ẇelectric','Net electrical power'),('ηg, ηm','Generator and feedwater-pump motor efficiencies'),('ṁw','Water mass flow rate'),('h1, h2, h3, h4','Specific enthalpy of Rankine states 1–4')],
    1: [('CHe','Lumped helium heat capacity'),('UAi','Conductance of an individual exchanger cell (finite-UA solver)'),('THe','Helium loop temperature'),('ṁHe','Helium mass flow (control)'),('ṁw','Feedwater mass flow (control)'),('Q̇steam','Rate of heat added to Rankine water'),('h1, h4','Water enthalpies at turbine inlet and pump outlet')],
    2: [('mhot(0)','Initial hot-tank salt mass'),('msalt,total','Total salt mass in BOTH tanks (same as Free Play “Total salt mass”)'),('fhot,0','Initially hot fraction, between 0 and 1'),('ṁcharge','Mass flow of salt from cold tank to hot tank'),('ṁdischarge','Mass flow from hot tank to cold tank'),('Q̇steam, Q̇direct, Q̇discharge','Total steam heating, direct helium heating, and storage heating')],
    3: [('fHe,charge','Actual fraction of helium diverted into storage charger'),('fmax','Maximum allowed helium diversion (controlled)'),('Q̇source','Prescribed heat input into helium'),('Q̇target','Target heat delivery to Rankine working fluid (controlled)'),('Q̇direct, Q̇discharge','Direct and stored heat entering the Rankine cycle')],
    4: [('P3','Condenser outlet/low prescribed pressure'),('P4','Pump outlet/high prescribed pressure'),('ΔPpump','Pump pressure rise, P4 − P3'),('h3, h4','Actual pump inlet/outlet specific enthalpy'),('h4s, h2s','Isentropic pump/turbine outlet enthalpies'),('ηp, ηt','Pump and turbine isentropic efficiencies'),('ṁw','Water mass flow rate'),('v3','Specific volume of liquid entering pump'),('Ẇpump, Ẇturbine','Pump shaft input and turbine shaft output'),('ηg, ηm','Generator and motor electrical efficiencies')],
    5: [('Q̇steam','Total heat transferred to the Rankine cycle'),('Q̇direct','Heat from helium directly into water'),('Q̇discharge','Heat from salt into water'),('Eelectric','Cumulative net electrical energy (power integrated in time)'),('tf','Completed simulation duration')],
}


def run_summary_table(index,records,stage_metrics):
    """Inputs and outputs on each row; no inferred control setting."""
    rows=[]
    for j,rec in enumerate(records):
        cfg=rec['params']; m=rec['metrics']; row={'Run':j+1}
        for key,label,factor in INPUTS[index]:
            row[label]=round(float(cfg[key])*factor,4)
        if index==2:
            row['Initially hot mass (kg)']=round(float(cfg['initial_hot_fraction'])*float(cfg['salt_mass_kg']),2)
        for key,label,unit in stage_metrics[index]:
            value=m.get(key)
            row[f'{label} ({unit})']=round(float(value),3) if value is not None and np.isfinite(value) else None
        row['Turbine']='OK' if not m.get('trip') else str(m['trip']).replace('_',' ').title()
        rows.append(row)
    return pd.DataFrame(rows)


def response_figure(index, records, input_key, metric_key, metric_label):
    label,factor=next((lbl,f) for key,lbl,f in INPUTS[index] if key==input_key)
    points=[]
    for i,rec in enumerate(records):
        y=rec['metrics'].get(metric_key)
        if y is not None and np.isfinite(y):
            points.append((i+1,float(rec['params'][input_key])*factor,float(y)))
    fig=go.Figure()
    if points:
        seq,x,y=map(list,zip(*points))
        fig.add_trace(go.Scatter(x=x,y=y,mode='markers+lines+text',text=[f'Run {j}' for j in seq],
             textposition='top center',line=dict(color='#7ca8bb',width=1.5),
             marker=dict(color='#2788a9',size=11),
             hovertemplate='%{text}<br>x: %{x:.4g}<br>y: %{y:.4g}<extra></extra>'))
    fig.update_layout(xaxis_title=label,yaxis_title=metric_label, height=350,
         margin=dict(l=50,r=20,t=24,b=58),plot_bgcolor='white',paper_bgcolor='white',font=dict(size=11))
    return fig


# Mission instructional descriptions. These interpret actual adjustable
# parameters without modifying solver behavior. Results must be tested in runs.
CONTROL_LESSONS = {
    0: [
        ('Source heating baseline (kW)', 'Prescribes thermal input into circulating helium.', 'Higher input can supply more steam heat and work, but can exceed turbine/helium limits.'),
        ('Ramp target, start, duration', 'Determine when and how quickly source heating falls/rises.', 'Rapid decreases test storage discharge; long low-heat periods reveal inventory depletion.'),
        ('Sinusoidal amplitude and period', 'Determine how strongly and how frequently source power oscillates.', 'Larger amplitude or shorter period may challenge controller and finite-rate storage response.'),
        ('Simulation duration', 'Sets the required time interval for integrated net electrical energy.', 'Longer runs can expose storage depletion or thermal trips; compare strategies at the same duration.'),
        ('Turbine and feedwater pump', 'Convert steam enthalpy drop into shaft work; pump consumes work.', 'Net energy is the integral of generator output MINUS pump electrical demand.'),
        ('Operating limits', 'Dry inlet steam, exhaust moisture and hot-loop temperatures constrain feasibility.', 'A high peak power is not valuable if a limit trips the cycle early.'),
    ],
    1: [
        ('Helium mass flow', 'Changes helium heat-capacity rate ṁHe cp, the maximum heat transported per K.', 'Check Q̇ directly to water and helium temperature; larger ṁ alone need not yield more power.'),
        ('Steam-generator UA', 'Changes maximum exchanger thermal conductance.', 'Check Q̇direct; a UA increase has little effect if the temperature difference/available heat is limiting.'),
        ('Feedwater mass flow', 'Changes water enthalpy gain per kilogram for the same delivered heat.', 'Check h₁, T₁, exhaust quality and electrical energy; excessive flow may cause wet inlet.'),
    ],
    2: [
        ('Total salt mass', 'Sets combined inventory of hot and cold tanks; initial energy changes if initial fraction is held.', 'How long does storage supply heat before depletion? For a fair operating comparison, hold total starting stored energy fixed.'),
        ('Initially hot salt (%)', 'Sets hot tank starting mass = fraction × total salt mass.', 'Check discharge duration, heat delivered to water and cold-tank capacity for charging.'),
        ('Salt flow capacity', 'Caps salt mass flow through charging/discharging exchanger.', 'May not affect outcomes when controller demands less than the limit.'),
        ('Salt-to-water UA', 'Changes discharge exchanger heat-transfer capability.', 'Check Q̇discharge and steam condition. Larger UA cannot create stored energy.'),
    ],
    3: [
        ('Steam-heating target', 'Determines when controller seeks to discharge storage or preserve direct steam heat.', 'Check Q̇steam variability, active charging and electrical energy, not target alone.'),
        ('Maximum helium charge fraction', 'Caps helium diverted from direct steam generator to storage.', 'Can store surplus now at the expense of direct heating; 0% means charger unavailable.'),
        ('Helium-to-salt UA', 'Changes charging exchanger conductance.', 'Compare salt charging heat only when valve actually opens.'),
    ],
    4: [
        ('Boiler pressure', 'Sets required feedwater pump discharge pressure; changes turbine expansion.', 'Check pump input, turbine shaft output, T₁ and x₂. Larger pressure is not always better.'),
        ('Condenser pressure', 'Sets turbine outlet pressure; lowering it can increase enthalpy drop.', 'Check turbine power AND wet exhaust quality x₂. Low pressure may cause an unsafe trip.'),
        ('Feedwater flow', 'Changes steam mass throughput, heat required and machine shaft power.', 'Check Q̇steam / ṁ, dry inlet margin and net electrical energy.'),
        ('Turbine efficiency', 'Changes actual turbine enthalpy drop relative to isentropic expansion.', 'Higher ηt can increase output and may make exhaust wetter; check x₂.'),
        ('Pump efficiency', 'Changes pump enthalpy rise for the same pressure increase.', 'Higher ηp reduces pump demand; pump and turbine output must both be included.'),
    ],
    5: [
        ('Helium circulation', 'Controls heat transport through finite-UA exchangers.', 'Check delivered heat and helium temperature against its safety limit.'),
        ('Storage flow and charge fraction', 'Control how much surplus heat is stored and when it is released.', 'Check effective dampening of source variations, not just final tank mass.'),
        ('Steam-heating target', 'Changes storage controller requests.', 'A request beyond available exchanger heat is not automatically delivered.'),
        ('Rankine pressures and water flow', 'Change steam properties, pump/turbine work, dry inlet and exhaust quality.', 'Maximize NET integrated electrical energy; reject any design that trips.'),
    ],
}

