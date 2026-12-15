"""Online SQLite backup; use an approved encrypted destination."""
import sqlite3,sys,os
from pathlib import Path
if len(sys.argv)!=3: raise SystemExit('usage: python scripts/backup.py SOURCE DESTINATION')
src,dst=map(Path,sys.argv[1:]); assert src.resolve()!=dst.resolve()
if not src.is_file(): raise SystemExit('Source missing')
fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
try:
    with sqlite3.connect(str(src)) as a, sqlite3.connect(str(dst)) as b:
        a.backup(b)
        if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Backup integrity failure')
except Exception:
    dst.unlink(missing_ok=True);raise
print('Backup integrity check passed')
