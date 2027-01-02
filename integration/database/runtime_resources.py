"""One recoverable heavy-inference slot per local profile, including child processes.
A lease only regulates performance: never grants a data/device permission.
"""
import sqlite3,time
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager,closing
from core.application.runtime_entities import stop,integer
NAMES={'chat','reason','classify','embedding','recording.transcribe','photo.ocr','speech.synthesize'}
def folder_for(db):
    p=next((str(r[2]) for r in db.execute('PRAGMA database_list') if r[1]=='main' and r[2]),None)
    return Path(p).parent if p else None
def connect(folder):
    c=sqlite3.connect(Path(folder)/'resource-slots.sqlite',timeout=2)
    c.execute('CREATE TABLE IF NOT EXISTS slot(id INTEGER PRIMARY KEY CHECK(id=1),owner TEXT NOT NULL,name TEXT NOT NULL,until REAL NOT NULL)')
    return c
def acquire(folder,name,seconds):
    if name not in NAMES:stop('invalid_resource')
    seconds=integer(seconds,1,700)
    if folder is None:return 'nonpersistent'
    with closing(connect(folder)) as c,c:
        c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM slot WHERE until<=?',(time.time(),))
        if c.execute('SELECT 1 FROM slot').fetchone():stop('resource_busy')
        token=str(uuid4());c.execute('INSERT INTO slot VALUES(1,?,?,?)',(token,name,time.time()+seconds));return token
def renew(folder,token,seconds):
    seconds=integer(seconds,1,700)
    if folder is None:return token=='nonpersistent'
    with closing(connect(folder)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        nowt=time.time();r=c.execute('UPDATE slot SET until=? WHERE owner=? AND until>?',(nowt+seconds,token,nowt))
        return r.rowcount==1
def release(folder,token):
    if folder is None:return
    with closing(connect(folder)) as c,c:c.execute('DELETE FROM slot WHERE owner=?',(token,))
def status(folder):
    if folder is None:return None
    with closing(connect(folder)) as c:
        r=c.execute('SELECT name,until FROM slot WHERE until>?',(time.time(),)).fetchone()
        return {'engine':r[0],'expiresEpoch':r[1]} if r else None
@contextmanager
def hold(db,name,seconds):
    f=folder_for(db);t=acquire(f,name,seconds)
    try:yield
    finally:release(f,t)
