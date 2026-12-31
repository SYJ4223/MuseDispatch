"""Authenticated access to finished workspace artifacts."""
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
import os, hashlib, time, sqlite3
from urllib.parse import urlencode
import subprocess
import sys

import engine
import v3
import win32con
import win32file

LIMIT = 16 * 1024 * 1024
IMAGE = {'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp'}
DOCUMENT = {'.pdf','.docx','.xlsx','.pptx'}
TEXT = {'.txt','.md','.csv','.json','.html','.htm','.css','.js','.py'}
FLAG = engine.BASE / 'artifact-sharing.enabled'


# Local approval database is deliberately excluded from workspace migration.
GRANTS = engine.BASE/'delivery.sqlite'

def grants():
    db=sqlite3.connect(GRANTS,timeout=3,isolation_level=None)
    db.execute("create table if not exists delivery(job text primary key,name text,digest text,expires integer)")
    return db

def grant(job,name):
    _,data=load(job,name)
    until=int(time.time())+1800
    with closing(grants()) as db:
        db.execute("insert or replace into delivery values(?,?,?,?)",(job,name,hashlib.sha256(data).hexdigest(),until))
    return until

def revoke(job):
    with closing(grants()) as db:
        db.execute("delete from delivery where job=?",(job,))

def current(job):
    if GRANTS.is_file():
        with closing(grants()) as db:
            return db.execute("select name,digest,expires from delivery where job=? and expires>?",(job,int(time.time()))).fetchone()

def describe(job,items):
    from settings import REMOTE, LOCAL
    row=current(job)
    for item in items['files']:
        if row and row[0]==item['name']:
            item.update(shared_until=row[2],delivery_url=(REMOTE or LOCAL)[:-3]+'monitor?'+urlencode(dict(delivery=job,name=row[0])))
    return items

def load(job,name):
    with closing(engine.db()) as db:
        root = v3.workspace(db, job)
    path = v3.checked(root, name)
    handle = win32file.CreateFile(str(path), win32con.GENERIC_READ, win32con.FILE_SHARE_READ,
                                  None, win32con.OPEN_EXISTING, 0x00200000, None)
    try:
        info = win32file.GetFileInformationByHandle(handle)
        final = win32file.GetFinalPathNameByHandle(handle, 0)
        if final.startswith('\\\\?\\'):
            final = final[4:]
        if Path(final) != path or info[0] & (0x400 | 0x10) or info[7] != 1:
            raise ValueError('unexpected file')
        size = (info[5] << 32) | info[6]
        if size > LIMIT:
            raise ValueError('file exceeds 16 MiB')
        data = win32file.ReadFile(handle, size)[1] if size else b''
    finally:
        handle.Close()
    return path,data

def read(job,name,preview):
    scoped=not FLAG.is_file()
    if scoped:
        row=current(job)
        if not row or name!=row[0]:raise PermissionError('not shared')
    path,data=load(job,name)
    if scoped and (current(job)!=row or hashlib.sha256(data).hexdigest()!=row[1]):
        raise PermissionError('expired, revoked or changed')
    if not preview:
        return data, 'application/octet-stream', "attachment; filename*=UTF-8''"+quote(path.name, safe='')
    ext = path.suffix.lower()
    if ext in IMAGE:
        return data, IMAGE[ext], ''
    if ext in TEXT:
        return data[:32768].decode('utf-8', 'replace').encode(), 'text/plain', ''
    if ext in DOCUMENT:
        env = {key: os.environ[key] for key in ('SystemRoot','TEMP','TMP','PATH') if key in os.environ}
        process = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(engine.BASE/'extract_local.py'), ext],
                                 input=data, capture_output=True, timeout=8, env=env,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        if process.returncode:
            raise ValueError('preview unavailable')
        return process.stdout[:16000].decode('utf-8','replace').encode(), 'text/plain', ''
    raise ValueError('preview unavailable')
