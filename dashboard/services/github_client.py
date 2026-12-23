from __future__ import annotations
from urllib.parse import quote
import requests

class GitHubClient:
    def __init__(self,repository:str,branch:str,token:str|None,timeout:int=20):
        self.repository=repository; self.branch=branch; self.timeout=timeout
        self.session=requests.Session()
        self.session.headers.update({"Accept":"application/vnd.github+json"})
        if token: self.session.headers["Authorization"]=f"Bearer {token}"
    def _get(self,url:str)->requests.Response:
        response=self.session.get(url,timeout=self.timeout); response.raise_for_status(); return response
    def get_commit_sha(self)->str:
        url=f"https://api.github.com/repos/{self.repository}/commits/{quote(self.branch,safe='/')}"
        return self._get(url).json()["sha"]
    def get_tree(self,commit_sha:str)->list[dict]:
        payload=self._get(f"https://api.github.com/repos/{self.repository}/git/trees/{commit_sha}?recursive=1").json()
        if payload.get("truncated"): raise RuntimeError("GitHub returned a truncated repository tree.")
        return payload.get("tree",[])
    def get_text(self,path:str)->str:
        return self._get(f"https://raw.githubusercontent.com/{self.repository}/{self.branch}/{quote(path,safe='/')}").text
