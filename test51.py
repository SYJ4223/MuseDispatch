import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

import first_run as f

root = tk.Tk()
root.withdraw()
with tempfile.TemporaryDirectory() as tmp, patch.object(f.preferences,'BASE',Path(tmp)):
    ui = f.FirstRun(root)
    ui.copy_agent()
    assert 'https://github.com/SYJ4223/MuseDispatch/releases/latest' in root.clipboard_get()
    ui.primary.invoke()
    ui.choice.set('仅 Codex')
    with patch.object(f.wizard,'owns_port',return_value=False), patch.object(f.preferences,'ready',return_value=True):
        ui.primary.invoke()
    assert f.preferences.load()['agents'] == ['codex']
    target='http://127.0.0.1:18799/mcp'
    host='test.example.ts.net'
    def wait():
        for _ in range(50):
            root.update()
            if ui.primary.instate(['!disabled']):
                break
            time.sleep(.015)
    with patch.object(f.wizard,'local_port',return_value=18799),patch.object(f.wizard,'device',return_value=host),patch.object(f.wizard,'tailscale',return_value={}):
        ui.primary.invoke()
        wait()
    assert ui.primary.cget('text')=='连接并自检'
    with patch.object(f.wizard,'connect') as conn:
        ui.primary.invoke()
        wait()
        assert conn.call_args.args[:2]==(18799,host)
    ui.primary.invoke()
    prompt=root.clipboard_get()
    assert 'https://test.example.ts.net/mcp' in prompt and 'codex' in prompt
    assert '空间链接' in prompt and 'token.txt' in prompt and '{mcp}' not in prompt
    ui.primary.invoke()
    ui.link.insert(0,'https://test.example.ts.net/mcp')
    with patch.object(f.os,'startfile') as open_url:
        ui.primary.invoke()
        open_url.assert_not_called()
        ui.link.delete(0,'end')
        ui.link.insert(0,'https://example.com/space/my-space')
        ui.primary.invoke()
        open_url.assert_called_once_with('https://example.com/space/my-space')
    ui.network()
    with patch.object(f.wizard,'device',side_effect=f.wizard.Problem('请先登录')):
        ui.primary.invoke()
        wait()
    assert ui.status.cget('text')=='请先登录'
    assert ui.primary.instate(['!disabled'])
root.destroy()
print('PASS navigation, copy, route choice, offline recovery and supplied space link')
