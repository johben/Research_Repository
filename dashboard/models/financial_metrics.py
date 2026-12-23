from dataclasses import dataclass
@dataclass(frozen=True)
class FinancialMetric:
    ticker:str
    fiscal_period:str
    metric:str
    value:str
    unit:str=""
    accounting_basis:str=""
    data_as_of:str=""
    source_url:str=""
