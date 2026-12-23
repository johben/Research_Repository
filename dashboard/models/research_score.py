from dataclasses import dataclass
@dataclass(frozen=True)
class ResearchScore:
    ticker:str
    category:str
    weight_points:float|None
    rating_0_to_5:float|None
    evidence:str=""
    source_url:str=""
    data_as_of:str=""
