import pandas as pd
from services.pipeline_service import filter_universe

def test_pipeline_filters_sector_status_and_query():
    frame=pd.DataFrame([{"Ticker":"RSKD","Company":"Riskified","Sector":"Fintech","Research Status":"Priority Research"},{"Ticker":"AEHR","Company":"Aehr Test","Sector":"Semiconductors & AI","Research Status":"Initial screen"}])
    result=filter_universe(frame,"Fintech","Priority Research","risk")
    assert result["Ticker"].tolist()==["RSKD"]
