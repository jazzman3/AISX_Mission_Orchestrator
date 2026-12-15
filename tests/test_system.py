import hashlib,json,time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import Settings,Principal
from app.store import Store
from app.mcp_client import retrieve
from app.workflow import run

@pytest.fixture
def client(monkeypatch,tmp_path):
    users={n:{'role':r,'token_sha256':hashlib.sha256(n.encode()).hexdigest()} for n,r in [('alice','analyst'),('bob','reviewer'),('eve','analyst')]}
    monkeypatch.setenv('USERS_JSON',json.dumps(users));monkeypatch.setenv('DB_PATH',str(tmp_path/'jobs.db'));monkeypatch.setenv('SOURCE_DIR',str(Path('sources').resolve()));monkeypatch.setenv('MODEL_MODE','extractive')
    with TestClient(app) as c: yield c

def h(n='alice'): return {'Authorization':'Bearer '+n}
def submit(c,q='service availability maintenance',review=False,who='alice'):
    r=c.post('/v1/jobs',headers=h(who),json={'query':q,'require_review':review});assert r.status_code==202; return r.json()['id']
def wait(c,j,who='alice'):
    for _ in range(100):
        r=c.get('/v1/jobs/'+j,headers=h(who)); assert r.status_code==200; d=r.json()
        if d['status'] not in ('queued','running'): return d
        time.sleep(.05)
    pytest.fail('timeout')
def test_auth(client):
    assert client.get('/v1/jobs').status_code==401
    assert client.get('/v1/jobs',headers=h('bad')).status_code==401
    assert client.get('/health/ready').status_code==200
    assert client.get('/').status_code==200

def test_grounded(client):
    j=submit(client); d=wait(client,j); assert d['status']=='completed'; assert d['result']['citations']; assert {x['source'] for x in d['result']['citations']}=={'operations','policies'}
    for x in d['result']['citations']: assert x['excerpt'] in d['result']['answer']
    assert 'completed' in [x['event'] for x in client.get('/v1/jobs/'+j+'/audit',headers=h()).json()]

def test_abstain(client): assert wait(client,submit(client,'zzzzqqqq'))['status']=='abstained'
def test_acl(client):
    assert wait(client,submit(client,'restricted audit'))['status']=='abstained'
    d=wait(client,submit(client,'restricted audit',who='bob'),'bob');assert d['result']['citations'][0]['id']=='OPS-003'
def test_isolation(client):
    j=submit(client); assert client.get('/v1/jobs/'+j,headers=h('eve')).status_code==404;assert client.get('/v1/jobs/'+j+'/audit',headers=h('eve')).status_code==404

def test_review(client):
    j=submit(client,review=True);assert wait(client,j)['status']=='awaiting_review'
    assert client.post('/v1/jobs/'+j+'/review',headers=h(),json={'approve':True}).status_code==403
    assert client.post('/v1/jobs/'+j+'/review',headers=h('bob'),json={'approve':True}).status_code==200
    assert wait(client,j)['status']=='approved'
    assert client.post('/v1/jobs/'+j+'/review',headers=h('bob'),json={'approve':False}).status_code==409

def test_self_review(client):
    j=submit(client,review=True,who='bob');assert wait(client,j,'bob')['status']=='awaiting_review';assert client.post('/v1/jobs/'+j+'/review',headers=h('bob'),json={'approve':True}).status_code==409

def test_reject(client):
    j=submit(client,review=True);wait(client,j);assert client.post('/v1/jobs/'+j+'/review',headers=h('bob'),json={'approve':False}).status_code==200;assert wait(client,j)['status']=='rejected'
def test_metrics(client):
    assert client.get('/metrics',headers=h()).status_code==403; assert client.get('/metrics',headers=h('bob')).status_code==200

def test_input(client): assert client.post('/v1/jobs',headers=h(),json={'query':'x'*2001}).status_code==422

def test_mcp_acl():
    assert retrieve(Path('sources').resolve(),'analyst','operations','restricted audit')==[]
    assert retrieve(Path('sources').resolve(),'reviewer','operations','restricted audit')[0]['id']=='OPS-003'
    with pytest.raises(Exception): retrieve(Path('sources').resolve(),'reviewer','../secret','audit')
def test_recovery(tmp_path):
    s=Store(tmp_path/'db');j=s.create(Principal('alice','analyst'),'query',False);assert s.claim()['id']==j;s.recover();assert s.claim()['id']==j

def test_source_failure(client,monkeypatch):
    app.state.settings.sources=Path('/nonexistent'); assert wait(client,submit(client))['status']=='failed'

def test_model_plan_and_selection(monkeypatch):
    from types import SimpleNamespace
    from app import workflow
    responses=iter(['["operations"]','["OPS-001"]'])
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'choices':[{'message':{'content':next(responses)}}]}
    class Client:
        def __init__(self,**kwargs): pass
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def post(self,*args,**kwargs): return Response()
    monkeypatch.setattr(workflow.httpx,'Client',Client)
    settings=SimpleNamespace(mode='remote',engine='native',sources=Path('sources').resolve(),model_url='https://example.invalid',model_name='mock',model_key='mock')
    status,result=run({'role':'analyst','query':'service availability','publish':False},settings)
    assert status=='completed'; assert [x['id'] for x in result['citations']]==['OPS-001']

def test_model_injection_plan(monkeypatch):
    from types import SimpleNamespace
    from app import workflow
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'choices':[{'message':{'content':'["../secret"]'}}]}
    class Client:
        def __init__(self,**kwargs): pass
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def post(self,*args,**kwargs): return Response()
    monkeypatch.setattr(workflow.httpx,'Client',Client)
    settings=SimpleNamespace(mode='remote',engine='native',sources=Path('sources').resolve(),model_url='https://example.invalid',model_name='mock',model_key='mock')
    with pytest.raises(ValueError,match='Invalid source plan'): run({'role':'analyst','query':'service availability','publish':False},settings)

def test_langgraph_optional():
    pytest.importorskip('langgraph.graph')
    from types import SimpleNamespace
    s=SimpleNamespace(mode='extractive',engine='langgraph',sources=Path('sources').resolve())
    status,result=run({'role':'analyst','query':'service availability','publish':False},s)
    assert status=='completed' and result['citations']
