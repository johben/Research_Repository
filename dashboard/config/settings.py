from __future__ import annotations
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    repository:str
    branch:str
    cache_ttl_seconds:int
    request_timeout_seconds:int
    github_token:str|None

def get_settings()->Settings:
    ttl=int(os.getenv("CACHE_TTL_SECONDS","300"))
    timeout=int(os.getenv("GITHUB_TIMEOUT_SECONDS","20"))
    if ttl<0 or timeout<=0: raise ValueError("Cache TTL must be non-negative and timeout must be positive.")
    return Settings(os.getenv("GITHUB_REPOSITORY","johben/Research_Repository"),os.getenv("GITHUB_BRANCH","main"),ttl,timeout,os.getenv("GITHUB_TOKEN") or None)
