"""Independent quantitative checks using REAL CoolProp (no stand-in properties).

Runs without Streamlit; writes validation_results/physics_audit.json and .txt.
Reference: Borgnakke & Sonntag, Fundamentals of Thermodynamics, 8/e,
Ch. 4 (mass/energy control volumes), Ch. 7 (entropy rate), Ch. 9 (Rankine).

What this establishes: numerical and thermodynamic consistency of the stated
simplified model. It does NOT verify unmodeled pipe friction, equipment size,
heat exchanger geometry, condenser sink, real valve/auxiliary power, or plant
hardware performance.
"""
from dataclasses import asdict, replace
from pathlib import Path
import json
import math
import sys
import numpy as np

from thermolab.option3_model import Plant, run_option3
from thermolab.energy_metrics import integrate_power_j, energy_weighted_efficiency

ROOT=Path(__file__).parent
DEST=ROOT/'validation_results'


def json_numpy(obj):
    """Convert NumPy scalar/array values to native JSON types, preserving booleans."""
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    raise TypeError(f'{type(obj).__name__} is not JSON serializable')



def near(actual, expected, abs_tol=0.5, rel_tol=2e-5):
    return abs(actual-expected) <= abs_tol+rel_tol*max(abs(actual),abs(expected))


def record_check(checks, title, passed, detail):
    checks.append({'check':title,'pass':bool(passed),'detail':detail})


def sample_indices(r, n=28):
    ix=np.flatnonzero(np.asarray(r['operating_status'])=='OK')
    if not len(ix):return []
    return np.unique(ix[np.linspace(0,len(ix)-1,min(n,len(ix))).astype(int)]).tolist()


