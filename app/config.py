import os, json, hashlib, secrets
from pathlib import Path
from dataclasses import dataclass

@dataclass(frozen=True)
class Principal:
    name: str
    role: str

class Settings:
    def __init__(self):
        self.db = Path(os.environ.get('DB_PATH', 'state/jobs.sqlite'))
        self.sources = Path(os.environ.get('SOURCE_DIR', 'sources')).resolve()
        self.mode = os.environ.get('MODEL_MODE', 'extractive')
        self.engine = os.environ.get('WORKFLOW_ENGINE', 'native')
        if self.engine not in ('native','langgraph'): raise ValueError('Invalid WORKFLOW_ENGINE')
        if self.engine == 'langgraph':
            import langgraph.graph
        self.model_url = os.environ.get('MODEL_URL', '')
        self.model_name = os.environ.get('MODEL_NAME', '')
        self.model_key = os.environ.get('MODEL_KEY', '')
        if self.mode not in ('extractive','remote'): raise ValueError('Invalid MODEL_MODE')
        if self.mode == 'remote' and (not self.model_url.startswith('https://') or not self.model_name or not self.model_key):
            raise ValueError('Remote model requires approved HTTPS URL, name and key')
        raw = json.loads(os.environ.get('USERS_JSON', '{}'))
        self.users = []
        for name, item in raw.items():
            if not name or item['role'] not in ('analyst','reviewer') or len(item['token_sha256']) != 64:
                raise ValueError('Invalid user configuration')
            self.users.append((Principal(name,item['role']),item['token_sha256']))
        if not self.users or len({h for _,h in self.users}) != len(self.users): raise ValueError('Configure unique USERS_JSON credentials')
    def authenticate(self, token):
        digest = hashlib.sha256(token.encode()).hexdigest()
        for principal, expected in self.users:
            if secrets.compare_digest(digest, expected): return principal
        return None
