##-----Main simulation calculations-----##

from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq

##Default(adjustable) and fixed conditions
@dataclass
class Plant:
    # Steam-cycle (constant over time)
    boiler_pressure_Pa: float = 4.0e6 
    condenser_pressure_Pa: float = 40.0e3
    water_flow_kg_s: float = 0.09
    eta_turbine: float = 0.85
    eta_pump: float = 0.85
    eta_generator: float = 0.96  # fixed 
    eta_feedpump_motor: float = 0.90  # fixed 
    # Helium (transient)
    helium_flow_kg_s: float = 0.60
    helium_cp_J_kgK: float = 5193.0  # fixed (fluid prop) ideal-gas specific heat
    helium_loop_capacity_J_K: float = 80_000.0  # fluid + structure
    initial_helium_T_K: float = 813.15  # 540 C, fixed I.C., time varying
    UA_direct_W_K: float = 2600.0
    UA_charge_W_K: float = 1600.0
    # Salt thermal storage (transient)
    salt_mass_kg: float = 1000.0
    initial_hot_fraction: float = 0.50
    hot_tank_initial_T_K: float = 773.15  # 500 C; Fixed I.C. time varying
    cold_tank_initial_T_K: float = 573.15  # 300 C; Fixed I.C. time varying 
    salt_cp_J_kgK: float = 1500.0 # fixed (fluid prop)
    salt_freeze_limit_K: float = 563.15  # 290 C, fixed operating floor
    max_salt_flow_kg_s: float = 0.70 #
    UA_discharge_W_K: float = 2400.0
    # Thermal storage controller (valve)
    desired_steam_heat_kW: float = 290.0
    max_helium_charge_fraction: float = 0.35
    # Heat profile
    profile: str = 'sinusoidal'
    source_base_kW: float = 293.5
    source_amplitude_kW: float = 50.0
    period_s: float = 1000.0
    ramp_start_s: float = 200.0
    ramp_duration_s: float = 500.0
    ramp_target_kW: float = 260.0
    simulation_duration_s: float = 1600.0
    dt_s: float = 2.5 #fixed

    exchanger_cells: int = 12 #fixed
    continue_thermal_after_trip: bool = True 

# heat (kW) into helium at any time
def source_power(t, p):
    if p.profile == 'constant': return p.source_base_kW * 1000.0
    if p.profile == 'sinusoidal':
        return 1000.0 * (p.source_base_kW + p.source_amplitude_kW * np.sin(2*np.pi*t/p.period_s))
    if p.profile == 'ramp':
        f = np.clip((t-p.ramp_start_s)/p.ramp_duration_s, 0, 1)
        return 1000.0 * (p.source_base_kW + f*(p.ramp_target_kW-p.source_base_kW))
    raise ValueError('Profile must be constant, ramp or sinusoidal')

# %% Boundary limit constraints: helps keep individual parameters within a ranges in which assumptions remain reasonable (includes freeplay slider boundaries)
DESIGN_BOUNDS = {
    'boiler_pressure_Pa': (3.0e6, 6.0e6),
    'condenser_pressure_Pa': (25.0e3, 50.0e3),
    'water_flow_kg_s': (0.08, 0.10),
    'eta_turbine': (0.80, 0.90),
    'eta_pump': (0.75, 0.90),
    'helium_flow_kg_s': (0.55, 0.75),
    'UA_direct_W_K': (2100.0, 4400.0),
    'UA_charge_W_K': (1200.0, 3200.0),
    'UA_discharge_W_K': (1500.0, 4000.0),
    'salt_mass_kg': (600.0, 3500.0),
    'initial_hot_fraction': (0.20, 0.80),
    'max_salt_flow_kg_s': (0.35, 1.2),
    'desired_steam_heat_kW': (270.0, 300.0),
    'max_helium_charge_fraction': (0.0, 0.40),
    'source_base_kW': (270.0, 325.0),
    'source_amplitude_kW': (0.0, 50.0),
    'ramp_target_kW': (240.0, 315.0),
    'period_s': (600.0, 1800.0),
    'ramp_start_s': (100.0, 1100.0),
    'ramp_duration_s': (300.0, 1400.0),
    'simulation_duration_s': (1000.0, 3600.0),
    'dt_s': (1.0, 5.0),
    'exchanger_cells': (8, 48),
}
#temperature boundaries
SALT_MIN_K = 563.15   # 290 C min, above freezing
SALT_MAX_K = 838.15   # 565 C max
HELIUM_MIN_K = 623.15 # 350 C min
HELIUM_MAX_K = 1173.15 # 900 C max
STEAM_MAX_K = 873.15 # 600 C max

