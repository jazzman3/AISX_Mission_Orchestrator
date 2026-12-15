import hashlib,json,secrets,os
from pathlib import Path
p=Path('.env')
if p.exists(): raise SystemExit('.env already exists; refusing overwrite')
users={}
for name,role in [('alice','analyst'),('bob','reviewer')]:
    token=secrets.token_urlsafe(32); users[name]={'role':role,'token_sha256':hashlib.sha256(token.encode()).hexdigest()}; print(f'{name} token: {token}')
fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'w') as f: f.write('USERS_JSON=\''+json.dumps(users,separators=(',',':'))+'\'\nMODEL_MODE=extractive\n')
