from dataclasses import dataclass
@dataclass(frozen=True)
class Company:
    ticker:str
    name:str=""
    sector:str=""
    industry:str=""
    research_status:str=""
    priority:str=""
