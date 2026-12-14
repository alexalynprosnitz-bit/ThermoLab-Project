# Purpose: Calculates performance metrics
# processes simulation results from main simulation calculation code to calculate quantities like... 
# Total electrical energy generated (kWh), Average electrical power (kW).
# Heat transferred and energy efficiencies.
# Metrics used to evaluate and compare simulation runs.
import numpy as np


def integrate_power_j(result, key):
    t=np.asarray(result['t'],dtype=float)
    y=np.asarray(result[key],dtype=float)
    if len(t)!=len(y) or len(t)<2 or not np.all(np.isfinite(t)):
        return float('nan')
    if not np.all(np.diff(t)>0):
        return float('nan')
    # NaN power denotes a non-operating Rankine machine; output is zero.
    y=np.nan_to_num(y,nan=0.0,posinf=0.0,neginf=0.0)
    return float(np.trapezoid(y,t))


def energy_weighted_efficiency(result, input_key='Qsteam'):
    """Net electrical energy / supplied thermal energy, a 0–1 ratio.

    Qsteam gives Rankine cycle efficiency (includes generator and feedpump
    motor losses); Qsource gives overall source-to-electric performance.
    The latter depends on the net change in stored thermal energy.
    """
    energy_in=integrate_power_j(result,input_key)
    energy_out=integrate_power_j(result,'cycle_electric_W')
    if not np.isfinite(energy_in) or not np.isfinite(energy_out) or energy_in<=0:
        return float('nan')
    return energy_out/energy_in