# %%-------------------------------------------------------------Input Validation-------------------------------------------------------------

# Checks input ranges honor boundary limmits and system constraints (e.g quality requirement) based on freeplay setting
def _validate(p):
    import math
    for name, (low, high) in DESIGN_BOUNDS.items():
        value = getattr(p, name)
        if not isinstance(value, (int,float,np.integer,np.floating)) or not math.isfinite(value):
            raise ValueError(f'{name}: enter a finite number')
        if not low <= value <= high:
            raise ValueError(f'{name}: allowed study range {low:g} to {high:g}; got {value:g}')
    # non-ajustable conditions
    fixed_settings = {
        'helium_cp_J_kgK': 5193.0,
        'helium_loop_capacity_J_K': 80000.0,
        'salt_cp_J_kgK': 1500.0,
        'initial_helium_T_K': 813.15,
        'hot_tank_initial_T_K': 773.15,
        'cold_tank_initial_T_K': 573.15,
        'eta_generator': 0.96,
        'eta_feedpump_motor': 0.90,
    }
    for name, expected in fixed_settings.items():
        value=getattr(p,name)
        if not math.isfinite(value) or not math.isclose(value,expected,abs_tol=1e-6,rel_tol=1e-12):
            raise ValueError(f'{name} is fixed at {expected:g} for this study')
    if not isinstance(p.continue_thermal_after_trip, bool):
        raise ValueError('continue_thermal_after_trip must be a boolean')
    if p.profile not in ('constant','ramp','sinusoidal'):
        raise ValueError('Source profile must be constant, ramp, or sinusoidal')
    if p.source_amplitude_kW > p.source_base_kW:
        raise ValueError('Sinusoidal amplitude cannot exceed mean source power')
    if p.boiler_pressure_Pa <= 4*p.condenser_pressure_Pa:
        raise ValueError('Boiler pressure needs to exceed condenser pressure substantially')
    if not SALT_MIN_K <= p.cold_tank_initial_T_K < p.hot_tank_initial_T_K <= SALT_MAX_K:
        raise ValueError('Initial salt temperatures must stay in 290–565 C')
    if p.hot_tank_initial_T_K-p.cold_tank_initial_T_K < 100:
        raise ValueError('Initial hot/cold tank temperature difference must be >= 100 K')
    if not HELIUM_MIN_K <= p.initial_helium_T_K <= HELIUM_MAX_K:
        raise ValueError('Helium initial supply temperature out of educational envelope 350–900 C')
    # Fixed materials/initial temperatures are checked
    if abs(p.salt_freeze_limit_K-SALT_MIN_K)>1e-8:
        raise ValueError('Salt operating floor must be fixed at 290 C')

# %%-------------------------------------------------------------Initial Rankine State calculations and Water Property Lookup-------------------------------------------------------------

