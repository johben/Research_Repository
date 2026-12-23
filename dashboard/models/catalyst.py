from dataclasses import dataclass
@dataclass(frozen=True)
class Catalyst:
    ticker:str
    name:str
    expected_window:str=""
    status:str=""
    source_url:str=""
