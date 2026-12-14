"""Real-CoolProp charger controller check for the v7.8 valve dwell revision.

A failure prints explicit findings; it doesn't conceal operating-limit trips.
Use alongside the complete `verify_physics_real.py` textbook validation.
"""
from dataclasses import replace
import json
from pathlib import Path
import sys
import numpy as np
from thermolab.option3_model import Plant,run_option3


def main():
    try:
        from CoolProp.CoolProp import PropsSI  # noqa: F401
    except ImportError:
        print('NOT TESTED: install CoolProp first: python3 -m pip install -r requirements.txt')
        return 2
    # Reproduce the near-target scenario used for the original chatter example.
    p=replace(Plant(), profile='constant', source_base_kW=274.5,
              salt_mass_kg=3400, initial_hot_fraction=.8,
              max_salt_flow_kg_s=1.15, max_helium_charge_fraction=.4,
              water_flow_kg_s=.08, boiler_pressure_Pa=3e6,
              condenser_pressure_Pa=25e3, desired_steam_heat_kW=270,
              helium_flow_kg_s=.55, UA_direct_W_K=2200,
              UA_charge_W_K=1300, UA_discharge_W_K=1500,
              eta_turbine=.8, eta_pump=.75, simulation_duration_s=1000)
    r=run_option3(p)
    t=np.asarray(r['t'],dtype=float)
    active=np.nan_to_num(np.asarray(r['salt_charge_flow'],dtype=float),nan=0.0)>1.e-6
    switch_idx=np.flatnonzero(np.diff(active.astype(int))!=0)+1
    starts=np.flatnonzero(np.diff(active.astype(int))==1)+1
    ends=np.flatnonzero(np.diff(active.astype(int))==-1)+1
    min_closed=float('inf')
    for i in starts:
        prev=ends[ends<i]
        if len(prev):min_closed=min(min_closed,t[i]-t[prev[-1]])
    finite=np.isfinite(r['helium_charge_fraction'])
    maxvalve=float(np.max(r['helium_charge_fraction'][finite])) if finite.any() else 0.0
    report={
        'used_actual_CoolProp':True,
        'charge_switches':int(len(switch_idx)),
        'minimum_closed_duration_s':min_closed if np.isfinite(min_closed) else None,
        'max_helium_charge_fraction':maxvalve,
        'valve_fraction_limit':p.max_helium_charge_fraction,
        'helium_energy_residual_J':float(r['helium_balance_residual_J']),
        'whole_thermal_energy_residual_J':float(r['energy_balance_residual_J']),
        'rankine_trip_reason':r['rankine_trip_reason'],
        'thermal_limit':r['failure_reason'],
        'completed_duration_s':float(r['completed_duration_s']),
    }
    report['passed']=bool(
        (min_closed>=30-1.e-6 or not np.isfinite(min_closed)) and
        maxvalve<=p.max_helium_charge_fraction+1.e-9 and
        abs(report['helium_energy_residual_J'])<.01 and
        abs(report['whole_thermal_energy_residual_J'])<.01
    )
    out=Path(__file__).resolve().parent/'validation_results'
    out.mkdir(exist_ok=True)
    (out/'controller_audit.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1

if __name__=='__main__':sys.exit(main())
