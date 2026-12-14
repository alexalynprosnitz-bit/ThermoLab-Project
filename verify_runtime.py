"""Run this ONCE in the user's installed environment for real-CoolProp checks.
Does not change the selected Free Play design or persistent case/mission history.
"""
from dataclasses import asdict,replace
import math
import numpy as np
from thermolab.option3_model import Plant,run_option3
from thermolab.option3_visual import render_markup

def check(name,p):
    result=run_option3(p)
    assert len(result['t'])>10 and len(result['t'])==len(result['Qsteam'])
    assert np.all(np.isfinite(result['Qsource']))
    assert np.all(np.isfinite(result['Qsteam']))
    assert abs(result['energy_balance_residual_J'])<1e-2
    assert abs(result['helium_balance_residual_J'])<1e-2
    assert np.all(result['hot_salt_kg']>=0)
    assert np.all(result['hot_salt_kg']<=p.salt_mass_kg+1e-6)
    assert np.all(result['T_hot_tank']<=838.15+1e-4)
    assert np.all(result['T_cold_tank']>=563.15-1e-4)
    html=render_markup(result,asdict(p))
    assert 'valve-charge-text' in html and 'btn-play' in html
    power=np.nan_to_num(result['cycle_electric_W'],nan=0,posinf=0,neginf=0)
    energy=float(np.trapezoid(power,result['t'])/3.6e6)
    print(f'{name:>11}: electricity={energy:8.3f} kWh, helium residual={result["helium_balance_residual_J"]:.3g} J, combined residual={result["energy_balance_residual_J"]:.3g} J, trip={result.get("rankine_trip_reason")}')
    return result

if __name__=='__main__':
    print('Running thermodynamic validation with REAL CoolProp; this can expose remaining modeling issues.')
    import CoolProp.CoolProp # noqa: F401
    p=Plant()
    check('constant',replace(p,profile='constant'))
    check('ramp',replace(p,profile='ramp'))
    check('sinusoidal',replace(p,profile='sinusoidal'))
    print('Basic real-CoolProp checks completed. Individual real-world hardware behavior is outside this educational model.')
