import streamlit as st

def render_kpis(items:list[tuple[str,str|int|float]])->None:
    columns=st.columns(len(items))
    for column,(label,value) in zip(columns,items): column.metric(label,value)
