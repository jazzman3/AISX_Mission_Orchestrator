import sqlite3, json, time, uuid
from contextlib import contextmanager

class Store:
    def __init__(self,path):
        self.path=path; path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript('''PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, role TEXT NOT NULL, query TEXT NOT NULL, status TEXT NOT NULL, result TEXT, created REAL NOT NULL, updated REAL NOT NULL, publish INTEGER NOT NULL, reviewer TEXT);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, actor TEXT NOT NULL, event TEXT NOT NULL, ts REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS queue_idx ON jobs(status,created);''')
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=10); c.row_factory=sqlite3.Row
        try:
            with c: yield c
        finally: c.close()
    def audit(self,c,job,actor,event): c.execute('INSERT INTO audit(job,actor,event,ts) VALUES(?,?,?,?)',(job,actor,event,time.time()))
    def create(self,p,query,publish):
        j=str(uuid.uuid4()); now=time.time()
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT count(*) FROM jobs WHERE owner=? AND status IN ('queued','running','awaiting_review')",(p.name,)).fetchone()[0]>=20: raise OverflowError('Queue limit')
            c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,NULL)',(j,p.name,p.role,query,'queued',None,now,now,int(publish)))
            self.audit(c,j,p.name,'submitted')
        return j
    def claim(self):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE'); row=c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
            if row:
                c.execute("UPDATE jobs SET status='running',updated=? WHERE id=?",(time.time(),row['id'])); self.audit(c,row['id'],'worker','claimed')
                return dict(row)
    def recover(self):
        with self.connect() as c:
            for row in c.execute("SELECT id FROM jobs WHERE status='running'").fetchall(): self.audit(c,row['id'],'worker','requeued_after_restart')
            c.execute("UPDATE jobs SET status='queued',updated=? WHERE status='running'",(time.time(),))
    def finish(self,j,status,result):
        with self.connect() as c:
            c.execute('UPDATE jobs SET status=?,result=?,updated=? WHERE id=? AND status=\'running\'',(status,json.dumps(result),time.time(),j)); self.audit(c,j,'worker',status)
    def read(self,p,j):
        with self.connect() as c:
            row=c.execute('SELECT * FROM jobs WHERE id=? AND ((owner=? AND role=?) OR ?=\'reviewer\')',(j,p.name,p.role,p.role)).fetchone()
            if not row: return None
            d=dict(row); d['result']=json.loads(d['result']) if d['result'] else None
            return d
    def list(self,p):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT id,owner,status,created,updated FROM jobs WHERE (owner=? AND role=?) OR ?=\'reviewer\' ORDER BY created DESC LIMIT 100',(p.name,p.role,p.role))]
    def review(self,p,j,approve):
        if p.role!='reviewer': return False
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT owner FROM jobs WHERE id=? AND status='awaiting_review'",(j,)).fetchone()
            if not row or row['owner']==p.name: return False
            status='approved' if approve else 'rejected'
            c.execute('UPDATE jobs SET status=?,reviewer=?,updated=? WHERE id=?',(status,p.name,time.time(),j)); self.audit(c,j,p.name,status); return True
    def trace(self,p,j):
        if self.read(p,j) is None: return None
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT seq,actor,event,ts FROM audit WHERE job=? ORDER BY seq',(j,))]
