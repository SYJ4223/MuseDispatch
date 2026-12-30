"""Local installation, version checks and offline data migration."""
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import urllib.request
from contextlib import contextmanager, closing

from settings import BASE, ROOT
import backup

LATEST = 'https://api.github.com/repos/SYJ4223/MuseDispatch/releases/latest'
VERSION = (6, 1, 0)


def download(url, size):
    request = urllib.request.Request(url, headers={'User-Agent':'MuseDispatch-Update'})
    with urllib.request.urlopen(request, timeout=20) as response:
        if not re.fullmatch(r'https://(?:api\.github\.com|raw\.githubusercontent\.com|release-assets\.githubusercontent\.com|github\.com)/.+',response.geturl()):
            raise ValueError('下载地址离开了 GitHub')
        data = response.read(size+1)
    if len(data)>size:
        raise ValueError('下载文件超出大小限制')
    return data


def update_info():
    data = json.loads(download(LATEST,512*1024))
    match = re.fullmatch(r'v(\d+)\.(\d+)\.(\d+)',data['tag_name'])
    if not match or data.get('draft') or data.get('prerelease'):
        raise ValueError('未找到正式版')
    version = tuple(map(int,match.groups()))
    if version <= VERSION:
        return None
    ver = '.'.join(match.groups())
    exe = f'MuseDispatch-{ver}-Setup.exe'
    urls = {item['name']:item['browser_download_url'] for item in data.get('assets',[])}
    body = data.get('body') or ''
    for name in (exe,'SHA256SUMS.txt'):
        escaped = re.escape(name)
        candidate = urls.get(name,'')
        pattern = rf'https://(?:github\.com/SYJ4223/MuseDispatch/releases/download/v{re.escape(ver)}|raw\.githubusercontent\.com/SYJ4223/MuseDispatch/[a-f0-9]{{40}})/{escaped}'
        if not re.fullmatch(pattern,candidate):
            candidate = (re.search(pattern+r'(?=[)\s]|$)',body) or [''])[0]
        if not candidate:
            raise ValueError('缺少官方安装包或校验文件')
        urls[name] = candidate
    return ver,exe,urls


def prepare_update(info):
    version,name,urls = info
    checksums=download(urls['SHA256SUMS.txt'],64*1024).decode('utf-8-sig')
    expected=re.search(r'^([a-fA-F0-9]{64})\s+\*?'+re.escape(name)+r'\s*$',checksums,re.M)
    data=download(urls[name],64*1024**2)
    if not expected or hashlib.sha256(data).hexdigest()!=expected[1].lower() or not data.startswith(b'MZ'):
        raise ValueError('安装包校验失败')
    directory=Path(tempfile.mkdtemp(prefix='MuseDispatch-Update-'))
    path=directory/name
    path.write_bytes(data)
    return path


@contextmanager
def idle_installation(root):
    lock=root/'server.lock'
    if lock.exists() and (lock.resolve()!=lock or lock.is_junction()):
        raise ValueError('不支持链接形式的安装目录')
    with lock.open('a+b') as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as error:
            raise ValueError('请停止旧版和新版调度服务，再导入。若已开启无人值守，先暂停守护。') from error
        yield


def import_previous(old, workspace):
    old=Path(old).resolve(strict=True)
    workspace=Path(workspace).resolve(strict=True)
    if old==BASE or old.is_relative_to(BASE) or BASE.is_relative_to(old):
        raise ValueError('请选择独立的旧版安装目录')
    if workspace==ROOT or workspace.is_relative_to(BASE) or BASE.is_relative_to(workspace):
        raise ValueError('请选择旧版自己的工作区目录')
    if not (old/'queue.sqlite').is_file() or not workspace.is_dir():
        raise ValueError('未找到旧版任务库或工作区')
    from wizard import local_port
    port=local_port()
    # The new installation must remain empty until all data passes validation.
    with idle_installation(old),idle_installation(BASE),tempfile.TemporaryDirectory(dir=BASE) as tmp:
        stage=Path(tmp)
        files={'queue.sqlite','workspaces','preferences.json','provider.dpapi','space-name.txt','enabled-skills.txt'}
        if any((BASE/name).exists() for name in files):
            raise ValueError('新安装已有数据，请选择尚未启动和配置过的新目录')
        with closing(sqlite3.connect((old/'queue.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute("select 1 from sqlite_master where name='plans'").fetchone() and db.execute(
                    "select 1 from plans where stage='running'").fetchone():
                raise ValueError('旧版仍有执行计划，请先完成或取消')
        backup.copy_data(old/'queue.sqlite',workspace,stage/'queue.sqlite',stage/'workspaces')
        for name in files-{'queue.sqlite','workspaces'}:
            path=old/name
            if path.is_file():
                if path.resolve()!=path or path.is_junction() or path.stat().st_nlink!=1:
                    raise ValueError('旧版配置文件包含链接')
                shutil.copy2(path,stage/name)
        if not (BASE/'port.txt').exists():(stage/'port.txt').write_text(str(port),'ascii')
        moved=[]
        try:
            for item in stage.iterdir():
                dest=ROOT if item.name=='workspaces' else BASE/item.name
                item.rename(dest)
                moved.append(dest)
        except OSError:
            for item in reversed(moved):
                item.rename(stage/item.name)
            raise


COMMANDS = {
    'Tailscale': ['winget.exe','install','--id','Tailscale.Tailscale','--exact','--source','winget','--accept-package-agreements','--accept-source-agreements'],
    'Node.js': ['winget.exe','install','--id','OpenJS.NodeJS.LTS','--exact','--source','winget','--accept-package-agreements','--accept-source-agreements'],
    'Codex': ['npm.cmd','install','-g','@openai/codex'],
    'DeepSeek Harness': ['npm.cmd','install','-g','@deepseek-ai/dsh'],
}


def install_component(name):
    args=COMMANDS[name]
    tool=shutil.which(args[0])
    if not tool:
        raise ValueError('找不到 '+args[0]+'，请安装所需组件并重新打开助手')
    result=subprocess.run([tool,*args[1:]],cwd=BASE,timeout=900)
    if result.returncode:
        raise ValueError('安装命令退出码 '+str(result.returncode))
