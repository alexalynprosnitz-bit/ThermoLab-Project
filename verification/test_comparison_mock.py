"""Exercises persistent case serialization and the component-compare view with fake Streamlit.
This tests UI logic and storage, NOT real CoolProp values or a live Streamlit server.
"""
import runpy
import tempfile
import types
import sys
from pathlib import Path
from dataclasses import replace,asdict
from thermolab import case_store
from thermolab.option3_model import Plant,run_option3

root=Path(__file__).parent
app_root=Path(__file__).resolve().parents[1]/'thermolab'
with tempfile.TemporaryDirectory() as directory:
    case_store.DATA_FILE=Path(directory)/'cases.json'
    # Test harness supplies fake steam properties; not a real thermodynamics validation.
    runpy.run_path(str(root/'test_envelope_mock.py'))
    p1=Plant(profile='constant'); r1=run_option3(p1)
    p2=replace(p1,UA_direct_W_K=3400); r2=run_option3(p2)
    first=case_store.record_case(asdict(p1),r1)
    duplicate=case_store.record_case(asdict(p1),r1)
    assert first['id']==duplicate['id']
    second=case_store.record_case(asdict(p2),r2)
    assert len(case_store.load_cases())==2
    assert first['metrics']['direct_heat_kW']!=second['metrics']['direct_heat_kW']
    assert Path(case_store.DATA_FILE).exists()

    class Stub(types.ModuleType):
        def __init__(self):
            super().__init__('streamlit');self.table_count=0;self.chart_count=0
        def __getattr__(self,key):
            if key=='columns':return lambda n,**kw:[self for _ in range(n if isinstance(n,int) else len(n))]
            if key=='expander':return lambda *a,**kw:self
            if key=='selectbox':
                def choose(title,values,**kw):return list(values)[kw.get('index',0)]
                return choose
            if key=='multiselect':return lambda label,opts,**kw:kw.get('default',[])
            if key=='button':return lambda *a,**kw:False
            if key=='dataframe':return lambda *a,**kw:setattr(self,'table_count',self.table_count+1)
            if key=='plotly_chart':return lambda *a,**kw:setattr(self,'chart_count',self.chart_count+1)
            if key=='stop':return lambda :(_ for _ in ()).throw(RuntimeError('Unexpected stop'))
            return lambda *a,**kw:False
        def __enter__(self):return self
        def __exit__(self,*a):return False
    stub=Stub();stub.session_state={};sys.modules['streamlit']=stub
    runpy.run_path(str(app_root/'compare_app.py'))
    assert stub.table_count>=1 and stub.chart_count>=3,(stub.table_count,stub.chart_count)
    print('PASS: comparison persists two cases, compares calculated outputs, renders tables, time curves and cross-run sensitivity chart')
