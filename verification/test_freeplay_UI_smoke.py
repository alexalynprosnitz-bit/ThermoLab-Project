"""Headless Streamlit UI smoke tests. Uses mock water properties, NOT CoolProp."""
import sys,types,runpy,tempfile
from pathlib import Path
root=Path(__file__).parent
app_root=Path(__file__).resolve().parents[1]/'thermolab'
from thermolab import case_store
from thermolab import benchmark_store
benchmark_store.get=lambda cfg: {'best_energy_kWh':100.,'best_peak_W':100000.,'evaluated':48,'feasible':21}
_temp=tempfile.TemporaryDirectory()
case_store.DATA_FILE=Path(_temp.name)/'cases.json'
runpy.run_path(str(root/'test_envelope_mock.py'))

class S:
    def __init__(self):self.calls=[];self.profile='sinusoidal'
    def __enter__(self):return self
    def __exit__(self,*v):return False
    def __getattr__(self,n):
        if n in ('form','expander','container','spinner','status','columns'):
            if n=='columns':return lambda c,**k:[self for _ in range(c if isinstance(c,int) else len(c))]
            return lambda *a,**k:self
        if n=='slider':return lambda name,*a,**k:(self.calls.append(('slider',name)) or (a[2] if len(a)>2 else k.get('value')))
        if n=='radio':return lambda name,options,**k:self.profile
        if n=='checkbox':return lambda *a,**k:False
        if n=='form_submit_button':return lambda *a,**k:True
        if n=='button':return lambda *a,**k:False
        if n=='multiselect':return lambda label,opts,**kw:kw.get('default',[])
        if n=='selectbox':return lambda label,opts,**kw:list(opts)[kw.get('index',0)]
        if n=='plotly_chart':return lambda fig,**k:self.calls.append(('chart',len(fig.data)))
        if n=='metric':return lambda *a,**k:self.calls.append(('metric',a))
        if n=='error':return lambda *a,**k:print('ST ERROR:',a,k)
        if n=='download_button':return lambda *a,**k:self.calls.append(('download',a))
        if n=='stop':return lambda : (_ for _ in ()).throw(RuntimeError('Unexpected st.stop'))
        return lambda *a,**k:self

for profile in ['constant','ramp','sinusoidal']:
    stub=S();stub.profile=profile
    mod=types.ModuleType('streamlit')
    for n in ('set_page_config','markdown','title','caption','status','expander','form','columns','slider','checkbox','container','form_submit_button','spinner','metric','error','warning','success','info','divider','progress','plotly_chart','dataframe','download_button','write','code','stop','radio','button','multiselect','selectbox'):
        setattr(mod,n,getattr(stub,n))
    mod.cache_data=lambda **k:lambda f:f
    mod.session_state={}
    comp=types.ModuleType('streamlit.components.v1');comp.html=lambda markup,**k:stub.calls.append(('animation',len(markup)))
    sys.modules['streamlit.components']=types.ModuleType('streamlit.components')
    sys.modules['streamlit.components.v1']=comp
    sys.modules['streamlit']=mod
    runpy.run_path(str(app_root/'freeplay_app.py'))
    assert mod.session_state['freeplay_config']['profile']==profile
    labels=[c[1] for c in stub.calls if c[0]=='slider']
    assert ('Ramp start (s)' in labels)==(profile=='ramp'),labels
    assert ('Oscillation period (s)' in labels)==(profile=='sinusoidal'),labels
    assert any(c[0]=='animation' for c in stub.calls)
    assert len([c for c in stub.calls if c[0]=='chart'])>=3
    assert len([c for c in stub.calls if c[0]=='download'])==1
    r=mod.session_state['freeplay_run']
    assert abs(r['energy_balance_residual_J'])<1e-3
    print('PASS: form -> simulation -> visual -> metrics -> charts for profile',profile)
print('PASS: all three profile-dependent control layouts')
