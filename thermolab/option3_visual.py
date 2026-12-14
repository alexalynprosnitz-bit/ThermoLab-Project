##-----Schematic Animation Visuals----##

import json
import math
import numbers


def _clean(v):
    if isinstance(v, dict): return {str(k): _clean(x) for k,x in v.items()}
    if isinstance(v, (tuple,list)):return [_clean(x) for x in v]
    if hasattr(v,'tolist') and not isinstance(v,(str,bytes)):return _clean(v.tolist())
    if isinstance(v,numbers.Real):return float(v) if math.isfinite(v) else None
    return v

# Each path is ONE fluid, from an upstream port to a downstream port.
# At pipe intersections a narrow white bridge separates the two lines.
PIPES=[
 # Helium: split can feed both generator and charger when charging; charger outlet joins main helium return.
 ('he-source','he','M382 198 H444','he-all','he-in',.095),
 ('he-to-steam','he','M498 198 H886','he-direct','he-in',.095),
 ('he-to-charger','he','M800 198 V285 H755 V306','he-charge','he-in',.070),
 ('he-steam-return','he','M886 251 V260 H535','he-direct','he-out',.095),
 # Charger helium outlet is *above* (not on top of) the cold-salt inlet at y=369.
 ('he-charger-return','he','M615 338 H535 V260','he-charge','he-charge-out',.070),
 # Mixed helium return carries the entire circulation flow after both paths merge.
 ('he-common-return','he','M535 260 H320 V262','he-all','he-out',.095),
 # Two independent salt flow routes: charging cold -> hot; discharging hot -> cold.
 ('salt-cold-charge','salt','M410 574 H515 V369 H615','salt-charge','salt-cold',.025),
 ('salt-charged','salt','M755 371 H840 V553 H866','salt-charge','salt-hot',.025),
 ('salt-hot-discharge','salt','M866 588 H885 V480 H914','salt-discharge','salt-hot',.025),
 ('salt-cooled','salt','M985 535 V652 H342 V622','salt-discharge','salt-cold',.025),
 # Closed Rankine circuit, one continuous water/steam circuit.
 ('water-pumpout','water','M1484 591 H1188 V489 H1040','water','rho4',.007),
 ('water-preheat','water','M966 427 V279','water','rho-preheat',.007),
 ('steam-main','water','M1038 197 H1325','water','rho1',.022),
 ('steam-exhaust','water','M1405 251 V332 H1610 V397','water','rho2',.100),
 ('water-condensate','water','M1610 487 V591 H1546','water','rho3',.007),
]

def _pipes():
    return '\n'.join(f'<path id="{id}" data-fluid="{fluid}" class="pipe {fluid}" d="{d}"/>' for id,fluid,d,_,_,_ in PIPES)

