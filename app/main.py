import asyncio, logging, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.config import Settings
from app.store import Store
from app.workflow import run

log=logging.getLogger('aisx'); auth=HTTPBearer(auto_error=False)
async def worker(app):
    while not app.state.stopping:
        app.state.heartbeat=time.monotonic()
        job=await asyncio.to_thread(app.state.store.claim)
        if job:
            try:
                # Recheck account and role before execution; changes fail closed.
                if not any(p.name==job['owner'] and p.role==job['role'] for p,_ in app.state.settings.users): raise ValueError('Revoked principal')
                status,result=await asyncio.to_thread(run,job,app.state.settings)
            except Exception as exc:
                log.warning('workflow_failed id=%s type=%s',job['id'],type(exc).__name__)
                status,result='failed',{'answer':'Workflow failed safely. Contact operator.','citations':[]}
            await asyncio.to_thread(app.state.store.finish,job['id'],status,result)
        else: await asyncio.sleep(.2)

@asynccontextmanager
async def lifespan(app):
    app.state.settings=Settings(); app.state.store=Store(app.state.settings.db)
    # Single process only. Prevent another local worker from sharing the same DB.
    import fcntl
    lock=open(str(app.state.settings.db)+'.lock','a'); fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    app.state.store.recover(); app.state.heartbeat=time.monotonic(); app.state.stopping=False; task=asyncio.create_task(worker(app)); app.state.worker=task
    try: yield
    finally:
        app.state.stopping=True
        try: await task
        finally: lock.close()

app=FastAPI(title='AISX Mission Orchestrator',version='1.0.0',lifespan=lifespan,docs_url='/docs',redoc_url=None)
static=Path(__file__).parent/'static'; app.mount('/static',StaticFiles(directory=static),name='static')
@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'" if request.url.path!='/docs' else "frame-ancestors 'none'"})
    return response

def principal(request:Request,credentials:HTTPAuthorizationCredentials|None=Depends(auth)):
    p=request.app.state.settings.authenticate(credentials.credentials) if credentials else None
    if not p: raise HTTPException(401,'Unauthorized',headers={'WWW-Authenticate':'Bearer'})
    return p
class Query(BaseModel):
    query:str=Field(min_length=3,max_length=2000)
    require_review:bool=False
class Review(BaseModel):
    approve:bool
@app.get('/',include_in_schema=False)
def home(): return FileResponse(static/'index.html')
@app.get('/health/live')
def live(): return {'status':'alive'}
@app.get('/health/ready')
def ready(request:Request):
    if request.app.state.worker.done() or time.monotonic()-request.app.state.heartbeat>90: raise HTTPException(503,'Worker unavailable')
    return {'status':'ready'}
@app.post('/v1/jobs',status_code=202)
def submit(body:Query,request:Request,p=Depends(principal)):
    try: return {'id':request.app.state.store.create(p,body.query,body.require_review),'status':'queued'}
    except OverflowError: raise HTTPException(429,'Outstanding job limit')
@app.get('/v1/jobs')
def jobs(request:Request,p=Depends(principal)): return request.app.state.store.list(p)
@app.get('/v1/jobs/{job_id}')
def job(job_id:str,request:Request,p=Depends(principal)):
    row=request.app.state.store.read(p,job_id)
    if row is None: raise HTTPException(404,'Job not found')
    return row
@app.get('/v1/jobs/{job_id}/audit')
def audit(job_id:str,request:Request,p=Depends(principal)):
    row=request.app.state.store.trace(p,job_id)
    if row is None: raise HTTPException(404,'Job not found')
    return row
@app.post('/v1/jobs/{job_id}/review')
def review(job_id:str,body:Review,request:Request,p=Depends(principal)):
    if p.role!='reviewer': raise HTTPException(403,'Reviewer required')
    if not request.app.state.store.review(p,job_id,body.approve): raise HTTPException(409,'Review not permitted')
    return {'status':'approved' if body.approve else 'rejected'}
@app.get('/metrics',response_class=PlainTextResponse)
def metrics(request:Request,p=Depends(principal)):
    if p.role!='reviewer': raise HTTPException(403,'Reviewer required')
    with request.app.state.store.connect() as c: rows=c.execute('SELECT status,count(*) AS n FROM jobs GROUP BY status').fetchall()
    return '# TYPE aisx_jobs gauge\n'+''.join(f'aisx_jobs{{status="{r["status"]}"}} {r["n"]}\n' for r in rows)
