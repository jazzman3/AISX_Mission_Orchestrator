"""Minimal legacy MCP 2025-03-26 stdio tools server; local trusted host only."""
import sys, json, os
from pathlib import Path
from app.retrieval import search
VERSION='2025-03-26'
TOOL={'name':'search_records','description':'Read authorized synthetic records','inputSchema':{'type':'object','properties':{'source':{'type':'string','enum':['operations','policies']},'query':{'type':'string','maxLength':2000}},'required':['source','query'],'additionalProperties':False}}
def serve():
    ready=False; initialized=False
    for line in sys.stdin:
        req={}
        try:
            req=json.loads(line); method=req['method']; params=req.get('params',{})
            if method=='notifications/initialized':
                initialized=ready; continue
            if 'id' not in req: continue
            if req.get('jsonrpc')!='2.0': raise ValueError('Invalid request')
            if method=='initialize':
                ready=True; result={'protocolVersion':VERSION,'capabilities':{'tools':{}},'serverInfo':{'name':'aisx-source','version':'1.0.0'}}
            elif not initialized: raise ValueError('Not initialized')
            elif method=='ping': result={}
            elif method=='tools/list': result={'tools':[TOOL]}
            elif method=='tools/call':
                args=params['arguments']
                if params['name']!='search_records' or set(args)!= {'source','query'} or not isinstance(args['query'],str) or not 1<=len(args['query'])<=2000: raise ValueError('Invalid tool input')
                rows=search(Path(os.environ['SOURCE_DIR']),args['source'],args['query'],os.environ['DELEGATED_ROLE'])
                result={'content':[{'type':'text','text':json.dumps(rows)}],'isError':False}
            else:
                print(json.dumps({'jsonrpc':'2.0','id':req['id'],'error':{'code':-32601,'message':'Method not found'}}),flush=True); continue
            out={'jsonrpc':'2.0','id':req['id'],'result':result}
        except Exception:
            out={'jsonrpc':'2.0','id':req.get('id') if isinstance(req,dict) else None,'error':{'code':-32602,'message':'Request rejected'}}
        print(json.dumps(out),flush=True)
if __name__=='__main__': serve()