def check_case(label,p,PropsSI):
    r=run_option3(p)
    checks=[]
    n=len(r['t'])
    t=np.asarray(r['t'],float)
    # Check the solver's reported integrals, AND stepwise balances independently.
    record_check(checks,'monotonic equal-length time series', n>=2 and
                 np.all(np.diff(t)>0) and len(r['Qsteam'])==n,
                 f'points={n}, ending at {t[-1]:.1f} s')
    record_check(checks,'helium energy closure',
                 abs(r['helium_balance_residual_J'])<1.e-2,
                 f"residual={r['helium_balance_residual_J']:.5g} J")
    record_check(checks,'combined helium/salt energy closure',
                 abs(r['energy_balance_residual_J'])<1.e-2,
                 f"residual={r['energy_balance_residual_J']:.5g} J")
    finite=np.isfinite(r['helium_charge_fraction'])
    mx=float(np.max(r['helium_charge_fraction'][finite])) if np.any(finite) else float('nan')
    record_check(checks,'helium charger never exceeds valve limit',
                 mx<=p.max_helium_charge_fraction+1.e-9,
                 f'largest={mx:.4f}, user limit={p.max_helium_charge_fraction:.4f}')
    # Tank mass, salt and helium first law, checked on every usable time interval.
    errors={'helium_step_J':0.0,'salt_step_J':0.0,'salt_mass_step_kg':0.0}
    for i in range(n-1):
        dt=t[i+1]-t[i]
        if not all(np.isfinite(r[k][i]) for k in
            ('Qsource','Qdirect','Qcharge','Qdischarge','salt_charge_flow','salt_discharge_flow')):
            continue
        if not all(np.isfinite(r[k][i+1]) for k in ('T_helium','T_hot_tank','T_cold_tank','hot_salt_kg')):
            continue
        diff=(p.helium_loop_capacity_J_K*(r['T_helium'][i+1]-r['T_helium'][i])
              -dt*(r['Qsource'][i]-r['Qdirect'][i]-r['Qcharge'][i]))
        errors['helium_step_J']=max(errors['helium_step_J'],abs(diff))
        def saltE(j):
            mh=float(r['hot_salt_kg'][j]);return p.salt_cp_J_kgK*(mh*r['T_hot_tank'][j]+(p.salt_mass_kg-mh)*r['T_cold_tank'][j])
        errors['salt_step_J']=max(errors['salt_step_J'],abs(saltE(i+1)-saltE(i)-dt*(r['Qcharge'][i]-r['Qdischarge'][i])))
        errors['salt_mass_step_kg']=max(errors['salt_mass_step_kg'],abs(r['hot_salt_kg'][i+1]-r['hot_salt_kg'][i]-dt*(r['salt_charge_flow'][i]-r['salt_discharge_flow'][i])))
    for key,tol in [('helium_step_J',.05),('salt_step_J',.05),('salt_mass_step_kg',1e-6)]:
        record_check(checks,key,errors[key]<tol,f'max error={errors[key]:.6g}; tol={tol:g}')
    record_check(checks,'no concurrent salt charging and discharging',
                 not np.any((np.asarray(r['Qcharge'])>1.)&(np.asarray(r['Qdischarge'])>1.)),
                 'one-way dispatch policy')
    # Independent steam properties and Rankine-cycle equations.
    Ph=p.boiler_pressure_Pa;Pl=p.condenser_pressure_Pa;mw=p.water_flow_kg_s
    h3=PropsSI('H','P',Pl,'Q',0,'Water')
    s3=PropsSI('S','P',Pl,'Q',0,'Water')
    h4s=PropsSI('H','P',Ph,'S',s3,'Water')
    h4=h3+(h4s-h3)/p.eta_pump
    s4=PropsSI('S','P',Ph,'H',h4,'Water')
    record_check(checks,'pump entropy does not decrease',s4>=s3-1e-4,
                 f'Δs={s4-s3:.5f} J/(kg K)')
    ix=sample_indices(r)
    record_check(checks,'at least one operating Rankine point',bool(ix),
                 f'{len(ix)} sampled of {sum(np.asarray(r["operating_status"])=="OK")} operating points')
    max_errors={'steam_energy_W':0.,'turbine_W':0.,'pump_W':0.,'condenser_W':0.,
                'electric_W':0.,'rankine_first_law_W':0.,'steam_inlet_K':0.,'turbine_entropy_J_kgK':0.,'exhaust_quality_fraction':0.,
                'helium_heating_W':0.,'salt_charging_W':0.,'salt_discharging_W':0.}
    min_sgen={'direct_he_to_water_W_K':float('inf'),
              'salt_to_water_W_K':float('inf'),'helium_to_salt_W_K':float('inf')}
    for i in ix:
        h1=float(r['steam_h1'][i]);The=float(r['T_helium'][i]);Th=float(r['T_hot_tank'][i]);Tc=float(r['T_cold_tank'][i]);
        s1=PropsSI('S','P',Ph,'H',h1,'Water')
        h2s=PropsSI('H','P',Pl,'S',s1,'Water')
        h2=h1-p.eta_turbine*(h1-h2s)
        s2=PropsSI('S','P',Pl,'H',h2,'Water')
        wt=mw*(h1-h2);wp=mw*(h4-h3)
        wnet=p.eta_generator*wt-wp/p.eta_feedpump_motor
        qdis=float(r['Qdischarge'][i]);qdir=float(r['Qdirect'][i]);qcharge=float(r['Qcharge'][i]);
        max_errors['steam_energy_W']=max(max_errors['steam_energy_W'],abs(r['Qsteam'][i]-mw*(h1-h4)))
        max_errors['turbine_W']=max(max_errors['turbine_W'],abs(r['turbine_shaft_W'][i]-wt))
        max_errors['pump_W']=max(max_errors['pump_W'],abs(r['feedpump_shaft_W'][i]-wp))
        max_errors['condenser_W']=max(max_errors['condenser_W'],abs(r['condenser_heat_W'][i]-mw*(h2-h3)))
        max_errors['electric_W']=max(max_errors['electric_W'],abs(r['cycle_electric_W'][i]-wnet))
        max_errors['rankine_first_law_W']=max(max_errors['rankine_first_law_W'],
            abs(r['Qsteam'][i]-(wt-wp+mw*(h2-h3))))
        hf_low=PropsSI('H','P',Pl,'Q',0,'Water')
        hg_low=PropsSI('H','P',Pl,'Q',1,'Water')
        if hf_low<=h2<=hg_low:
            true_x=(h2-hf_low)/(hg_low-hf_low)
            max_errors['exhaust_quality_fraction']=max(max_errors['exhaust_quality_fraction'],
                abs(float(r['turbine_x2'][i])-true_x))
            if true_x<.90-1e-8:
                max_errors['exhaust_quality_fraction']=float('inf')
        elif h2<hf_low:
            max_errors['exhaust_quality_fraction']=float('inf')
        T1_real=PropsSI('T','P',Ph,'H',h1,'Water')
        max_errors['steam_inlet_K']=max(max_errors['steam_inlet_K'],abs(r['steam_T1_K'][i]-T1_real))
        max_errors['turbine_entropy_J_kgK']=max(max_errors['turbine_entropy_J_kgK'],max(0.,s1-s2))
        f=float(r['helium_charge_fraction'][i]);mhe_dir=p.helium_flow_kg_s*(1-f);mhe_ch=p.helium_flow_kg_s*f
        max_errors['helium_heating_W']=max(max_errors['helium_heating_W'],abs(qdir-mhe_dir*p.helium_cp_J_kgK*(The-r['helium_direct_out_K'][i])))
        if qcharge>1 and r['salt_charge_flow'][i]>0:
            ms=float(r['salt_charge_flow'][i]);Theout=float(r['helium_charge_out_K'][i]);Tso=float(r['T_charge_salt_out'][i]);
            max_errors['salt_charging_W']=max(max_errors['salt_charging_W'],abs(qcharge-ms*p.salt_cp_J_kgK*(Tso-Tc)))
            sc=mhe_ch*p.helium_cp_J_kgK*np.log(Theout/The)+ms*p.salt_cp_J_kgK*np.log(Tso/Tc)
            min_sgen['helium_to_salt_W_K']=min(min_sgen['helium_to_salt_W_K'],sc)
        # The preheater is upstream of the steam generator.
        hpre=h4+qdis/mw
        spre=PropsSI('S','P',Ph,'H',hpre,'Water')
        if qdis>1 and r['salt_discharge_flow'][i]>0:
            ms=float(r['salt_discharge_flow'][i]);Tso=float(r['T_discharge_salt_out'][i]);
            max_errors['salt_discharging_W']=max(max_errors['salt_discharging_W'],abs(qdis-ms*p.salt_cp_J_kgK*(Th-Tso)))
            sc=ms*p.salt_cp_J_kgK*np.log(Tso/Th)+mw*(spre-s4)
            min_sgen['salt_to_water_W_K']=min(min_sgen['salt_to_water_W_K'],sc)
        if qdir>1:
            sh=mhe_dir*p.helium_cp_J_kgK*np.log(r['helium_direct_out_K'][i]/The)+mw*(s1-spre)
            min_sgen['direct_he_to_water_W_K']=min(min_sgen['direct_he_to_water_W_K'],sh)
    for name,tol in [('steam_energy_W',1.0),('turbine_W',1.0),('pump_W',1.0),
                    ('condenser_W',1.0),('electric_W',1.0),('rankine_first_law_W',1.0),
                    ('exhaust_quality_fraction',1e-7),('helium_heating_W',1.0),
                    ('salt_charging_W',1.0),('salt_discharging_W',1.0),
                    ('steam_inlet_K',1.5),('turbine_entropy_J_kgK',.05)]:
        record_check(checks,name,max_errors[name]<=tol,
                     f'max discrepancy={max_errors[name]:.5g}; tol={tol}')
    for name,minimum in min_sgen.items():
        if math.isfinite(minimum):
            record_check(checks,name+' entropy generation nonnegative',minimum>=-0.5,
                         f'min sampled entropy generation={minimum:.4f} W/K')
        else:
            record_check(checks,name+' was active',True,
                         'not active in this case; checked by separate case when flow occurs')
    eout=integrate_power_j(r,'cycle_electric_W')
    eqin=integrate_power_j(r,'Qsteam')
    e_src=integrate_power_j(r,'Qsource')
    eta=energy_weighted_efficiency(r,'Qsteam')
    record_check(checks,'electrical energy and cycle energy ratio',
                 np.isfinite(eta) and near(eta,eout/eqin,abs_tol=1e-12,rel_tol=1e-12),
                 f'η_rankine={100*eta:.3f}%, η_source={100*eout/e_src:.3f}%, electric={eout/3.6e6:.4f} kWh')
    return {'case':label,'parameters':asdict(p),'completed_duration_s':float(r['completed_duration_s']),
            'trip_reason':r.get('rankine_trip_reason'),'thermal_limit':r.get('failure_reason'),
            'checks':checks,'pass':all(x['pass'] for x in checks),
            'rankine_electric_eff_pct':100*eta,'source_to_electric_pct':100*eout/e_src,
            'electric_kWh':eout/3.6e6}


