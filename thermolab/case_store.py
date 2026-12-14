# Saves Free Play runs which can be used in comparison mode

from pathlib import Path
from thermolab import data_path
import json
import math
import os
import tempfile
from datetime import datetime
import numpy as np
from thermolab.energy_metrics import energy_weighted_efficiency

DATA_FILE = data_path('.thermolab_cases.json')
SERIES = ('t', 'Qsource', 'Qdirect', 'Qcharge', 'Qdischarge','Qsteam',
          'T_helium','T_hot_tank','T_cold_tank','hot_salt_kg','salt_charge_flow',
          'salt_discharge_flow', 'helium_charge_fraction', 'steam_T1_K',
          'steam_T2_K','T_state3_K','T_state4_K', 'rho_state1',
          'rho_state2', 'rho_state3','rho_state4', 'turbine_x2',
          'cycle_electric_W','turbine_shaft_W','feedpump_shaft_W',
          'condenser_heat_W','rankine_electric_efficiency')


def _number(x):
    try:
        val=float(x)
        return val if math.isfinite(val) else None
    except (ValueError, TypeError):
        return None


def _mean(result, key, scale=1):
    arr=np.asarray(result[key],float)
    return _number(np.nanmean(arr)/scale) if np.any(np.isfinite(arr)) else None


def _sample(result, key, positions):
    arr=np.asarray(result[key])
    return [_number(arr[i]) for i in positions]


def load_cases():
    if not DATA_FILE.exists():
        return []
    try:
        data=json.loads(DATA_FILE.read_text(encoding='utf-8'))
        if not isinstance(data,list):
            return []
        # Historic cases stored the arithmetic mean of instantaneous
        # efficiencies. Those values must not be compared with the new
        # energy-weighted metric: mark them unavailable until re-simulated.
        for case in data:
            if case.get('efficiency_basis')!='energy_integrals_v1':
                case.get('metrics',{}).update(thermal_eff_pct=None,overall_eff_pct=None)
        return data
    except (OSError, json.JSONDecodeError):
        return []


def _save(cases):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.thermolab_',suffix='.tmp',dir=DATA_FILE.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(cases,f,allow_nan=False,ensure_ascii=False,separators=(',',':'))
        os.replace(tmp,DATA_FILE)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def record_case(config,result,name=None):
    """Persist a solved case; avoid duplicate case from page refresh."""
    cases=load_cases()
    cfg={k:(float(v) if isinstance(v,np.number) else v) for k,v in config.items() if not k.startswith('_')}
    ts=np.asarray(result['t'],dtype=float)
    # Precompute quantitative metrics from full resolution, not downsampled series.
    electric=np.nan_to_num(np.asarray(result['cycle_electric_W'],dtype=float),nan=0,posinf=0,neginf=0)
    energy=float(np.trapezoid(electric,ts)/3.6e6)
    energy=round(energy,8)
    if name is None and cases and cases[-1].get('config')==cfg and cases[-1].get('efficiency_basis')=='energy_integrals_v1' and abs(cases[-1]['metrics']['electricity_kWh']-energy)<1e-8:
        return cases[-1]
    step=max(1,int(math.ceil(len(ts)/360)))
    ix=list(range(0,len(ts),step))
    if ix[-1]!=len(ts)-1:ix.append(len(ts)-1)
    live=np.asarray(result.get('turbine_x2',[]),dtype=float)
    live=live[np.isfinite(live) & (live>=0) & (live<=1)]
    trip=result.get('rankine_trip_time_s')
    stats=dict(
        electricity_kWh=energy,
        electric_mean_kW=_number(energy*3600/max(ts[-1]-ts[0],1e-9)),
        thermal_eff_pct=_number(100*energy_weighted_efficiency(result,'Qsteam')),
        overall_eff_pct=_number(100*energy_weighted_efficiency(result,'Qsource')),
        helium_input_kW=_mean(result,'Qsource',1000),
        steam_heat_kW=_mean(result,'Qsteam',1000),
        direct_heat_kW=_mean(result,'Qdirect',1000),
        charge_heat_kW=_mean(result,'Qcharge',1000),
        discharge_heat_kW=_mean(result,'Qdischarge',1000),
        condenser_reject_kW=_mean(result,'condenser_heat_W',1000),
        turbine_shaft_kW=_mean(result,'turbine_shaft_W',1000),
        pump_shaft_kW=_mean(result,'feedpump_shaft_W',1000),
        turbine_inlet_C=_mean(result,'steam_T1_K')-273.15,
        turbine_exhaust_C=_mean(result,'steam_T2_K')-273.15,
        feedpump_out_C=_mean(result,'T_state4_K')-273.15,
        turbine_quality_min=float(np.min(live)) if len(live) else None,
        hot_tank_final_kg=_number(result['hot_salt_kg'][-1]),
        hot_tank_final_C=_number(result['T_hot_tank'][-1]-273.15),
        cold_tank_final_C=_number(result['T_cold_tank'][-1]-273.15),
        helium_final_C=_number(result['T_helium'][-1]-273.15),
        operating_duration_s=float(trip) if trip is not None else float(result['completed_duration_s']),
        helium_balance_residual_J=_number(result.get('helium_balance_residual_J')),
        combined_balance_residual_J=_number(result.get('energy_balance_residual_J')),
    )
    entry={
        'id':f'run{max([int(c.get("seq",0)) for c in cases],default=0)+1}',
        'seq':max([int(c.get('seq',0)) for c in cases],default=0)+1,
        'created_at':datetime.now().strftime('%Y-%m-%d %H:%M'),
        'name':(str(name).strip()[:70] if name and str(name).strip() else f'Run {max([int(c.get("seq",0)) for c in cases],default=0)+1}'),
        'config':cfg,
        'efficiency_basis':'energy_integrals_v1',
        'metrics':stats,
        'trip_reason':result.get('rankine_trip_reason'),
        'series':{k:_sample(result,k,ix) for k in SERIES if k in result}
    }
    cases.append(entry)
    _save(cases[-80:])
    return entry


def remove_case(case_id):
    cases=load_cases()
    _save([c for c in cases if c['id']!=case_id])


def label(case):
    cfg=case['config']; st=case['metrics'];
    return f"{case.get('name') or 'Run '+str(case['seq'])} · {cfg['profile']} · {st['electricity_kWh']:.2f} kWh"
