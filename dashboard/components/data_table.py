import pandas as pd
import streamlit as st

def render_table(frame:pd.DataFrame)->None:
    if frame.empty: st.info("No records available."); return
    st.dataframe(frame,use_container_width=True,hide_index=True)
