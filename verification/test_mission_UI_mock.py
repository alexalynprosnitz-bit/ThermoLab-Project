"""Guided mission smoke test with fake Streamlit and mock steam properties.
This checks UI state transitions only. It is NOT real-CoolProp validation.
"""
import sys,types,runpy,tempfile
from pathlib import Path
root=Path(__file__).parent
app_root=Path(__file__).resolve().parents[1]/'thermolab'
from thermolab import progress_store
_temp=tempfile.TemporaryDirectory()
progress_store.FILE=Path(_temp.name)/'progress.json'
runpy.run_path(str(root/'test_envelope_mock.py'))

class State(dict):
    def __getattr__(self,k):return self[k]
    def __setattr__(self,k,v):self[k]=v

class S:
    def __init__(self,state):self.state=state;self.run_count=0;self.water_flow=.09;self.submit=True;self.inspect_choice=None
    def __enter__(self):return self
    def __exit__(self,*a):return False
    def __getattr__(self,n):
        if n in ('form','expander','popover','container','spinner','columns'):
            if n=='columns':return lambda col,**k:[self for _ in range(col if isinstance(col,int) else len(col))]
            return lambda *a,**k:self
        if n=='slider':
            def f(label,*args,**k):
                if label=='Feedwater flow (kg/s)' and not k.get('disabled'):return self.water_flow
                return args[2] if len(args)>=3 else k.get('value')
            return f
        if n=='form_submit_button':return lambda *a,**k:self.submit
        if n=='multiselect':return lambda *a,**k:k.get('default',[])
        if n=='selectbox':return lambda label,choices,**k:(self.inspect_choice if label=='Inspect saved run and its plots' and self.inspect_choice is not None else list(choices)[k.get('index',0)])
        if n=='radio':
            def f(label,choices,**k):
                for ans in ('Total net electrical energy over the required interval','The same heat is distributed over more kilograms per second','It can sustain supplementary heat delivery longer before depletion','Charging also requires available excess heat, temperature difference, tank capacity and controller permission','The pump must produce a larger liquid pressure rise','Net electrical energy over the same heat input, stored energy and duration, provided neither design trips'):
                    if ans in choices:return ans
                return choices[0]
            return f
        if n=='button':return lambda *a,**k:False
        if n in ('metric','error','success','warning','info','caption','markdown','write','download_button','line_chart','plotly_chart','dataframe','progress','latex','stop'):
            return lambda *a,**k:None
        return lambda *a,**k:None
state=State();view=S(state)
mod=types.ModuleType('streamlit');mod.session_state=state
for name in ('form','expander','popover','container','spinner','columns','slider','form_submit_button','multiselect','selectbox','radio','button','metric','error','success','warning','info','caption','markdown','write','download_button','line_chart','plotly_chart','dataframe','progress','latex','stop'):
    setattr(mod,name,getattr(view,name))
component=types.ModuleType('streamlit.components.v1');component.html=lambda *a,**k:None
sys.modules['streamlit']=mod
sys.modules['streamlit.components']=types.ModuleType('streamlit.components')
sys.modules['streamlit.components.v1']=component
# intro should unlock task 1 after one run and concept check
runpy.run_path(str(app_root/'mission_app.py'))
assert state.missions['unlocked']==1,state.missions
assert state.missions['completed']==[0],state.missions
# task one requires comparing two real configurations
state.missions['current']=1
runpy.run_path(str(app_root/'mission_app.py'))
assert state.missions['unlocked']==1
view.water_flow=.10
runpy.run_path(str(app_root/'mission_app.py'))
assert state.missions['unlocked']==2,state.missions
assert len(state.missions['records']['1'])==2
# Click back into the first run without creating another experiment.
view.submit=False
view.inspect_choice=0
scope=runpy.run_path(str(app_root/'mission_app.py'))
assert scope['selected_run']==0
assert abs(scope['config']['water_flow_kg_s']-0.09)<1e-8,scope['config']
assert len(state.missions['records']['1'])==2
print('PASS guided mission intro, 2-run comparison and reselecting earlier run for plots')
