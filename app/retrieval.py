"""Source-side authorization, lexical retrieval, no central corpus copy."""
import json, re, hashlib
from pathlib import Path

def terms(text):
    return set(re.findall(r'[a-z0-9]{3,}', text.lower())) - {'the','and','for','what','are','was','were','with','from','about','please','summarize','review','find','compare','give','show','report','reports','records','information'}

def search(root: Path, source: str, query: str, role: str, limit=4):
    if source not in ('operations','policies') or role not in ('analyst','reviewer'): raise ValueError('Denied source or role')
    path = root / (source + '.json')
    if path.stat().st_size > 2_000_000: raise ValueError('Source too large')
    rows = json.loads(path.read_text())
    q = terms(query)
    results = []
    for doc in rows:
        if role not in doc['roles']: continue
        text = doc['text'][:3000]
        score = len(q & terms(doc['title']+' '+text))
        if not score: continue
        results.append({'id':doc['id'],'source':source,'title':doc['title'][:200], 'excerpt':text,'score':score,'sha256':hashlib.sha256(text.encode()).hexdigest()})
    return sorted(results,key=lambda x:(-x['score'],x['id']))[:limit]
