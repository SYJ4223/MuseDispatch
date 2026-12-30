"""Local, data-only export. Restore solely to an empty installation."""
import sqlite3,sys,shutil,os
from contextlib import closing
from pathlib import Path
from settings import BASE,ROOT

def copy_data(db,source,out,work):
    if out.exists() or work.exists():raise ValueError('Destination must be empty')
    if db.resolve()!=db or source.resolve()!=source:raise ValueError('Linked roots are not supported')
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
        if c.execute('pragma integrity_check').fetchone()[0]!='ok':raise ValueError('Database integrity')
        if c.execute("select 1 from jobs where finished is null").fetchone() or c.execute("select 1 from flows where stage in ('drafts','review','merge')").fetchone():raise ValueError('Wait for an idle queue')
        work.mkdir()
        for folder,dirs,files in os.walk(source,onerror=fail):
            parent=Path(folder)
            dest=work/parent.relative_to(source)
            for n in dirs+files:
                p=parent/n
                stat=p.lstat()
                if stat.st_file_attributes&1024 or (n in files and stat.st_nlink>1):raise ValueError('Linked content in workspace')
                if n in dirs:(dest/n).mkdir()
                else:shutil.copy2(p,dest/n)
        with closing(sqlite3.connect(out)) as target:
            c.backup(target)
            target.execute('delete from approvals')
            if target.execute("select 1 from sqlite_master where name='local_actions'").fetchone():target.execute('delete from local_actions')
            target.commit()

def fail(err):raise err
if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1] not in ('backup','restore'):sys.exit('backup.py backup|restore PATH')
    path=Path(sys.argv[2]).resolve()
    if path.is_relative_to(ROOT.resolve()) or path.is_relative_to(BASE):raise ValueError('Choose a separate private directory')
    if sys.argv[1]=='backup':
        path.mkdir()
        copy_data(BASE/'queue.sqlite',ROOT,path/'queue.sqlite',path/'workspaces')
    else:
        if (BASE/'server.lock').exists():raise ValueError('Restore before first startup')
        copy_data(path/'queue.sqlite',path/'workspaces',BASE/'queue.sqlite',ROOT)
    print('OK')
