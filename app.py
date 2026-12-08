import os
os.environ['STREAMLIT_BROWSER_GATHER_USAGE_STATS'] = 'false'

import streamlit as st
from ui import pages
from ui.theme import inject_theme

st.set_page_config(layout='wide', page_title='AquaRoot')
inject_theme()
PAGES = {
    'Home': pages.home_page, 'General Solver': pages.general_solver_page,
    'Wastewater': pages.wastewater_page, 'Pollutant Decay': pages.pollutant_decay_page,
    'River Pollution': pages.river_pollution_page, 'How to use': pages.how_to_page,
}
st.sidebar.markdown('### AquaRoot')
st.sidebar.caption('Root finding, clearly explained.')
page = st.sidebar.radio('Page', list(PAGES), key='navigation', label_visibility='collapsed')
PAGES[page]()
