"""Fast regression checks using fake water properties, not real physical validation."""
import math
import tempfile
from pathlib import Path
from dataclasses import replace
import numpy as np

# The established mock is loaded intentionally for code-integration tests only.
import test_envelope_mock  # noqa: F401
from thermolab import option3_model as model
from thermolab.energy_metrics import energy_weighted_efficiency, integrate_power_j
from thermolab import case_store

# Test the energy-of-integrals formula on a changing-heat synthetic case.
synthetic={'t':np.array([0.,1.,3.]),'Qsteam':np.array([100.,100.,400.]),
           'Qsource':np.array([150.,150.,450.]),'cycle_electric_W':np.array([20.,20.,80.])}
weighted=energy_weighted_efficiency(synthetic,'Qsteam')
assert math.isclose(weighted,.2,abs_tol=1e-12)
assert math.isclose(energy_weighted_efficiency(synthetic,'Qsource'),
                    integrate_power_j(synthetic,'cycle_electric_W')/integrate_power_j(synthetic,'Qsource'))

# Force a turbine shutdown in the mock (do not alter the production solver).
orig=model.STEAM_MAX_K
try:
    model.STEAM_MAX_K=400.0
    for maximum in (0.0,0.1,0.35,0.40):
        p=replace(model.Plant(),max_helium_charge_fraction=maximum)
        r=model.run_option3(p)
        assert r['rankine_trip_time_s'] is not None
        assert any(r['operating_status']=='RANKINE_LOCKED')
        fractions=np.asarray(r['helium_charge_fraction'],dtype=float)
        assert np.nanmax(fractions)<=maximum+1e-12, (maximum,np.nanmax(fractions))
        if maximum==0.0:
            assert np.nanmax(np.asarray(r['Qcharge'],dtype=float))==0.0
        assert abs(r['energy_balance_residual_J'])<1e-2
finally:model.STEAM_MAX_K=orig

# Case comparison: ensure the stored metric is a ratio of integrated energies.
# Filesystem effects confined to a temporary test directory.
with tempfile.TemporaryDirectory() as tmp:
    case_store.DATA_FILE=Path(tmp)/'case_history.json'
    r=model.run_option3(model.Plant())
    case=case_store.record_case(vars(model.Plant()).copy(),r)
    assert case['efficiency_basis']=='energy_integrals_v1'
    expected=100*energy_weighted_efficiency(r,'Qsteam')
    assert math.isclose(case['metrics']['thermal_eff_pct'],expected,rel_tol=1e-9)
    assert case['metrics']['overall_eff_pct'] is not None
    older=case_store.load_cases()
    older[0].pop('efficiency_basis',None)
    case_store._save(older)
    assert case_store.load_cases()[0]['metrics']['thermal_eff_pct'] is None
print('PASS: energy-weighted efficiency, case storage, and all post-trip charger limits (mock only)')
