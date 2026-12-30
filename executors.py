"""Built-in executor commands and discovery. Arguments are passed without a shell."""
from pathlib import Path
import shutil

def codex_path():
    exe=shutil.which('codex.exe')
    if exe:return exe
    shim=shutil.which('codex.cmd')
    if shim:
        root=Path(shim).parent/'node_modules/@openai'
        for pkg in ('codex/node_modules/@openai/codex-win32-x64','codex-win32-x64','codex'):
            p=root/pkg/'vendor/x86_64-pc-windows-msvc/codex/codex.exe'
            if p.is_file():return str(p)
    return None

def codex_command(_base):
    exe=codex_path()
    if not exe:raise FileNotFoundError('codex.exe')
    return [exe,'exec','--ignore-user-config','-c','windows.sandbox=mxc','--sandbox','workspace-write','--skip-git-repo-check','--ephemeral','--no-subagents','--web-search','live','--json','-']
def deepseek_command(base):
    dsh=shutil.which('dsh.cmd')
    if not dsh: raise FileNotFoundError('dsh.cmd')
    p=Path(dsh).parent
    return [str(p/'node.exe') if (p/'node.exe').is_file() else (shutil.which('node.exe') or 'node.exe'),str(p/'node_modules/@deepseek-ai/dsh/lib/bin.js'),'--profile','headless','--patch',str(base/'harness.yml'),'--permission-mode','workspace-write','--approval-policy','ask','--json','-']


def deepseek_ready():
    dsh=shutil.which('dsh.cmd')
    return bool(dsh and (Path(dsh).parent/'node_modules/@deepseek-ai/dsh/lib/bin.js').is_file()
        and (shutil.which('node.exe') or Path(dsh).with_name('node.exe').is_file()))


EXECUTORS = {
    'codex': (codex_command, lambda: bool(codex_path())),
    'deepseek': (deepseek_command, deepseek_ready),
}

def command(name, base):
    return EXECUTORS[name][0](base)

def ready(name):
    return EXECUTORS[name][1]()