# Inputs: 
# Plant configuration (Rankine operating parameters), CoolProp property function (PropsSI)
# Ouput:
# Calculate - states 3 and 4 (Rankine states that remain constant during a simulation) and saturation properties at boiler pressure
# Builds an enthalpy–temperature lookup table
def _water_table(p, PropsSI):
    Ph,Pl=p.boiler_pressure_Pa,p.condenser_pressure_Pa
    h3=PropsSI('H','P',Pl,'Q',0,'Water')
    s3=PropsSI('S','P',Pl,'Q',0,'Water')
    T3=PropsSI('T','P',Pl,'Q',0,'Water')
    h4s=PropsSI('H','P',Ph,'S',s3,'Water')
    h4=h3+(h4s-h3)/p.eta_pump
    hf=PropsSI('H','P',Ph,'Q',0,'Water')
    hg=PropsSI('H','P',Ph,'Q',1,'Water')
    satT=PropsSI('T','P',Ph,'Q',0,'Water')
    T4=PropsSI('T','P',Ph,'H',h4,'Water')
    hliq=np.linspace(h4,hf,80)
    Tliq=np.r_[T4,[PropsSI('T','P',Ph,'H',float(h),'Water') for h in hliq[1:-1]],satT]
    Tsup=np.linspace(satT+0.2,950.0,180) # interpolation ceiling above operating limit
    hsup=np.array([PropsSI('H','P',Ph,'T',float(T),'Water') for T in Tsup])
    hgrid=np.r_[hliq,[hg],hsup]
    tgrid=np.r_[Tliq,[satT],Tsup]
    def water_T(h):
        return float(np.interp(h,hgrid,tgrid))
    return water_T,dict(h3=h3,h4=h4,hf=hf,hg=hg,Tsat=satT,T3=T3,T4=T4,max_water_h=hsup[-1])

# %%-------------------------------------------------------------Quasi-Steady Heat Exchanger Calculations-------------------------------------------------------------

# Inputs: 
# Hot-fluid inlet temperature, cold-fluid inlet temperature, hot-fluid mass flow rate, cold-fluid mass flow rate, hot-fluid specific heat capacity, cold-fluid specific heat capacity, overall heat-transfer conductance, 
# number of exchanger segments, water/steam inlet enthalpy, enthalpy-to-temperature conversion function, minimum hot-fluid outlet temperature, maximum water outlet enthalpy.
# output: 
# Heat-transfer rate (W), Hot-fluid outlet temperature (K), Cold-fluid outlet temperature (K), or outlet enthalpy (J/kg) for water

def _hx(hot_T, hot_flow, hot_cp, cold_T, cold_flow, cold_cp, UA, n_cells,
        cold_h=None, cold_T_of_h=None, min_hot_out_K=None, max_cold_h=None):
    # 1. Check whether heat transfer is possible
    if hot_flow < 1.e-8 or cold_flow < 1.e-8 or hot_T <= cold_T or UA <= 0:
        return 0.,hot_T,cold_T if cold_h is None else cold_h
    # 2. Calculate heat-capacity rate
    Ch=hot_flow*hot_cp
    Cc=cold_flow*cold_cp
    # 3. Choose the appropriate calculation
    # Exact exchanger solution for constant-cp fluids (He/salt).
    # q = (T_hot,in - T_cold,in) * [1-exp(-UA*(1/Ch + 1/Cc))]
    #     / (1/Ch + 1/Cc)
    # The enthalpy-based steam below uses piecewise segments.
    if cold_h is None:
        inv_C = 1.0/Ch + 1.0/Cc
        q = (hot_T-cold_T)*(-np.expm1(-UA*inv_C))/inv_C
        if min_hot_out_K is not None:
            q=min(q,max(0.0,Ch*(hot_T-min_hot_out_K)))
        q=max(0.0,q)
        return q,hot_T-q/Ch,cold_T+q/Cc
    h_c=cold_h
    Tc=cold_T
    Th=hot_T
    qsum=0.0
    UA_seg=UA/n_cells
    for _ in range(n_cells):
        if Th <= Tc+1.e-9:break
        delta=Th-Tc
        # qeq gives the amount that makes both *outlet* temperatures equal.
        def Tc_out(q):
            return cold_T_of_h(h_c+q/cold_flow) if cold_h is not None else Tc+q/Cc
        qbound=Ch*delta
        if cold_h is not None and max_cold_h is not None:
            # The steam lookup table is finite, so never extrapolate beyond it.
            qbound=min(qbound, cold_flow*max(0.,max_cold_h-h_c))
        if min_hot_out_K is not None:
            qbound=min(qbound,max(0.,Ch*(Th-min_hot_out_K)))
        if qbound <= 0:break
        def difference(q):return (Th-q/Ch)-Tc_out(q)
        qeq=brentq(difference,0,qbound,xtol=1.e-8) if difference(qbound)<0 else qbound
        if qeq <= 0:break
        def transfer_condition(q):
            return q-UA_seg*0.5*(delta+difference(q))
        q=brentq(transfer_condition,0,qeq,xtol=1.e-8) if transfer_condition(qeq)>0 else qeq
        Th -= q/Ch
        if cold_h is None:Tc += q/Cc
        else:
            h_c += q/cold_flow
            Tc=cold_T_of_h(h_c)
        qsum+=q
    return qsum,Th,(Tc if cold_h is None else h_c)