# Reflowed wide schematic: separate helium, salt, Rankine circuits.
# Pipe definitions above determine their positions and animated flows.
SVG=r'''<svg xmlns="http://www.w3.org/2000/svg" id="plant-diagram" viewBox="0 0 1920 705" role="img" aria-label="ThermoLab: a helium heat source charges molten salt and powers a Rankine turbine through three interfacing heat exchangers">
<defs>
 <linearGradient id="steel" x2="0.9" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#bdcfdf"/></linearGradient>
 <linearGradient id="flame" x2="0.5" y2="1"><stop stop-color="#fff9ee"/><stop offset="1" stop-color="#f8d6c0"/></linearGradient>
 <clipPath id="coldclip"><rect x="282" y="540" width="128" height="82" rx="11"/></clipPath>
 <clipPath id="hotclip"><rect x="738" y="540" width="128" height="82" rx="11"/></clipPath>
 <marker id="arrowQ" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7Z" fill="#8559b2"/></marker>
 <marker id="arrowW" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7Z" fill="#c69720"/></marker>
</defs>
<rect width="1920" height="705" fill="#f9fcff"/>
<!-- Subsystem cards stop at interfaces. The exchangers bridge their shared boundaries. -->
<rect x="130" y="64" width="800" height="274" rx="22" fill="#fff5ed" stroke="#efdecf" stroke-width="1.7"/>
<rect x="130" y="352" width="800" height="338" rx="22" fill="#eef9f3" stroke="#d5eadd" stroke-width="1.7"/>
<rect x="989" y="64" width="885" height="626" rx="22" fill="#edf8ff" stroke="#d5e9f4" stroke-width="1.7"/>
<text x="151" y="94" class="zone he-text">01  HELIUM · HEAT TRANSPORT</text>
<text x="151" y="381" class="zone salt-text">02  MOLTEN-SALT STORAGE</text>
<text x="1016" y="94" class="zone water-text">03  RANKINE · ELECTRICITY</text>
<g id="pipe-layer">__PIPES__</g><g id="flow-particles"/>

<!-- Equipment positions are in real SVG coordinates and match all pipe ports. -->
<g id="equip-source" class="machine">
 <rect x="259" y="144" width="123" height="116" rx="17" fill="url(#steel)" stroke="#678599" stroke-width="3"/>
 <rect x="270" y="154" width="101" height="94" rx="10" fill="url(#flame)" stroke="#e5bca0"/>
 <g id="flames" stroke="#e99455" stroke-width="5" fill="none" stroke-linejoin="round"><path d="M297 234Q284 215 300 170Q309 189 322 183Q333 212 318 234"/><path d="M348 233Q333 211 347 174Q359 192 365 191Q376 221 356 233"/></g>
 <rect x="248" y="104" width="146" height="28" rx="9" class="label-bubble"/><text x="321" y="123" class="eqname" text-anchor="middle">HEAT SOURCE</text>
</g>
<g id="equip-he-circulator" class="machine"><circle cx="471" cy="198" r="27" fill="url(#steel)" stroke="#66899f" stroke-width="3"/>
 <g id="he-rotor" transform="translate(471 198)" fill="#df9b5c"><path d="M0 0Q-9 -23 8 -20L6 0Z"/><path d="M0 0Q-9 -23 8 -20L6 0Z" transform="rotate(120)"/><path d="M0 0Q-9 -23 8 -20L6 0Z" transform="rotate(240)"/></g><circle cx="471" cy="198" r="5" fill="#fff"/><rect x="405" y="134" width="132" height="28" rx="9" class="label-bubble"/><text x="471" y="153" class="eqname" text-anchor="middle">CIRCULATOR</text>
</g>
<g id="valve-he-charge" class="machine" aria-label="Helium charging-branch valve, closed" role="img">
 <!-- Visual isolation indicator: open when any helium charging is commanded. -->
 <circle cx="800" cy="228" r="16" fill="#fffaf0" stroke="#bc9945" stroke-width="2.7"/>
 <g id="valve-disc" aria-hidden="true">
  <!-- Vertical (in line with the pipe) means OPEN; horizontal means CLOSED. -->
  <rect x="796.5" y="215" width="7" height="26" rx="2" fill="#b88c32" stroke="#805f25" stroke-width="1.2"/>
  <circle cx="800" cy="228" r="3.5" fill="#fff3d4" stroke="#805f25" stroke-width="1"/>
 </g>
 <text x="700" y="224" class="small-label">VALVE</text>
 <text x="700" y="242" id="valve-charge-text" class="small-label">CLOSED</text>
</g>
<g id="equip-steam-generator" class="machine">
 <rect x="886" y="145" width="152" height="134" rx="16" fill="url(#steel)" stroke="#658399" stroke-width="3"/>
 <rect x="898" y="156" width="128" height="112" rx="9" fill="url(#flame)" stroke="#eabf9f"/>
 <path d="M901 174H1021V190H907V206H1021V223H908V242H1020" fill="none" stroke="#d99159" stroke-width="6.5"/>
 <path d="M905 253H1019V236H911V215H1019V197H912V182H1019" fill="none" stroke="#258fb7" stroke-width="5"/>
 <rect x="871" y="105" width="182" height="28" rx="9" class="label-bubble"/><text x="962" y="124" class="eqname" text-anchor="middle">STEAM GENERATOR</text>
</g>
<g id="equip-charger" class="machine">
 <rect x="615" y="306" width="140" height="109" rx="15" fill="url(#steel)" stroke="#688699" stroke-width="3"/>
 <rect x="627" y="317" width="116" height="86" rx="8" fill="#f4fbef" stroke="#abc9aa"/>
 <path d="M630 330H739V348H634V365H741V382H634" fill="none" stroke="#dc975d" stroke-width="6"/>
 <path d="M634 391H740V372H638V354H738V336H636" fill="none" stroke="#40a277" stroke-width="5"/>
 <rect x="586" y="275" width="179" height="26" rx="8" class="label-bubble"/><text x="675" y="293" class="eqname" text-anchor="middle">STORAGE CHARGER</text>
</g>
<g id="equip-preheater" class="machine">
 <rect x="914" y="427" width="126" height="108" rx="15" fill="url(#steel)" stroke="#678397" stroke-width="3"/>
 <rect x="925" y="438" width="103" height="84" rx="8" fill="#f5fbf6" stroke="#b7d6be"/>
 <path d="M930 447H1024V463H934V480H1024V497H934" fill="none" stroke="#40a676" stroke-width="5.5"/>
 <path d="M933 510H1023V492H938V474H1021V454H935" fill="none" stroke="#298fb7" stroke-width="5"/>
 <rect x="875" y="381" width="207" height="28" rx="9" class="label-bubble"/><text x="978" y="400" class="eqname" text-anchor="middle">FEEDWATER PREHEATER</text>
</g>
<g class="machine" id="equip-cold-tank">
 <rect x="279" y="537" width="134" height="88" rx="13" fill="url(#steel)" stroke="#67899b" stroke-width="3"/>
 <g clip-path="url(#coldclip)"><rect id="cold-level" x="282" y="591" width="128" height="31" fill="#62bb8b" opacity=".85"/></g>
 <text x="346" y="559" class="tank-text" id="cold-mass">— kg</text><text x="346" y="579" class="tank-text" id="cold-temp">—°C</text><text x="346" y="597" class="tank-sub" id="cold-volume">— m³</text>
 <rect x="291" y="497" width="110" height="26" rx="8" class="tank-label-bg"/><text x="346" y="515" class="eqname" text-anchor="middle">COLD TANK</text>
</g>
<g class="machine" id="equip-hot-tank">
 <rect x="734" y="537" width="135" height="88" rx="13" fill="url(#steel)" stroke="#67899b" stroke-width="3"/>
 <g clip-path="url(#hotclip)"><rect id="hot-level" x="738" y="578" width="128" height="44" fill="#62bb8b" opacity=".85"/></g>
 <text x="802" y="559" class="tank-text" id="hot-mass">— kg</text><text x="802" y="579" class="tank-text" id="hot-temp">—°C</text><text x="802" y="597" class="tank-sub" id="hot-volume">— m³</text>
 <rect x="747" y="497" width="110" height="26" rx="8" class="tank-label-bg"/><text x="802" y="515" class="eqname" text-anchor="middle">HOT TANK</text>
</g>
<g id="equip-turbine" class="machine">
 <path d="M1325 169L1455 185V233L1325 251Z" fill="url(#steel)" stroke="#617f92" stroke-width="3"/>
 <g id="turbine-rotor" transform="translate(1390 210)" fill="#7da7be"><circle r="23" fill="#cee2eb" stroke="#6b91a8"/><path d="M0 0Q-4 -18 10 -16L6 0Z"/><path d="M0 0Q-4 -18 10 -16L6 0Z" transform="rotate(120)"/><path d="M0 0Q-4 -18 10 -16L6 0Z" transform="rotate(240)"/></g>
 <rect x="1328" y="122" width="124" height="28" rx="9" class="label-bubble"/><text x="1390" y="141" class="eqname" text-anchor="middle">TURBINE</text>
</g>
<path d="M1455 210H1575" stroke="#718b9d" stroke-width="10" stroke-linecap="round"/>
<g id="equip-gen" class="machine">
 <rect x="1575" y="171" width="130" height="79" rx="13" fill="url(#steel)" stroke="#69889a" stroke-width="3"/>
 <rect x="1566" y="136" width="148" height="28" rx="9" class="label-bubble"/><text x="1640" y="155" class="eqname" text-anchor="middle">GENERATOR</text>
 <rect x="1595" y="208" width="90" height="16" rx="8" fill="#d4e2e9"/>
 <rect x="1595" y="208" id="generator-gauge" width="2" height="16" rx="8" fill="#d6aa32"/>
 <text id="generator-percent" x="1640" y="271" text-anchor="middle" class="small-label">Output indicator</text>
</g>
<g id="equip-condenser" class="machine">
 <rect x="1532" y="395" width="158" height="92" rx="17" fill="url(#steel)" stroke="#66889b" stroke-width="3"/>
 <rect x="1544" y="406" width="134" height="71" rx="10" fill="#e6f7fd"/>
 <path d="M1548 419H1672V434H1552V452H1672V466H1554" fill="none" stroke="#78bcd5" stroke-width="6.5"/>
 <rect x="1538" y="351" width="146" height="28" rx="9" class="label-bubble"/><text x="1611" y="370" class="eqname" text-anchor="middle">CONDENSER</text>
</g>
<g id="equip-pump" class="machine">
 <circle cx="1515" cy="591" r="31" fill="url(#steel)" stroke="#628599" stroke-width="3"/>
 <g id="pump-rotor" transform="translate(1515 591)" fill="#4b9cbe"><path d="M0 0Q-8 -18 8 -17L5 0Z"/><path d="M0 0Q-8 -18 8 -17L5 0Z" transform="rotate(120)"/><path d="M0 0Q-8 -18 8 -17L5 0Z" transform="rotate(240)"/></g>
 <circle cx="1515" cy="591" r="4.5" fill="#fff"/><rect x="1433" y="646" width="164" height="28" rx="9" class="label-bubble"/><text x="1515" y="665" class="eqname" text-anchor="middle">FEEDWATER PUMP</text>
</g>

<!-- Heat input/output and mechanical/electrical work, each anchored to equipment. -->
<g class="energy-card"><rect x="68" y="150" width="166" height="57" rx="11"/><text x="82" y="172" class="heat-label">Q̇ INTO HELIUM</text><text x="82" y="193" class="heat-label" id="q-source">—</text></g>
<path d="M235 197 H255" fill="none" stroke="#8559b2" stroke-width="4" marker-end="url(#arrowQ)"/>
<g class="energy-card"><rect x="1050" y="297" width="236" height="33" rx="10"/><text x="1168" y="320" text-anchor="middle" class="heat-label" id="q-direct">Q̇ He → water —</text></g>
<path d="M1065 297 V265 H1040" fill="none" stroke="#8559b2" stroke-width="3" marker-end="url(#arrowQ)"/>
<g class="energy-card"><rect x="575" y="433" width="216" height="33" rx="10"/><text x="683" y="456" text-anchor="middle" class="heat-label" id="q-charge">Q̇ He → salt —</text></g>
<path d="M684 433 V419" fill="none" stroke="#8559b2" stroke-width="3" marker-end="url(#arrowQ)"/>
<g class="energy-card"><rect x="1097" y="520" width="230" height="33" rx="10"/><text x="1212" y="543" text-anchor="middle" class="heat-label" id="q-discharge">Q̇ salt → water —</text></g>
<path d="M1097 538 H1061 V503 H1042" fill="none" stroke="#8559b2" stroke-width="3" marker-end="url(#arrowQ)"/>
<path d="M1692 438 H1760" fill="none" stroke="#8559b2" stroke-width="4" marker-end="url(#arrowQ)"/>
<g class="energy-card"><rect x="1707" y="458" width="148" height="34" rx="10"/><text id="q-reject" x="1781" y="481" text-anchor="middle" class="heat-label">Q̇ out —</text></g>
<path d="M1706 209 H1810" fill="none" stroke="#c69720" stroke-width="4" marker-end="url(#arrowW)"/>
<!-- Electrical work label stays directly above its actual output arrow. -->
<g class="work-card"><rect x="1713" y="160" width="150" height="34" rx="10"/><text id="w-electric" x="1788" y="183" text-anchor="middle" class="work-label">Ẇ electric —</text></g>
<g class="work-card"><rect x="1655" y="623" width="194" height="35" rx="10"/><text id="w-pump" x="1752" y="646" text-anchor="middle" class="work-label">Ẇ pump —</text></g>
<path d="M1655 639 H1515 V623" fill="none" stroke="#c69720" stroke-width="3.5" marker-end="url(#arrowW)"/>

<!-- State cards sit in dedicated whitespace, connected to the physical fluid line. -->
<g class="state-leaders" fill="none" stroke="#5b91ad" stroke-width="2" stroke-linecap="round">
 <path d="M1226 190 V197"/><path d="M1663 347 H1610"/>
 <path d="M1660 563 H1610 V531"/><path d="M1283 611 V591"/>
</g>
<g class="state-anchors" fill="#fff" stroke="#548caa" stroke-width="2.3"><circle cx="1226" cy="197" r="5"/><circle cx="1610" cy="347" r="5"/><circle cx="1610" cy="531" r="5"/><circle cx="1283" cy="591" r="5"/></g>
<g class="state" transform="translate(1140 112)"><rect width="172" height="78" rx="10"/><text class="state-title" x="11" y="19">STATE 1 · TURBINE IN</text><text id="state1-t" x="11" y="39">T —</text><text id="state1-p" x="11" y="56">P —</text><text id="state1-v" x="11" y="73">v —</text></g>
<g class="state" transform="translate(1663 280)"><rect width="180" height="78" rx="10"/><text class="state-title" x="11" y="19">STATE 2 · TURBINE OUT</text><text id="state2-t" x="11" y="39">T —</text><text id="state2-p" x="11" y="56">P —</text><text id="state2-v" x="11" y="73">v —</text></g>
<g class="state" transform="translate(1660 533)"><rect width="171" height="78" rx="10"/><text class="state-title" x="11" y="19">STATE 3 · LIQUID</text><text id="state3-t" x="11" y="39">T —</text><text id="state3-p" x="11" y="56">P —</text><text id="state3-v" x="11" y="73">v —</text></g>
<g class="state" transform="translate(1190 611)"><rect width="188" height="78" rx="10"/><text class="state-title" x="11" y="19">STATE 4 · PUMP OUT</text><text id="state4-t" x="11" y="39">T —</text><text id="state4-p" x="11" y="56">P —</text><text id="state4-v" x="11" y="73">v —</text></g>
<g class="he-card" transform="translate(570 115)"><rect width="274" height="60" rx="10"/><text x="12" y="23" id="helium-state">He supply —</text><text x="12" y="43" id="helium-speed">v —</text></g>

<!-- Pipe crossover at x=800: charger inlet does not connect to direct-return stream. -->
<path d="M800 249 V270" stroke="#fffaf5" stroke-width="23" fill="none"/>
<path d="M800 249 V270" stroke="#e3975d" stroke-width="12" fill="none"/>
<!-- Mission-zone overlays track the exact three updated subsystem cards. -->
<g id="mission-mask-he" class="mission-mask" style="display:none"><rect x="130" y="64" width="800" height="274" rx="22"/><text x="358" y="116" class="mission-lock">Helium settings locked</text></g>
<g id="mission-mask-salt" class="mission-mask" style="display:none"><rect x="130" y="352" width="800" height="338" rx="22"/><text x="360" y="407" class="mission-lock">Storage settings locked</text></g>
<g id="mission-mask-water" class="mission-mask" style="display:none"><rect x="989" y="64" width="885" height="626" rx="22"/><text x="1270" y="117" class="mission-lock">Rankine settings locked</text></g>
<g class="trip-badge" id="trip-badge" role="button" tabindex="0" aria-label="Show turbine trip details"><circle cx="1442" cy="166" r="16" fill="#d74455"/><text x="1442" y="172" text-anchor="middle" font-size="22" font-weight="850" fill="#fff">!</text></g>
<!-- Helium-loop limit is separate from the Rankine turbine trip: the source
     and helium lines are highlighted only when the overall thermal stop occurs. -->
<g class="he-limit-badge" id="he-limit-badge" role="button" tabindex="0" aria-label="Show helium loop temperature limit details"><circle cx="393" cy="178" r="16" fill="#c04b33"/><text x="393" y="184" text-anchor="middle" font-size="22" font-weight="850" fill="#fff">!</text></g>
<g id="he-limit-popup" class="he-popup" transform="translate(320 432)"><rect width="520" height="98" rx="13"/><text x="16" y="29" font-size="18" font-weight="800" fill="#9b432e">Helium-loop temperature limit reached</text><text x="16" y="53" font-size="13" id="he-limit-text" fill="#824d3f">—</text><text x="16" y="75" font-size="13" fill="#824d3f">The entire simulation stops at this thermal limit.</text><g id="he-popup-close" tabindex="0" role="button"><rect x="477" y="9" width="33" height="29" rx="8" fill="#ffdfd5"/><text x="494" y="29" font-size="24" fill="#a3442e" text-anchor="middle">×</text></g></g>
<g id="failure-popup" class="popup" transform="translate(1090 364)"><rect width="405" height="94" rx="13"/><text x="14" y="27" font-size="17" font-weight="800" fill="#9d2d43">Turbine operating limit reached</text><text x="14" y="51" font-size="12" id="failure-text" fill="#924052">—</text><text x="14" y="72" font-size="12" fill="#924052">Steam loop stopped; thermal storage may continue.</text><g id="popup-close" tabindex="0" role="button"><rect x="365" y="8" width="31" height="29" rx="8" fill="#fae1e5"/><text x="380" y="29" font-size="24" fill="#9d2d43" text-anchor="middle">×</text></g></g>
</svg>'''.replace('__PIPES__',_pipes())


