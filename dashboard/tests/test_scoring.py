import pandas as pd
from config.scoring_weights import SCORING_WEIGHTS
from services.scoring_service import score_ticker

def test_scoring_weights_sum_to_100():
    assert sum(SCORING_WEIGHTS.values())==100

def test_incomplete_score_has_no_final_score():
    frame=pd.DataFrame([{"Ticker":"RSKD","Category":"TAM & Structural Growth","Weight (points)":"15","Rating (0-5)":"4"}])
    result=score_ticker(frame,"RSKD")
    assert result["complete"] is False and result["final_score"] is None

def test_complete_score_calculates_weighted_result():
    frame=pd.DataFrame([{"Ticker":"TEST","Category":c,"Weight (points)":str(w),"Rating (0-5)":"5"} for c,w in SCORING_WEIGHTS.items()])
    result=score_ticker(frame,"TEST")
    assert result["complete"] is True and result["final_score"]==100
