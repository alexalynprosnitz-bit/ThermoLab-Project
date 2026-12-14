"""Internal algebra and guardrail smoke tests with MOCK water props.
This is NOT validation of real steam thermodynamics; requires real CoolProp later.
"""
import sys,types,math
import numpy as np
from dataclasses import replace
from thermolab.option3_model import Plant,run_option3,_validate,_hx,SALT_MIN_K,SALT_MAX_K

def mock_props(out,key1,val1,key2,val2,fluid):
    v={key1:val1,key2:val2}
    P=v['P']; Tsat=343.15 + np.log(P/30000)/np.log(5e6/30000)*193.7
    hf=4200*(Tsat-273.15); hg=hf+ (2350e3-(P-30000)/(5e6-30000)*620e3)
    if out=='H' and 'Q' in v:return hf + v['Q']*(hg-hf)
    if out=='T' and 'Q' in v:return Tsat
    if out=='S' and 'Q' in v:return 600.
    if out=='H' and 'S' in v:
        if v['S']<=600: return 4200*(Tsat-273.15)+0.001*(P-30000) if P<=30e3 else 4200*(343.15-273.15)+0.001*(P-30000)
        return v['S']*1000.-600000
    if out=='H' and 'T' in v:
        T=v['T'];return 4200*(T-273.15) if T<=Tsat else hg+2300*(T-Tsat)
    if out=='T' and 'H' in v:
        h=v['H'];return 273.15+h/4200 if h<hf else (Tsat if h<=hg else Tsat+(h-hg)/2300)
    if out=='S' and 'H' in v:return v['H']/1000
    raise ValueError((out,v))

coolprop=types.ModuleType('CoolProp')
sub=types.ModuleType('CoolProp.CoolProp');sub.PropsSI=mock_props
sys.modules['CoolProp']=coolprop;sys.modules['CoolProp.CoolProp']=sub

p=Plant()
for bad in [replace(p,source_base_kW=float('nan')),
            replace(p,salt_mass_kg=10000),
            replace(p,hot_tank_initial_T_K=903.15),
            replace(p,source_amplitude_kW=100),
            replace(p,water_flow_kg_s=-0.1)]:
    try:_validate(bad);raise AssertionError('Bad input accepted')
    except ValueError:pass

for mode in ['constant','ramp','sinusoidal']:
    try:
        r=run_option3(replace(p,profile=mode))
        print(mode,'status',dict(zip(*np.unique(r['operating_status'],return_counts=True))),
              'source kW',round(np.mean(r['Qsource'])/1000,2),
              'steam kW min/max',round(min(r['Qsteam'])/1000,2),round(max(r['Qsteam'])/1000,2),
              'hot tank',round(min(r['T_hot_tank'])-273.15,2),round(max(r['T_hot_tank'])-273.15,2),
              'cold tank',round(min(r['T_cold_tank'])-273.15,2),round(max(r['T_cold_tank'])-273.15,2),
              'helium',round(min(r['T_helium'])-273.15,2),round(max(r['T_helium'])-273.15,2),
              'energy residual',r['energy_balance_residual_J'])
        assert np.all(np.isfinite(r['Qsteam']))
        assert abs(r['energy_balance_residual_J'])<1e-3
        assert abs(r['helium_balance_residual_J'])<1e-3
        assert np.min(r['T_cold_tank'])>=SALT_MIN_K-1e-5
        assert np.max(r['T_hot_tank'])<=SALT_MAX_K+1e-5
        assert not np.any((r['operating_status']!='OK') & np.isfinite(r['turbine_net_W']))
        assert not np.any((r['operating_status']!='OK') & np.isfinite(r['cycle_electric_W']))
        assert np.all((r['hot_salt_kg']>=0)&(r['hot_salt_kg']<=p.salt_mass_kg))
        print(' qcharge max',round(np.max(r['Qcharge'])/1000,1),'kW', 'charge flow max',np.max(r['salt_charge_flow']))
    except Exception as ex:
        print('FAIL',mode,str(ex));raise