CSS=r'''
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:transparent;color:#223d52;font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}
.plant{border-radius:17px;overflow:hidden;border:1px solid #d6e5ed;background:#fff;box-shadow:0 4px 20px #14394c10}
.head{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;background:linear-gradient(100deg,#f3f9fd,#e8f4fa);gap:12px}
.head strong{font-size:16px}.eyebrow{display:block;font-size:10px;font-weight:850;letter-spacing:1.5px;color:#648195;margin-bottom:1px}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:11px;color:#5b7486;font-weight:650}.legend i{display:inline-block;border-radius:100%;height:9px;width:9px;margin-right:5px}
.diagram{padding:0 9px;background:#f9fcff}svg{width:100%;height:auto;display:block;max-height:none;margin:0 auto}
.zone{font-size:14px;letter-spacing:1px;font-weight:850}.he-text{fill:#af7646}.salt-text{fill:#358761}.water-text{fill:#378bab}
.eqname{font-weight:830;fill:#294a60;font-size:15px;letter-spacing:.3px}.small-label{font-size:12px;fill:#5d7789;font-weight:750}.fixed-label{font-size:11px;fill:#538263;font-weight:700}.tank-label-bg{fill:#f1faf4;stroke:#d3e9d8;stroke-width:1.5}.label-bubble{fill:#f3f8fb;stroke:#d6e4eb;stroke-width:1.5}
.machine{filter:drop-shadow(0px 2px 4px #516b8225)}
/* A quarter turn aligns the butterfly disc with the vertical pipe (open). */
#valve-disc{transform-origin:800px 228px;transform-box:view-box;transform:rotate(90deg);transition:transform .35s ease-in-out}
#valve-he-charge.valve-open #valve-disc{transform:rotate(0deg)}
#valve-he-charge #valve-charge-text{fill:#ae7c35}
#valve-he-charge.valve-open #valve-charge-text{fill:#29845c}
.tank-text{font-size:14px;font-weight:850;fill:#225a46;text-anchor:middle;paint-order:stroke;stroke:#eefbf3;stroke-width:2.5px}.tank-sub{font-size:12px;font-weight:750;fill:#477866;text-anchor:middle}
.pipe{stroke:#92a8b7;stroke-width:14;fill:none;stroke-linejoin:round;stroke-linecap:round;paint-order:stroke}.pipe.he{stroke:#e3975d}.pipe.salt{stroke:#39a06b}.pipe.water{stroke:#2d9bc7}
.pipe-rim{fill:none;stroke:#718a9b;stroke-opacity:.54;stroke-width:15;stroke-linejoin:round;stroke-linecap:round;pointer-events:none}
.pipe-fill{fill:none;stroke-width:8;stroke-linejoin:round;stroke-linecap:round;pointer-events:none}
.energy-card rect{fill:#ffffffed;stroke:#d2b7e6;stroke-width:1.4}.work-card rect{fill:#fffdf2;stroke:#dfc579;stroke-width:1.5}.heat-label{font-size:14px;fill:#8756ae;font-weight:850;paint-order:stroke;stroke:#f9fcff;stroke-width:3px}.work-label{font-size:15px;fill:#b48b19;font-weight:850;paint-order:stroke;stroke:#f9fcff;stroke-width:3px}
.state rect{fill:#f8fcff;stroke:#9cc2d7;stroke-width:1.5;filter:drop-shadow(0 2px 3px #324b5c16)}.state text{font-size:13.5px;fill:#41677b;font-weight:720}.state-title{font-size:10.5px!important;font-weight:900!important;fill:#237999!important;letter-spacing:.2px}
.he-card rect{fill:#fffaf6;stroke:#eac5a9}.he-card text{fill:#95674a;font-size:13px;font-weight:750}
.mission-mask{pointer-events:none}.mission-mask rect{fill:#ecf0f4;opacity:.61;stroke:#cad6e0;stroke-width:2;stroke-dasharray:8 6}.mission-lock{fill:#66798c;font-weight:850;font-size:15px;paint-order:stroke;stroke:white;stroke-width:5px}.trip-badge{display:none;cursor:pointer}.popup{display:none;filter:drop-shadow(0px 6px 10px #c23d4933)}.popup>rect{fill:#fff3f4;stroke:#d77884;stroke-width:1.5}.popup #popup-close{cursor:pointer}
.trip .trip-badge{display:block}.trip .pipe.water{stroke:#df5c69}.trip #equip-turbine path:first-child,.trip #equip-steam-generator rect:first-child,.trip #equip-preheater rect:first-child,.trip #equip-condenser rect:first-child,.trip #equip-pump circle:first-child{stroke:#d83b50;stroke-width:5}
.he-limit-badge{display:none;cursor:pointer}.he-popup{display:none;filter:drop-shadow(0px 6px 10px #a94d3840)}.he-popup>rect{fill:#fff3ee;stroke:#d7866e;stroke-width:1.6}.he-popup #he-popup-close{cursor:pointer}
.helium-stop .he-limit-badge{display:block}.helium-stop .pipe.he{stroke:#d55548}.helium-stop #equip-source>rect:first-child,.helium-stop #equip-he-circulator>circle:first-child{stroke:#d55548;stroke-width:5}
.playback{display:flex;align-items:center;gap:8px;padding:6px 10px;border-top:1px solid #e1ecf3}.playback button{font:inherit;font-size:12px;font-weight:800;color:#34556a;background:white;border:1px solid #ccdae3;border-radius:9px;padding:9px 12px;cursor:pointer}.playback .primary{background:#218cbb;border-color:#218cbb;color:white;min-width:83px}.playback input[type=range]{flex:1;accent-color:#238ebd;min-width:70px}.playback .stamp{font-size:12px;font-weight:850;color:#4a6e81;white-space:nowrap;font-variant-numeric:tabular-nums}.playback select{padding:8px;border:1px solid #d0dce4;border-radius:8px;color:#41687b;background:white;font-weight:700}
.meters{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));background:#f4faff;border-top:1px solid #e3edf4}.meters>div{padding:5px 8px;border-right:1px solid #dfebf2}.meters small{display:block;color:#6f8999;font-size:10px;font-weight:800;letter-spacing:.3px;margin-bottom:3px}.meters b{font-size:15px;color:#28546b}.meters .sub{font-size:10px;color:#738a96;display:block;margin-top:3px}
.status{padding:5px 10px;background:#f7fbfd;font-size:12px;color:#4d6e80;font-weight:680}.status.warn{background:#fff0f1;color:#a52c45}
@media(max-width:750px){.head{padding:7px}.head strong{font-size:13px}.legend{font-size:9px;gap:6px}.diagram{padding:0}.meters{grid-template-columns:repeat(3,minmax(0,1fr))}.meters>div{padding:8px}.meters b{font-size:13px}.playback{gap:6px;flex-wrap:wrap;padding:8px}.playback button{padding:7px}.playback .stamp{font-size:10px}}
'''

