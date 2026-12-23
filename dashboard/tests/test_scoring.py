WEIGHTS={"TAM & Structural Growth":15,"Revenue Growth & Durability":15,"Unit Economics & Margin Potential":12,"Competitive Moat & Differentiation":15,"Management & Governance":10,"Balance Sheet, Cash Runway & Dilution":10,"Valuation & Asymmetry":10,"Catalysts & Execution":5,"Market Structure, Float & Institutional Neglect":8}
def test_scoring_weights_sum_to_100():
    assert sum(WEIGHTS.values())==100
