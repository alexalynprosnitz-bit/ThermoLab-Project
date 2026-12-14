from pathlib import Path
import streamlit as st

st.set_page_config(page_title='THERMOLAB | Heat to Electricity', page_icon='⚡', layout='wide',initial_sidebar_state='collapsed')

#Page formatting
st.markdown('''<style>
.block-container{max-width:1660px;padding:0.45rem .9rem 1rem!important}[data-testid="stAppViewContainer"]{background:#f7fafc}[data-testid="stHeader"]{background:#f7fafc}
.guide-header{background:linear-gradient(108deg,#163d5d,#256b83);color:#fff;border-radius:15px;padding:16px 21px;display:flex;justify-content:space-between;gap:16px;align-items:center;margin-top:6px}
.guide-header h2{font-size:24px;margin:.1rem 0 .2rem;color:white!important}
.guide-header p{font-size:13px;color:#d6ebf4;margin:0}
.chapter-kicker{font-size:10px;letter-spacing:1.4px;font-weight:800;color:#9ee2e4}
.guide-step{font-size:13px;font-weight:800;color:#f7f9fa;white-space:nowrap}
.guide-task{border:1px solid #b9d9e8;background:#f2faff;border-radius:13px;padding:14px 18px;margin:10px 0}
.guide-task .chapter-kicker{color:#2b7795}
.guide-task h3{font-size:20px;margin:2px 0 4px}
.guide-task p{font-size:14px;color:#3b5766;margin:3px 0 11px}
.guide-objective{border-top:1px solid #d4e5eb;padding-top:7px;color:#28506b;font-size:13px}
</style>''', unsafe_allow_html=True)

#Main Page Navigation: includes Freeplay, Guided Mission, and Comparison Mode
root = Path(__file__).resolve().parent
free = st.Page(str(root/'thermolab'/'freeplay_app.py'), title='Free Play', icon='⚡', url_path='freeplay', default=True)
missions = st.Page(str(root/'thermolab'/'mission_app.py'), title='Guided Missions', icon='🎓', url_path='missions')
compare = st.Page(str(root/'thermolab'/'compare_app.py'), title='Compare Runs', icon='📊', url_path='compare')
page = st.navigation([free, missions, compare], position='top')
page.run()