JS=r'''(()=>{
const data=window.PLANT||{},r=data.series||{},t=r.t||[]; if(!t.length)return;
const by=id=>document.getElementById(id),end=t[t.length-1];let now=0,playing=false,raf=0,last=0,theta=0,showPopup=true,showHePopup=true;
const fmt=(x,n=1)=>Number.isFinite(x)?x.toFixed(n):'—',kw=x=>fmt(x/1000,1)+' kW',c=x=>fmt(x-273.15,0)+'°C',area=d=>Math.PI*d*d/4;
const val=(k,s)=>{const a=r[k];if(!a)return NaN; if(s<=t[0])return a[0]??NaN; if(s>=end)return a[a.length-1]??NaN;let lo=0,hi=t.length-1;while(lo+1<hi){let m=(lo+hi)>>1;if(t[m]<=s)lo=m;else hi=m;}const x=a[lo],y=a[hi];if(typeof x==='number'&&typeof y==='number'&&Number.isFinite(x)&&Number.isFinite(y))return x+(y-x)*(s-t[lo])/(t[hi]-t[lo]);return x??NaN;};
const trip=()=>data.trip_time!==null&&now>=data.trip_time-0.000001;
const thermalStop=()=>Number.isFinite(data.thermal_time)&&now>=data.thermal_time-0.000001;
const heliumStop=()=>thermalStop()&&data.thermal_reason==='HELIUM_TEMPERATURE_LIMIT';
function safe(k){if(!trip())return val(k,now);const j=Math.max(0,t.findIndex(x=>x>=data.trip_time)-1);return val(k,t[j]);}
function text(id,x){const e=by(id);if(e)e.textContent=x;}
const rhoSalt=T=>Math.max(1640,2090-.636*(T-273.15));
function density(kind){const T=val('T_helium',now),Tout=val('helium_direct_out_K',now),Tc=val('helium_charge_out_K',now),P=data.he_pressure;
if(kind==='he-in')return P/(2077.1*Math.max(100,T));if(kind==='he-out')return P/(2077.1*Math.max(100,Tout));if(kind==='he-charge-out')return P/(2077.1*Math.max(100,Tc));
if(kind==='salt-hot')return rhoSalt(val('T_hot_tank',now));if(kind==='salt-cold')return rhoSalt(val('T_cold_tank',now));
const names={'rho1':'rho_state1','rho2':'rho_state2','rho3':'rho_state3','rho4':'rho_state4','rho-preheat':'rho_preheater_out'};
return safe(names[kind]);}
const config=__PIPES__;const NS='http://www.w3.org/2000/svg',paths=[];
for(let [id,g,_,flow,den,d] of config){const p=by(id),len=p.getTotalLength();const rim=document.createElementNS(NS,'path');rim.setAttribute('class','pipe-rim');rim.setAttribute('d',p.getAttribute('d'));p.parentNode.insertBefore(rim,p);
const fill=document.createElementNS(NS,'path');fill.setAttribute('class','pipe-fill');fill.setAttribute('d',p.getAttribute('d'));fill.setAttribute('stroke',g==='he'?'#efba8c':g==='salt'?'#7ccc9a':'#80cfea');p.parentNode.insertBefore(fill,p.nextSibling);
const dots=[];for(let i=0;i<Math.max(3,Math.min(12,Math.round(len/57)));i++){const dot=document.createElementNS(NS,'circle');dot.setAttribute('r',3.5);dot.setAttribute('fill','#fff');dot.style.pointerEvents='none';by('flow-particles').appendChild(dot);dots.push(dot);}
paths.push({g,flow,den,d,path:p,len,fill,dots,phase:0,velocity:0});}
function flow(k){if(k==='he-all')return data.he_flow;if(k==='he-charge')return data.he_flow*Math.max(0,val('helium_charge_fraction',now)||0);
if(k==='he-direct')return data.he_flow*(1-Math.max(0,val('helium_charge_fraction',now)||0));
if(k==='salt-charge')return Math.max(0,val('salt_charge_flow',now)||0);if(k==='salt-discharge')return Math.max(0,val('salt_discharge_flow',now)||0);if(k==='water')return trip()?0:data.water_flow;return 0;}
function pipes(dt){const sv={he:2.7,salt:52,water:2.9};for(let x of paths){const dens=density(x.den);x.velocity=dens>0?flow(x.flow)/(dens*area(x.d)):0;
// Screen speed is proportional to m/(rho*A) within each fluid family; the
// visual-family multiplier only makes very slow salt motion perceptible.
const pixelsPerSec=x.velocity*sv[x.g];x.phase=(x.phase+Math.max(0,dt)*pixelsPerSec)%x.len;
// Density changes the fill only. Rims and particles remain visible at every state.
const logR=Math.log10(Math.max(.001,dens));
const fillAlpha=x.g==='water'?Math.max(.34,Math.min(.90,.42+.16*(logR+1)))
    :x.g==='he'?Math.max(.50,Math.min(.83,.55+.12*logR)):.76;
x.fill.style.strokeOpacity=String(fillAlpha);for(let i=0;i<x.dots.length;i++){const s=(x.phase+x.len*i/x.dots.length)%x.len,pt=x.path.getPointAtLength(s);const z=x.dots[i];z.setAttribute('cx',pt.x);z.setAttribute('cy',pt.y);z.style.opacity=x.velocity>1e-7?'0.95':'0';}}
}
function render(){const qs=val('Qsource',now),qd=val('Qdirect',now),qc=val('Qcharge',now),qdis=val('Qdischarge',now),qsteam=val('Qsteam',now),we=val('cycle_electric_W',now),p=Number.isFinite(we)?we:0;
const ht=val('T_hot_tank',now),ct=val('T_cold_tank',now),mh=val('hot_salt_kg',now),mt=data.salt_mass,mc=mt-mh;
text('q-source',kw(qs));text('q-direct','Q̇ He → water '+kw(qd));text('q-charge','Q̇ He → salt '+kw(qc));text('q-discharge','Q̇ salt → water '+kw(qdis));text('q-reject','Q̇ out '+kw(val('condenser_heat_W',now)));text('w-electric','Ẇ '+kw(p));text('w-pump','Ẇ pump '+kw(val('feedpump_shaft_W',now)));
// Binary display of the actual computed charge flow: partial flows are simply 'OPEN'.
const chargingOpen=Math.max(0,flow('he-charge'))>1e-8;
by('valve-he-charge').classList.toggle('valve-open',chargingOpen);
by('valve-he-charge').setAttribute('aria-label','Helium charging-branch valve, '+(chargingOpen?'open':'closed'));
text('valve-charge-text',chargingOpen?'OPEN':'CLOSED');
text('metric-source',kw(qs));text('metric-steam',kw(qsteam));text('metric-storage',kw(qc)+' / '+kw(qdis));text('metric-electric',kw(p));
const goal=data.benchmark_energy_kWh;
if(goal&&goal>0){if(Number.isFinite(data.benchmark_score_pct)){
text('metric-benchmark',fmt(data.benchmark_score_pct,1)+'%');text('benchmark-note','% of best feasible found · full-run energy');
}else{text('metric-benchmark','Not feasible');text('benchmark-note','Run tripped or stopped before target duration');}}
else{text('metric-benchmark','Not assessed');text('benchmark-note','Search unavailable for this scenario');}
const peak=data.benchmark_power_W||Math.max(1,...(r.cycle_electric_W||[]).filter(x=>Number.isFinite(x)));
by('generator-gauge').setAttribute('width',String(Math.min(79,79*Math.max(0,p)/Math.max(1,peak))));text('generator-percent',goal?'Relative to benchmark':'Relative to run peak');
for(const [side,m,T,x] of [['cold',mc,ct,258],['hot',mh,ht,714]]){let vol=m/rhoSalt(T),vmax=mt/rhoSalt(838.15)/.90,f=Math.max(.02,Math.min(.94,vol/vmax));by(side+'-level').setAttribute('y',String(622-82*f));by(side+'-level').setAttribute('height',String(82*f));text(side+'-mass',fmt(m,0)+' kg');text(side+'-temp',c(T));text(side+'-volume',fmt(vol,2)+' m³');}
const Th=val('T_helium',now),rhoHe=density('he-in'),heV=data.he_flow/(rhoHe*area(.095));text('helium-state','He supply '+c(Th)+' · '+fmt(data.he_pressure/1e6,1)+' MPa');text('helium-speed','v '+fmt(heV,1)+' m/s · display Ø 95 mm');
const temperatures=['steam_T1_K','steam_T2_K','T_state3_K','T_state4_K'],densityKeys=['rho1','rho2','rho3','rho4'],D=[.022,.1,.007,.007];
for(let k=0;k<4;k++){const n=k+1,T=safe(temperatures[k]),rh=density(densityKeys[k]);text('state'+n+'-t','T '+c(T));text('state'+n+'-p','P '+(k===0||k===3?fmt(data.p_boiler/1e6,2)+' MPa':fmt(data.p_condenser/1000,0)+' kPa'));text('state'+n+'-v','v '+fmt(rh>0?data.water_flow/(rh*area(D[k])):NaN,1)+' m/s');}
by('plant-diagram').classList.toggle('trip',trip());by('failure-popup').style.display=trip()&&showPopup?'block':'none';
by('plant-diagram').classList.toggle('helium-stop',heliumStop());by('he-limit-popup').style.display=heliumStop()&&showHePopup?'block':'none';
if(heliumStop()){text('he-limit-text','Helium '+c(val('T_helium',now))+' (limit: 900°C) · t='+fmt(data.thermal_time,0)+' s');}
if(trip()){let q=safe('turbine_x2');text('failure-text',(data.trip_reason||'STEAM LIMIT').replaceAll('_',' ')+' at t='+fmt(data.trip_time,0)+' s'+(Number.isFinite(q)?' · x₂='+fmt(q,3):''));}
by('btn-play').textContent=playing?'Ⅱ Pause':'▶ Play';by('now-text').textContent=fmt(now,0)+' / '+fmt(end,0)+' s';by('scrub').value=now;
by('status').textContent=thermalStop()?'Simulation terminated at '+fmt(data.thermal_time,0)+' s · '+(data.thermal_reason||'THERMAL LIMIT').replaceAll('_',' ')+(trip()?' · turbine previously tripped at '+fmt(data.trip_time,0)+' s':''):trip()?'Rankine stopped at '+fmt(data.trip_time,0)+' s · steam states frozen · salt and helium may continue':'t = '+fmt(now,0)+' s · '+kw(qs)+' into helium · '+kw(qsteam)+' to water · '+kw(p)+' electricity';by('status').classList.toggle('warn',trip()||thermalStop());
by('flames').style.opacity=String(.25+.7*Math.min(1,Math.max(.0,qs)/(data.nominal_power||300e3)));}
function draw(dt=0){pipes(dt);render();}
function loop(z){raf=0;if(!playing)return;const dt=last?Math.min(.12,(z-last)/1000):0;last=z;now=Math.min(end,now+dt*Number(by('speed').value));if(!trip()){const we=val('cycle_electric_W',now);theta+=dt*Math.max(0,we)/900;}by('turbine-rotor').setAttribute('transform',`translate(1390 210) rotate(${theta})`);by('pump-rotor').setAttribute('transform',`translate(1515 591) rotate(${theta*.75})`);by('he-rotor').setAttribute('transform',`translate(471 198) rotate(${theta*.9})`);draw(dt);if(now<end)raf=requestAnimationFrame(loop);else{playing=false;last=0;draw();}}
function pause(){playing=false;if(raf)cancelAnimationFrame(raf);raf=0;last=0;draw();}
by('btn-play').onclick=()=>{if(playing)return pause();if(now>=end)now=0;playing=true;last=0;raf=requestAnimationFrame(loop);draw();};
by('btn-reset').onclick=()=>{pause();now=0;theta=0;draw();};
by('scrub').oninput=()=>{const target=+by('scrub').value;pause();now=target;draw();};
by('trip-badge').onclick=()=>{showPopup=!showPopup;draw();};by('popup-close').onclick=()=>{showPopup=false;draw();};
by('trip-badge').onkeydown=e=>{if(e.key==='Enter'){showPopup=!showPopup;draw();}};
by('he-limit-badge').onclick=()=>{showHePopup=!showHePopup;draw();};by('he-popup-close').onclick=()=>{showHePopup=false;draw();};
by('he-limit-badge').onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showHePopup=!showHePopup;draw();}};
const focus=data.mission_focus||'all';
for(const [zone,locked] of [['he',focus==='rankine'],['salt',focus==='direct'||focus==='rankine'||focus==='helium_water'],['water',focus==='direct'||focus==='storage']]){
  const el=by('mission-mask-'+zone);if(el)el.style.display=locked?'block':'none';
}
document.addEventListener('visibilitychange' ,()=>{if(document.hidden)pause();});draw();
})();'''

