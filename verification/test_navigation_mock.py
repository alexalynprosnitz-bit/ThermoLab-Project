"""Tests the native top navigation wiring without substituting HTML links.

This verifies the three paths are registered and mapped correctly. It does
NOT replace a real Streamlit browser click test.
"""
from pathlib import Path
import sys
import types
import runpy

class FakePage:
    def __init__(self, source, title, icon, url_path=None, default=False):
        self.source=Path(source)
        self.title=title
        self.icon=icon
        self.url_path=url_path
        self.default=default
    def run(self):
        assert self.source.exists(), self.source
        FakeST.runs.append(self.source.name)

class FakeST(types.ModuleType):
    runs=[]
    selected=0
    def __init__(self):
        super().__init__('streamlit')
    def set_page_config(self, **kw): pass
    def markdown(self, text, **kw): pass
    def Page(self, source, **kw): return FakePage(source, **kw)
    def navigation(self, pages, *, position='sidebar'):
        assert position=='top', position
        assert len(pages)==3
        assert [p.title for p in pages]==['Free Play','Guided Missions','Compare Runs']
        assert [p.source.name for p in pages]==['freeplay_app.py','mission_app.py','compare_app.py']
        assert [p.url_path for p in pages]==['freeplay','missions','compare']
        assert sum(p.default for p in pages)==1
        return pages[self.selected]

fake=FakeST()
sys.modules['streamlit']=fake
for selected,expected in [(0,'freeplay_app.py'),(1,'mission_app.py'),(2,'compare_app.py')]:
    fake.selected=selected
    runpy.run_path(str((Path(__file__).resolve().parents[1] / 'app.py')),run_name='__main__')
    assert fake.runs[-1]==expected,(selected,fake.runs)
print('PASS native top navigation: Free Play, Guided Missions, Compare Runs')
