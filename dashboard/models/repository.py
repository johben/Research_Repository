from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
import pandas as pd

@dataclass
class RepositorySnapshot:
    tables: dict[str, pd.DataFrame]
    profiles: dict[str, dict[str, Any]]
    theses: dict[str, str]
    commit_sha: str
    loaded_at: datetime
    validation_issues: list[str] = field(default_factory=list)
    company_documents: dict[str, dict[str, Any]] = field(default_factory=dict)

    def table(self, path: str) -> pd.DataFrame:
        return self.tables.get(path, pd.DataFrame()).copy()