HTML=r'''<!doctype html><html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><style>__CSS__</style></head><body>
<div class="plant"><div class="head"><div><small class="eyebrow">SYSTEM ANIMATION</small><strong>Thermal Energy Storage with Steam Rankine Cycle</strong></div><div class="legend"><span><i style="background:#e3975d"></i>Helium</span><span><i style="background:#39a06b"></i>Molten salt</span><span><i style="background:#2d9bc7"></i>Water</span><span style="color:#8959b2">Q̇ Heat</span><span style="color:#b48b19">Ẇ Work</span></div></div>
<div class="diagram">__SVG__</div>
<div class="playback"><button id="btn-play" class="primary">▶ Play</button><button id="btn-reset">↺ Reset</button><input id="scrub" type="range" min="0" max="1600" step=".1" value="0" aria-label="Simulation time"/><span class="stamp" id="now-text">—</span><select id="speed" aria-label="Playback speed"><option value="1">1×</option><option value="10">10×</option><option value="30">30×</option><option value="100" selected>100×</option></select></div>
<div class="meters"><div><small>Q̇ INTO HELIUM</small><b id="metric-source">—</b></div><div><small>Q̇ TO STEAM</small><b id="metric-steam">—</b></div><div><small>Q̇ STORAGE · IN/OUT</small><b id="metric-storage">—</b></div><div><small>Ẇ ELECTRIC</small><b id="metric-electric">—</b></div><div><small>OPTIMIZATION SCORE <span title="Score = 100 × this run's net electrical energy / best feasible energy FOUND by the bounded search. 100% means it matches the best found; this is not a proven global optimum. The search keeps heat-input pattern, initial salt inventory, simulation duration, installed exchanger UAs and component efficiencies fixed while testing feedwater/helium flows, Rankine pressures and storage routing targets. A run that trips an operating limit is infeasible." style="cursor:help;border:1px solid #8ca5b3;border-radius:50%;font-size:9px;padding:0 4px;display:inline-block;line-height:14px" aria-label="Optimization score explanation">?</span></small><b id="metric-benchmark">—</b><span id="benchmark-note" class="sub">—</span></div></div><div class="status" id="status">—</div></div>
<script>window.PLANT=__DATA__;__JS__</script>
<script>(function(){
  const fit=()=>{const h=Math.ceil(document.querySelector('.plant').getBoundingClientRect().height)+3;
    window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setFrameHeight',height:h},'*');};
  if(window.ResizeObserver){new ResizeObserver(fit).observe(document.querySelector('.plant'));}
  window.addEventListener('resize',fit);fit();
})();</script></body></html>'''


