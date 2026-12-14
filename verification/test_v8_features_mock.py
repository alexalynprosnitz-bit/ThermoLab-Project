"""v8 regression: feature wiring with deliberately MOCK water properties.

Not a real-CoolProp physics verification. Run verify_physics_real.py on Mac.
"""
from dataclasses import asdict,replace
from pathlib import Path
import tempfile
import numpy as np
import test_envelope_mock  # registers a controlled NONPHYSICAL water-properties stub
from thermolab import case_store
from thermolab.option3_model import Plant,run_option3
from thermolab.feasible_benchmark import search,electrical_energy_kWh,OPERATING_BOUNDS
from thermolab.freeplay_plots import build_comparison_plot
from thermolab.option3_visual import render_markup
from thermolab.mission_explorer import CONTROL_LESSONS
from thermolab.mission_explorer import INPUTS

p=Plant()
r=run_option3(p)
with tempfile.TemporaryDirectory() as d:
    case_store.DATA_FILE=Path(d)/'cases.json'
    assert case_store.load_cases()==[]  # NEVER automatically saved by model
    a=case_store.record_case(asdict(p),r,name='Original baseline')
    bcfg=replace(p,UA_direct_W_K=3400)
    b=case_store.record_case(asdict(bcfg),run_option3(bcfg),name='Improved generator')
    assert [v['name'] for v in case_store.load_cases()]==['Original baseline','Improved generator']
    fig=build_comparison_plot(a,b,['Electrical power (kW)','Steam heating (kW)'])
    raise_expected=False
    # Mixed units in the same plot are disallowed; they must be separate charts.
    try:build_comparison_plot(a,b,['Electrical power (kW)','Hot tank mass (kg)'])
    except ValueError:raise_expected=True
    assert raise_expected
    assert len(fig.data)==4 and all('Original baseline' in t.name or 'Improved generator' in t.name for t in fig.data)

results=search(asdict(p),n_candidates=8,max_evaluations=14)
assert 1<=results['evaluated']<=14
assert results['best_energy_kWh'] is None or results['best_energy_kWh']>=electrical_energy_kWh(r)-1e-8
if results['best_design']:
    c=results['best_design']
    for k in ('source_base_kW','profile','salt_mass_kg','initial_hot_fraction',
              'UA_direct_W_K','UA_charge_W_K','UA_discharge_W_K','eta_turbine','eta_pump','simulation_duration_s'):
        assert c[k]==asdict(p)[k],(k,c[k],asdict(p)[k])
    for k,(lo,hi) in OPERATING_BOUNDS.items():
        assert lo<=c[k]<=hi,(k,c[k])

html=render_markup(r,asdict(p),benchmark={'best_energy_kWh':23.,'best_peak_W':100000.})
assert 'aria-label="Optimization score explanation"' in html
assert 'OPTIMIZATION SCORE' in html
assert 'a proven global optimum' in html
fp=(Path(__file__).resolve().parents[1] / 'thermolab' / 'freeplay_app.py').read_text()
mission=(Path(__file__).resolve().parents[1] / 'thermolab' / 'mission_app.py').read_text()
assert "Optional · Find a better-performing feasible design" not in fp
assert 'Download selected design (JSON)' not in fp
assert "record_case(current,r)" not in fp
assert 'Save current run' in fp and 'Saved runs' in fp
assert 'Export mission history (JSON)' not in mission
assert 'Download selected run (CSV)' not in mission
assert all(CONTROL_LESSONS[i] for i in range(6))
assert 'eta_turbine' in [k for k,_,_ in INPUTS[4]]
assert 'helium_flow_kg_s' in [k for k,_,_ in INPUTS[5]]
print('PASS v8: explicit named saving, overlay plots, bounded multistart search, fixed energy/hardware, tooltip, missions and no JSON/mission CSV exports (mock)')
