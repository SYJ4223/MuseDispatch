"""Authenticated access to finished workspace artifacts."""
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
import os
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


def read(job, name, preview):
    if not FLAG.is_file():
        raise PermissionError('file sharing disabled')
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
