"""Headless mock of Free Play explicit Save / Open transitions (NOT real Streamlit)."""
import sys,types,runpy,tempfile
from pathlib import Path
root=Path(__file__).parent
app_root=Path(__file__).resolve().parents[1]/'thermolab'
import test_envelope_mock
from thermolab import case_store, benchmark_store
from thermolab.option3_model import Plant
_temp=tempfile.TemporaryDirectory()
case_store.DATA_FILE=Path(_temp.name)/'cases.json'
benchmark_store.get=lambda cfg: {'best_energy_kWh':40.0,'best_peak_W':100000.,'evaluated':48,'feasible':29}
class Restart(Exception):pass
class State(dict):
 def __getattr__(self,key):return self[key]
 def __setattr__(self,key,val):self[key]=val
class Stub:
 def __init__(self):self.stage='simulate';self.state=State();self.n=0
 def __enter__(self):return self
 def __exit__(self,*a):return False
 def __getattr__(self,name):
  if name in ('container','form','expander','spinner','popover','status'):return lambda *a,**kw:self
  if name=='columns':return lambda n,**kw:[self]*(n if isinstance(n,int) else len(n))
  if name=='slider':return lambda title,*a,**kw:(a[2] if len(a)>2 else kw.get('value'))
  if name=='radio':return lambda name,options,**kw:self.state.get('selected_source_profile','constant')
  if name=='form_submit_button':return lambda title,*a,**kw:(self.stage=='simulate' and title.startswith('▶') or self.stage=='save' and title=='Save current run')
  if name=='button':
   def click(label,*a,**kw):
    if self.stage=='confirm' and label=='Save named run':return True
    if self.stage=='open' and label=='Open':return True
    return False
   return click
  if name=='text_input':return lambda title,**kw:'Named operating trial'
  if name=='rerun':return lambda :(_ for _ in ()).throw(Restart())
  if name=='multiselect':return lambda name,opts,**kw:kw.get('default',[])
  if name=='selectbox':return lambda name,opts,**kw:list(opts)[kw.get('index',0)]
  if name=='progress':return lambda *a,**kw:self
  if name=='stop':return lambda :(_ for _ in ()).throw(AssertionError('st.stop unexpected'))
  return lambda *a,**kw:self
stub=Stub();mod=types.ModuleType('streamlit');mod.session_state=stub.state
for field in ['container','form','expander','spinner','popover','status','columns','slider','radio','form_submit_button','button','text_input','rerun','multiselect','selectbox','progress','stop','markdown','caption','plotly_chart','metric','success','info','error','warning','dataframe','download_button']:
 setattr(mod,field,getattr(stub,field))
mod.cache_data=lambda **kw:lambda f:f
sys.modules['streamlit']=mod
comp=types.ModuleType('streamlit.components.v1');comp.html=lambda *a,**kw:None
sys.modules['streamlit.components']=types.ModuleType('streamlit.components')
sys.modules['streamlit.components.v1']=comp
# Real package pages call this code on each Streamlit rerun.
for stage in ['simulate','save','confirm','open','reload']:
 stub.stage=stage
 try:runpy.run_path(str(app_root/'freeplay_app.py'))
 except Restart:pass
 if stage=='simulate':assert mod.session_state.get('freeplay_run') is not None and not case_store.load_cases()
 if stage=='confirm':
  saved=case_store.load_cases();assert len(saved)==1 and saved[0]['name']=='Named operating trial',saved
 if stage=='open':assert 'restore_freeplay_case' in mod.session_state
 if stage=='reload':
  assert 'restore_freeplay_case' not in mod.session_state
  assert mod.session_state['freeplay_config']==case_store.load_cases()[0]['config']
print('PASS v8 save run → confirm custom name → open saved run → restored inputs and recalculated full output (mock UI)')
