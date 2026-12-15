import subprocess, sys, json, os

def retrieve(root, role, source, query):
    def msg(i,m,p=None): return {'jsonrpc':'2.0','id':i,'method':m,'params':p or {}}
    requests=[msg(1,'initialize',{'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'aisx','version':'1.0.0'}}),{'jsonrpc':'2.0','method':'notifications/initialized'},msg(2,'tools/list'),msg(3,'tools/call',{'name':'search_records','arguments':{'source':source,'query':query}})]
    # No parent credentials or model secrets are passed to the connector.
    env={k:os.environ[k] for k in ('PATH','SYSTEMROOT','WINDIR','LANG') if k in os.environ}
    env.update(SOURCE_DIR=str(root),DELEGATED_ROLE=role,PYTHONIOENCODING='utf-8')
    proc=subprocess.run([sys.executable,'-m','app.mcp_server'],input=''.join(json.dumps(x)+'\n' for x in requests),text=True,capture_output=True,timeout=10,check=True,env=env,encoding='utf-8')
    replies={x['id']:x for x in map(json.loads,proc.stdout.splitlines())}
    if replies[1]['result']['protocolVersion']!='2025-03-26' or not any(t['name']=='search_records' for t in replies[2]['result']['tools']): raise RuntimeError('MCP negotiation failed')
    result=replies[3]['result']
    if result.get('isError'): raise RuntimeError('MCP tool failed')
    return json.loads(result['content'][0]['text'])