def render_markup(result, params, *, benchmark=None):
    import numpy as np
    keys=('t','Qsource','Qdirect','Qcharge','Qdischarge','Qsteam','T_helium','T_hot_tank','T_cold_tank','hot_salt_kg','helium_charge_fraction','helium_direct_out_K','helium_charge_out_K','steam_T1_K','steam_T2_K','T_state3_K','T_state4_K','rho_state1','rho_state2','rho_state3','rho_state4','rho_preheater_out','turbine_x2','cycle_electric_W','feedpump_shaft_W','condenser_heat_W','salt_charge_flow','salt_discharge_flow','operating_status')
    goal=(benchmark or {}).get('best_energy_kWh')
    feasible=(result.get('rankine_trip_time_s') is None and not result.get('stopped_early',False)
              and float(result['t'][-1])>=float(params['simulation_duration_s'])-1e-6
              and np.all(np.asarray(result['operating_status'])=='OK'))
    if feasible and goal is not None and goal>0:
        power=np.nan_to_num(np.asarray(result['cycle_electric_W'],dtype=float),nan=0.,posinf=0.,neginf=0.)
        E=float(np.trapezoid(power,np.asarray(result['t'],dtype=float))/3.6e6)
        score=min(100.,100*E/goal)
    else:
        score=None
    payload=dict(series={k:result[k] for k in keys if k in result},salt_mass=params['salt_mass_kg'],water_flow=params['water_flow_kg_s'],he_flow=params['helium_flow_kg_s'],he_pressure=5e6,p_boiler=params['boiler_pressure_Pa'],p_condenser=params['condenser_pressure_Pa'],nominal_power=params['source_base_kW']*1e3,trip_time=result.get('rankine_trip_time_s'),trip_reason=result.get('rankine_trip_reason'),thermal_time=result.get('failure_time_s'),thermal_reason=result.get('failure_reason'),benchmark_energy_kWh=goal,benchmark_score_pct=score,benchmark_power_W=(benchmark or {}).get('best_peak_W'),mission_focus=params.get('_mission_focus','all'))
    safe_json=json.dumps(_clean(payload),allow_nan=False,separators=(',',':')).replace('</','<\\/')
    config=json.dumps([[i,g,d,f,den,diam] for i,g,d,f,den,diam in PIPES],separators=(',',':'))
    return HTML.replace('__CSS__',CSS).replace('__SVG__',SVG).replace('__DATA__',safe_json).replace('__JS__',JS.replace('__PIPES__',config))


def plant(*,result,params,benchmark=None,**kwargs):
    import streamlit.components.v1 as components
    return components.html(render_markup(result,params,benchmark=benchmark),height=790,scrolling=False)