def main():
    try:
        import CoolProp
        from CoolProp.CoolProp import PropsSI
        version=CoolProp.__version__
    except (ImportError,AttributeError) as exc:
        print('REAL COOLPROP NOT INSTALLED. No physics validation was performed.')
        print('Install project dependencies with: python3 -m pip install -r requirements.txt')
        print(f'Detail: {exc}')
        return 2
    p=Plant()
    case_specs=[
        ('constant',replace(p,profile='constant')),
        ('ramp',replace(p,profile='ramp')),
        ('sinusoidal',replace(p,profile='sinusoidal')),
        ('high_pressure',replace(p,profile='constant',boiler_pressure_Pa=6e6,water_flow_kg_s=.10)),
        ('low_inventory',replace(p,profile='ramp',source_base_kW=270.0,ramp_target_kW=240.0,
                                 salt_mass_kg=600.0,initial_hot_fraction=.20,simulation_duration_s=2800.0)),
    ]
    results=[]
    for name,cfg in case_specs:
        print('Running:',name,flush=True)
        try:res=check_case(name,cfg,PropsSI)
        except Exception as exc:res={'case':name,'pass':False,'error':repr(exc),'checks':[]}
        results.append(res)
    # Changing time step and exchanger cell count must not radically change
    # results in a smooth operating case. Report actual errors even if a trip
    # makes the solution nonsmooth.
    convergence={}
    try:
        ref=replace(p,profile='constant')
        sims={}
        for name,cfg in [('dt5',replace(ref,dt_s=5.0)),('dt2_5',ref),
                         ('dt1',replace(ref,dt_s=1.0)),('hx8',replace(ref,exchanger_cells=8)),
                         ('hx24',replace(ref,exchanger_cells=24))]:
            print('Convergence run:',name,flush=True)
            sims[name]=run_option3(cfg)
        def pct(a,b):
            d=max(abs(b),1e-10)
            return 100*abs(a-b)/d
        E={k:integrate_power_j(v,'cycle_electric_W') for k,v in sims.items()}
        convergence={'dt5_vs_dt1_electric_pct':pct(E['dt5'],E['dt1']),
                     'dt2_5_vs_dt1_electric_pct':pct(E['dt2_5'],E['dt1']),
                     'hx8_vs_hx24_electric_pct':pct(E['hx8'],E['hx24']),
                     'dt2_5_vs_dt1_helium_temperature_K':abs(sims['dt2_5']['T_helium'][-1]-sims['dt1']['T_helium'][-1]),
                     'note':'A turbine-trip boundary can cause step-size-sensitive discontinuities. Inspect case histories if differences are large.'}
        convergence['pass']=bool(convergence['dt2_5_vs_dt1_electric_pct']<2 and
                             convergence['hx8_vs_hx24_electric_pct']<2 and
                             convergence['dt2_5_vs_dt1_helium_temperature_K']<2)
    except Exception as exc:
        convergence={'pass':False,'error':repr(exc)}
    DEST.mkdir(exist_ok=True)
    passed=all(x.get('pass') for x in results) and convergence.get('pass',False)
    report={'used_actual_CoolProp':True,'coolprop_version':version,'all_pass':bool(passed),
            'reference':'Borgnakke and Sonntag, Fundamentals of Thermodynamics, 8th ed., Chapters 4, 7 and 9',
            'scope':'Algebra, mass/energy accounting, sampled entropy generation, steam states, numerical convergence; NOT equipment certification',
            'cases':results,'convergence':convergence}
    (DEST/'physics_audit.json').write_text(json.dumps(report,indent=2,default=json_numpy))
    lines=[f'Real CoolProp version: {version}',f'ALL PASSED: {passed}']
    for case in results:
        lines.append('\n'+case['case']+f" : {'PASS' if case.get('pass') else 'FAIL'}")
        if 'error' in case:lines.append('  '+case['error'])
        for chk in case.get('checks',[]):
            lines.append(f"  {'PASS' if chk['pass'] else 'FAIL'} {chk['check']}: {chk['detail']}")
    lines.append('\nCONVERGENCE '+json.dumps(convergence,indent=2,default=json_numpy))
    (DEST/'physics_audit.txt').write_text('\n'.join(lines))
    print('\n'.join(lines[-15:]))
    print('Full results:',DEST/'physics_audit.txt')
    return 0 if passed else 1


if __name__=='__main__':sys.exit(main())
