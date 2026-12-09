"""Stable Streamlit entrypoint: Season 19 plus the intact Season 18 archive."""
from pathlib import Path
import runpy
import streamlit as st

selection = st.sidebar.radio('Competition', ['Season 19 · Grower or Shower', 'Season 18 · Results'])
root = Path(__file__).resolve().parent
target = root.parent / 'season19' / 'app.py' if selection.startswith('Season 19') else root / 'season18_archive.py'
runpy.run_path(str(target), run_name='__main__')