# %%--------------------------------------------------------------------------MAIN SIMULATION FUNCTION--------------------------------------------------------------------------

def run_option3(p=None):

    # ------------Initialize simulation parameters, temperatures, salt inventory, and result storage------------
    if p is None:p=Plant()
    _validate(p)
    from CoolProp.CoolProp import PropsSI
    water_T,states=_water_table(p,PropsSI)
    # Water property limit explicitly per simulation.
    dt=p.simulation_duration_s/int(np.ceil(p.simulation_duration_s/p.dt_s))
    n=int(round(p.simulation_duration_s/dt))
    mtotal=p.salt_mass_kg
    mh=mtotal*p.initial_hot_fraction
    Thot=p.hot_tank_initial_T_K
    Tcold=p.cold_tank_initial_T_K
    The=p.initial_helium_T_K
    cpH=p.helium_cp_J_kgK
    cpS=p.salt_cp_J_kgK
    eps=1.e-8
    data={k:[] for k in ('t','Qsource','Qdirect','Qcharge','Qdischarge','Qsteam',
        'T_helium','T_hot_tank','T_cold_tank','hot_salt_kg','helium_charge_fraction',
        'steam_h1','turbine_net_W','cycle_electric_W','turbine_x2','steam_phase','operating_status','T_charge_salt_out','T_discharge_salt_out','salt_charge_flow',
        'salt_discharge_flow','helium_direct_out_K','helium_charge_out_K',
        'steam_T1_K','steam_T2_K','turbine_out_h2','condenser_heat_W',
        'turbine_shaft_W','feedpump_shaft_W','rankine_electric_efficiency',
        'rho_state1','rho_state2','rho_state3','rho_state4','rho_preheater_out',
        'T_state3_K','T_state4_K','ideal_reversible_W','rankine_running')}
    energy_salt_init=cpS*(mh*Thot+(mtotal-mh)*Tcold)
    energy_integrated=0.0
    net_heat_integrated=0.0
    failure_time_s=None
    failure_reason=None
    rankine_trip_time_s=None
    rankine_trip_reason=None
    rankine_tripped=False
    last_safe_states=None
    charge_valve_was_open=False
    charge_reopen_after_s=0.0
    charge_min_closed_s=30.0 #prevents rapid valve switching (valve chattering) with a 30-seconds minimum closed interval
    min_hot_reserve_kg=0.02*mtotal 

    # -------------------------------------------------------------------Begin the time-stepping loop-------------------------------------------------------------------
    for step in range(n+1):
        t=dt*step

        # ------------Calculate heat input and determine helium diversion---------------------------
        qsrc=source_power(t,p)
        q_target=p.desired_steam_heat_kW*1000.0
        # Feed-forward: routing based on nominal source power, not presumed HX duty.
        fcharge=min(p.max_helium_charge_fraction,max(0.,(qsrc-q_target)/max(qsrc,1.)))
        m_helium_ch=p.helium_flow_kg_s*fcharge
        m_helium_dir=p.helium_flow_kg_s-m_helium_ch
        # Limit liquid flow by physically available cold tank inventory.

        # ------------Determine feasible salt charging flow---------------------------
        mcharge_max=min(p.max_salt_flow_kg_s,
            max(0.,(mtotal-mh-min_hot_reserve_kg)/dt))
        if (Tcold < SALT_MIN_K-1e-6 or The <= Thot+5 or
                m_helium_ch < 1e-8 or mcharge_max < 1.e-6 or
                (not charge_valve_was_open and t < charge_reopen_after_s)):
            mcharge_max=0.
        # Charging is an active FLOW CONTROL, not a temperature clip.
        # Choose salt mass flow so the HX outlet matches the existing hot tank;
        # excess source energy stays in helium (C_He * dT/dt) instead of
        # unrealistically overheating nitrate salt. If target delivery is not
        # feasible, do not charge and route the helium to the direct path.
        mcharge_cmd=0.0
        qcharge=0.0
        Tsalt_hot_out=Tcold
        The_charge_out=The
        if mcharge_max > 1.e-6:
            def charge_at_flow(mflow):
                return _hx(The,m_helium_ch,cpH,Tcold,mflow,cpS,
                           p.UA_charge_W_K,p.exchanger_cells)
            lo=1.e-6
            try:
                out_lo=charge_at_flow(lo)[2]
                out_hi=charge_at_flow(mcharge_max)[2]
                if out_lo >= Thot and out_hi <= Thot:
                    mcharge_cmd=brentq(lambda m:charge_at_flow(m)[2]-Thot,
                                       lo,mcharge_max,xtol=1.e-8)
                    qcharge,The_charge_out,Tsalt_hot_out=charge_at_flow(mcharge_cmd)
            except (ValueError,OverflowError,FloatingPointError):
                mcharge_cmd=0.0
        if mcharge_cmd <= 1e-6:
            mcharge_cmd=0.0
            fcharge=0.0
            m_helium_ch=0.0
            m_helium_dir=p.helium_flow_kg_s

        # ------------Calculate direct helium heating and storage discharge-------------------------------
        # Warm steam generator, direct helium-to-steam path (pre-discharge estimate).
        qdir_base,_,_= _hx(The,m_helium_dir,cpH,states['T4'],p.water_flow_kg_s,0,
            p.UA_direct_W_K,p.exchanger_cells,
            cold_h=states['h4'],cold_T_of_h=water_T,
            max_cold_h=states['max_water_h'])
        # Normal storage management never charges and discharges simultaneously.
        # The flow command is an operating strategy; HX duties remain physics-calculated.
        if qcharge>0 and qdir_base<q_target:
            qcharge=0.0
            mcharge_cmd=0.0
            Tsalt_hot_out=Tcold
            The_charge_out=The
            fcharge=0.0
            m_helium_ch=0.0
            m_helium_dir=p.helium_flow_kg_s
            qdir_base,_,_=_hx(The,m_helium_dir,cpH,states['T4'],p.water_flow_kg_s,0,
                p.UA_direct_W_K,p.exchanger_cells,cold_h=states['h4'],
                cold_T_of_h=water_T,max_cold_h=states['max_water_h'])
        # Dispatch stored salt only to supplement nominal shortfall.
        dTdesign=max(Thot-Tcold,20.0)
        mdis_cmd=min(p.max_salt_flow_kg_s,max(0.,(mh-min_hot_reserve_kg)/dt),
            max(0.,q_target-qdir_base)/(cpS*dTdesign))
        if qcharge>1.e-8 or rankine_tripped or Thot <= Tcold+5 or Thot <= p.salt_freeze_limit_K+10:mdis_cmd=0.
        # Discharge heater goes before helium steam generator on water circuit.
        qdis,Tsalt_cold_out,h_after_dis = _hx(
            Thot,mdis_cmd,cpS,states['T4'],p.water_flow_kg_s,0,
            p.UA_discharge_W_K,p.exchanger_cells,
            cold_h=states['h4'],cold_T_of_h=water_T,
            min_hot_out_K=SALT_MIN_K,
            max_cold_h=states['max_water_h'])
        qdir,The_dir_out,h1=_hx(
            The,m_helium_dir,cpH,water_T(h_after_dis),p.water_flow_kg_s,0,
            p.UA_direct_W_K,p.exchanger_cells,
            cold_h=h_after_dis,cold_T_of_h=water_T,
            max_cold_h=states['max_water_h'])
        # When the turbine trips, stop the steam loop; the helium loop and
        # salt charger may continue. The heat cannot simply disappear into
        # a stopped Rankine circuit.

        # ------------Handle heat routing after turbine shutdown--------------------------------------
        if rankine_tripped:
            qdir=0.0
            qdis=0.0
            mdis_cmd=0.0
            Tsalt_cold_out=Thot
            h_after_dis=states['h4']
            h1=states['h4']
            The_dir_out=The
            # Preserve the configured valve restriction after a turbine trip.
            # A Rankine shutdown does not grant unrestricted helium charging.
            max_flow=min(p.max_salt_flow_kg_s,max(0.,(mtotal-mh-min_hot_reserve_kg)/dt))
            fcharge=0.0
            m_helium_ch=0.0
            m_helium_dir=p.helium_flow_kg_s
            qcharge=0.0
            mcharge_cmd=0.0
            The_charge_out=The
            Tsalt_hot_out=Tcold
            if (max_flow>1.e-6 and The>Thot+5 and
                    Tcold>=SALT_MIN_K-1.e-6 and
                    p.max_helium_charge_fraction>0 and
                    (charge_valve_was_open or t >= charge_reopen_after_s)):
                permitted_he=p.helium_flow_kg_s*p.max_helium_charge_fraction
                def trip_charge(mf):
                    return _hx(The,permitted_he,cpH,Tcold,mf,cpS,
                               p.UA_charge_W_K,p.exchanger_cells)
                lo=1.e-6
                try:
                    if trip_charge(lo)[2]>=Thot and trip_charge(max_flow)[2]<=Thot:
                        mcharge_cmd=brentq(lambda mf:trip_charge(mf)[2]-Thot,
                                           lo,max_flow,xtol=1.e-8)
                        qcharge,The_charge_out,Tsalt_hot_out=trip_charge(mcharge_cmd)
                        m_helium_ch=permitted_he
                        m_helium_dir=p.helium_flow_kg_s-permitted_he
                        fcharge=p.max_helium_charge_fraction
                except (ValueError,OverflowError,FloatingPointError):
                    # No feasible charge at the permitted valve opening.
                    pass
        # Physical valve actuation: if charging just stopped, inhibit reopening
        # for a fixed 30 s.  This suppresses time-step chatter without altering
        # heat-exchanger calculations or forcing charging while infeasible.

        # ------------Update valve state and reopening delay ----------------------------------
        charging_now=qcharge>100.0 and mcharge_cmd>1.e-6
        if charge_valve_was_open and not charging_now:
            charge_reopen_after_s=t+charge_min_closed_s
        charge_valve_was_open=charging_now
        # The Rankine machine is only 'on' when its inlet is dry vapor AND
        # its exhaust passes the moisture design requirement. Invalid states
        # are clearly identified, not assigned a fictitious turbine output.

        # ------------Initialize Rankine outputs and check operating conditions----------------
        wnet=np.nan
        welectric=np.nan
        x2=np.nan
        T2=np.nan
        h2=np.nan
        q_cond=np.nan
        wturb=np.nan
        wpump=np.nan
        eff=np.nan
        T1=water_T(h1)
        if rankine_tripped:
            phase='tripped'
            status='RANKINE_LOCKED'
        elif h1 < states['hf']-1:
            phase='compressed liquid'
            status='NO_DRY_STEAM'
        elif h1 < states['hg']-1:
            phase='two-phase'
            status='NO_DRY_STEAM'
        elif T1 > STEAM_MAX_K + 1e-4:
            phase='superheated vapor'
            status='STEAM_TEMPERATURE_LIMIT'
        else:
            phase='saturated vapor' if abs(h1-states['hg'])<1 else 'superheated vapor'
            status='OK'
            try:
                s1=PropsSI('S','P',p.boiler_pressure_Pa,'H',h1,'Water')
                h2s=PropsSI('H','P',p.condenser_pressure_Pa,'S',s1,'Water')
                h2=h1-p.eta_turbine*(h1-h2s)
                T2=PropsSI('T','P',p.condenser_pressure_Pa,'H',h2,'Water')
                wturb=p.water_flow_kg_s*(h1-h2)
                wpump=p.water_flow_kg_s*(states['h4']-states['h3'])
                q_cond=p.water_flow_kg_s*(h2-states['h3'])
                wnet_candidate=p.water_flow_kg_s*((h1-h2)-(states['h4']-states['h3']))
                hf_low=PropsSI('H','P',p.condenser_pressure_Pa,'Q',0,'Water')
                hg_low=PropsSI('H','P',p.condenser_pressure_Pa,'Q',1,'Water')
                if hf_low<=h2<=hg_low:
                    x2=(h2-hf_low)/(hg_low-hf_low)
                    if x2 < 0.90-1e-8: status='WET_TURBINE_EXHAUST'
                elif h2 < hf_low:status='INVALID_EXHAUST_STATE'
                if wnet_candidate <= 0:status='NONPOSITIVE_SHAFT_WORK'
                if status=='OK':
                    wnet=wnet_candidate
                    welectric=p.eta_generator*wturb-wpump/p.eta_feedpump_motor
                    eff=welectric/max(qdir+qdis,1.0)
            except (ValueError,OverflowError) as exc:
                status='STEAM_PROPERTY_FAILURE'

        # Four water boundary states, evaluated from the actual P-h model.
        # No velocity profile is claimed between these boundaries.

        # ------------Calculate steam properties, turbine work, pump work, and electricity-----------------------------
        if status=='OK':
            try:
                rho1=(PropsSI('D','P',p.boiler_pressure_Pa,'Q',1,'Water')
                      if abs(h1-states['hg'])<2 else PropsSI('D','P',p.boiler_pressure_Pa,'H',h1,'Water'))
                rho2=PropsSI('D','P',p.condenser_pressure_Pa,'H',h2,'Water')
                rho3=PropsSI('D','P',p.condenser_pressure_Pa,'Q',0,'Water')
                rho4=PropsSI('D','P',p.boiler_pressure_Pa,'H',states['h4'],'Water')
                rho_preheat=PropsSI('D','P',p.boiler_pressure_Pa,'H',h_after_dis,'Water')
            except (ValueError, OverflowError):
                rho1=rho2=rho3=rho4=rho_preheat=np.nan
            last_safe_states=(T1,T2,h2,rho1,rho2,rho3,rho4,rho_preheat)
        elif rankine_tripped and last_safe_states:
            _,_,_,rho1,rho2,rho3,rho4,rho_preheat=last_safe_states
            T1,T2,h2=last_safe_states[:3]
        else:
            rho1=rho2=rho3=rho4=rho_preheat=np.nan
        Tcond=states['T3'] if np.isfinite(states['T3']) else np.nan
        revW=(max(0.,qdir)*(1-Tcond/max(The,Tcond+1))+
              max(0.,qdis)*(1-Tcond/max(Thot,Tcond+1))) if not rankine_tripped else 0.0
        if rankine_tripped:
            # Real plant output is zero after turbine trip, while previous
            # Rankine state numbers remain available for frozen display.
            wnet=welectric=wturb=wpump=q_cond=eff=0.0

        # ------------Record simulation results----------------------------------------------------------------------------------
        values=(t,qsrc,qdir,qcharge,qdis,qdir+qdis,The,Thot,Tcold,mh,fcharge,
            h1,wnet,welectric,x2,phase,status,Tsalt_hot_out,Tsalt_cold_out,mcharge_cmd,mdis_cmd,The_dir_out,The_charge_out,
            T1,T2,h2,q_cond,wturb,wpump,eff,
            rho1,rho2,rho3,rho4,rho_preheat,states['T3'],states['T4'],revW,0 if rankine_tripped else int(status=='OK'))
        for key,v in zip(data,values):data[key].append(v)
        # If opted in, an invalid Rankine state trips turbine/pump and stops
        # steam duty. Heat source + salt may continue until equipment limit.

        # ------------Handle turbine trips-----------------------------------------------------
        if status!='OK' and not rankine_tripped:
            rankine_trip_time_s=float(t)
            rankine_trip_reason=status
            if not p.continue_thermal_after_trip or status=='STEAM_PROPERTY_FAILURE':
                failure_time_s=float(t)
                failure_reason=status
                break
            rankine_tripped=True
        if rankine_tripped and status not in ('OK','RANKINE_LOCKED'):
            # Current step recorded the failing state as a boundary marker;
            # following steps have no active water/steam flow.
            pass
        if step==n:break
        # Exactly conserved discrete tank-mixing balances: all mass and
        # enthalpy in charging and discharging streams enter opposite tanks.

        # ------------Update transient salt mass and energy balances------------
        Ec=cpS*(mtotal-mh)*Tcold
        Eh=cpS*mh*Thot
        dM=(mcharge_cmd-mdis_cmd)*dt
        mhot_new=mh+dM
        Eh+=dt*cpS*(mcharge_cmd*Tsalt_hot_out-mdis_cmd*Thot)
        Ec+=dt*cpS*(mdis_cmd*Tsalt_cold_out-mcharge_cmd*Tcold)
        Thot=Eh/(cpS*mhot_new)
        Tcold=Ec/(cpS*(mtotal-mhot_new))
        mh=mhot_new

        # ------------Update helium temperature using its transient energy balance---------------
        The+=dt*(qsrc-qdir-qcharge)/p.helium_loop_capacity_J_K
        energy_integrated+=(qsrc-qdir-qdis)*dt
        net_heat_integrated+=(qsrc-qdir-qcharge)*dt

        # ------------Check thermal operating limits------------------------------------
        storage_limit=(not np.isfinite(Thot) or not np.isfinite(Tcold) or
            not SALT_MIN_K-1e-4 <= Tcold <= SALT_MAX_K+1e-4 or
            not SALT_MIN_K-1e-4 <= Thot <= SALT_MAX_K+1e-4 or
            Thot-Tcold < 80.0)
        helium_limit=not HELIUM_MIN_K <= The <= HELIUM_MAX_K
        if storage_limit or helium_limit:
            # Include the *first violating state* in the output so the
            # temperature plot and schematic stop where the limit is crossed.
            # No heat/shaft-power values are invented for this terminal point.
            failure_reason=('STORAGE_TEMPERATURE_LIMIT' if storage_limit else
                            'HELIUM_TEMPERATURE_LIMIT')
            failure_time_s=float(t+dt)
            terminal={key:np.nan for key in data}
            terminal.update(t=failure_time_s,
                T_helium=The,T_hot_tank=Thot,T_cold_tank=Tcold,
                hot_salt_kg=mh,operating_status=failure_reason,
                steam_phase='terminated')
            for key in data:data[key].append(terminal[key])
            break
    
    # ------------Calculate final energy-balance residuals------------------------------------
    # The entire plant storage balance checks helium + both salt tanks
    salt_final=cpS*(mh*Thot+(mtotal-mh)*Tcold)
    helium_dE=p.helium_loop_capacity_J_K*(The-p.initial_helium_T_K)
    salt_dE=salt_final-energy_salt_init
    data={k:np.array(v) for k,v in data.items()}
    data.update(failure_time_s=failure_time_s,
        failure_reason=failure_reason,
        stopped_early=failure_time_s is not None,
        rankine_trip_time_s=rankine_trip_time_s,
        rankine_trip_reason=rankine_trip_reason,
        requested_duration_s=float(p.simulation_duration_s),
        completed_duration_s=float(data['t'][-1]),
        energy_balance_residual_J=energy_integrated-(helium_dE+salt_dE),
        helium_balance_residual_J=net_heat_integrated-helium_dE,
        helium_energy_change_J=helium_dE,salt_energy_change_J=salt_dE,
        model_notes=('Co-current finite-UA heat exchangers; one lumped helium temperature; '
         'two perfectly mixed salt tanks; bounded operating envelope; no pipe pressure loss, ambient loss, helium circulator '
         'work, temperature-dependent salt cp, or reactor dynamics. Electric power estimates '
         'exclude helium/salt circulators and cooling auxiliaries. Source power is prescribed '
         'thermal input INTO helium. Charge and discharge routing is feed-forward with a '
         '30 s minimum closed dwell to prevent high-frequency valve switching, not optimized.'))
    return data

# %% [DEBUG] runs the physics simulation once using the default settings
if __name__=='__main__':
    # Basic build check without requiring the Streamlit UI.
    r=run_option3()
    print('Steam heat range kW',round(r['Qsteam'].min()/1000,2),round(r['Qsteam'].max()/1000,2))
    print('Energy conservation residual (J)',r['energy_balance_residual_J'])
