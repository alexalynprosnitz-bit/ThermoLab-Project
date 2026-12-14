#OPTIMIZATION - feasible benchmark
#Purpose: Finds better preforming system by modifying current simulation setting, but never varies the thermal source, initial salt inventory, heat-exchanger UAs, equipment efficiencies, or simulation length. 
# Define optimization score in freeplay as a % of best FOUND meaningful for operational settings.

import json
from dataclasses import asdict
import numpy as np
from scipy.stats import qmc
from thermolab.option3_model import Plant, run_option3

OPERATING_BOUNDS = {
    'water_flow_kg_s': (.080, .100),
    'boiler_pressure_Pa': (3e6, 6e6),
    'condenser_pressure_Pa': (25e3, 50e3),
    'helium_flow_kg_s': (.55, .75),
    'max_salt_flow_kg_s': (.35, 1.20),
    'max_helium_charge_fraction': (0., .40),
    'desired_steam_heat_kW': (270., 300.),
}
# Older callers can still use SEARCH_BOUNDS.
SEARCH_BOUNDS = OPERATING_BOUNDS
# Match real Free Play slider increments so the benchmark is reproducible.
OPERATING_STEPS = {'water_flow_kg_s':.002, 'boiler_pressure_Pa':250000.,
    'condenser_pressure_Pa':5000., 'helium_flow_kg_s':.05,
    'max_salt_flow_kg_s':.05, 'max_helium_charge_fraction':.05,
    'desired_steam_heat_kW':2.5}

FIXED_PROFILE = tuple(k for k in asdict(Plant()) if k not in OPERATING_BOUNDS)


def benchmark_key(params):
    if isinstance(params, Plant): params = asdict(params)
    return json.dumps({k: params[k] for k in FIXED_PROFILE if k in params}, sort_keys=True)


def electrical_energy_kWh(result):
    if result.get('rankine_trip_time_s') is not None or result.get('stopped_early'):
        return None
    if float(result['completed_duration_s']) < float(result['requested_duration_s']) - 1e-6:
        return None
    if np.any(np.asarray(result['operating_status']) != 'OK'):
        return None
    t = np.asarray(result['t'], dtype=float)
    w = np.asarray(result['cycle_electric_W'], dtype=float)
    if len(t) < 2 or not np.all(np.isfinite(w)) or np.any(w < -1e-7):
        return None
    return max(0., float(np.trapezoid(w, t) / 3.6e6))


def search(params, *, n_candidates=32, progress=None, max_evaluations=64):
    if isinstance(params, Plant): params = asdict(params)
    base = dict(asdict(Plant()))
    base.update(params)
    names = tuple(OPERATING_BOUNDS)
    lower = np.array([OPERATING_BOUNDS[k][0] for k in names], dtype=float)
    upper = np.array([OPERATING_BOUNDS[k][1] for k in names], dtype=float)
    width = upper - lower
    evaluations = {}
    feasible = []
    max_evaluations = max(2, int(max_evaluations))

    def evaluate(vector):
        v = np.clip(np.asarray(vector, dtype=float), 0., 1.)
        if len(evaluations) >= max_evaluations: return None
        cfg = dict(base)
        for i, k in enumerate(names):
            raw = lower[i] + v[i] * width[i]
            step = OPERATING_STEPS[k]
            cfg[k] = float(np.clip(lower[i] + round((raw-lower[i])/step)*step,lower[i],upper[i]))
        # Distinct continuous suggestions that select the same allowed slider
        # settings should be evaluated only once.
        cache_key = tuple(cfg[k] for k in names)
        if cache_key in evaluations: return evaluations[cache_key]
        score = None
        peak = None
        try:
            result = run_option3(Plant(**cfg))
            score = electrical_energy_kWh(result)
            if score is not None:
                peak = float(np.nanmax(result['cycle_electric_W']))
                feasible.append((score, v.copy(), cfg, peak))
        except (ValueError, FloatingPointError, OverflowError, ZeroDivisionError):
            pass
        evaluations[cache_key] = score
        if progress: progress(len(evaluations), max_evaluations)
        return score

    # One reference run, 2^m space-filling sample points, then deterministic
    # coordinate-search starting at the best THREE feasible candidates.
    v_current = np.clip(np.array([(base[k] - lower[i]) / width[i] for i, k in enumerate(names)]), 0, 1)
    evaluate(v_current)
    sobol_count = min(32, max(1, int(n_candidates)))
    m = int(np.floor(np.log2(sobol_count)))
    for v in qmc.Sobol(d=len(names), scramble=True, seed=20261209).random_base2(m=m):
        evaluate(v)
        if len(evaluations) >= max_evaluations: break

    starts = sorted(feasible, key=lambda row: row[0], reverse=True)[:3]
    for start in starts:
        v = start[1].copy()
        best = start[0]
        for step in (0.15, 0.075, 0.035):
            for j in range(len(v)):
                if len(evaluations) >= max_evaluations: break
                options = []
                for direction in (-1, 1):
                    trial = v.copy()
                    trial[j] = np.clip(trial[j] + direction * step, 0, 1)
                    score = evaluate(trial)
                    if score is not None: options.append((score, trial))
                if options and max(options, key=lambda item: item[0])[0] > best + 1e-8:
                    best, v = max(options, key=lambda item: item[0])
            if len(evaluations) >= max_evaluations: break
        if len(evaluations) >= max_evaluations: break

    winner = max(feasible, key=lambda row: row[0]) if feasible else None
    return {
        'best_energy_kWh': float(winner[0]) if winner else None,
        'best_peak_W': float(winner[3]) if winner else None,
        'best_design': winner[2] if winner else None,
        'evaluated': len(evaluations),
        'feasible': len(feasible),
        'fixed_profile': {k: base[k] for k in FIXED_PROFILE},
        'optimized_controls': list(names),
        'method': 'Seeded Sobol multi-start bounded coordinate search; BEST FEASIBLE FOUND, not a proven global optimum.',
    }
