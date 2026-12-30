import unittest.mock as mock,tempfile,time,json
from pathlib import Path
import unattended as u
from win32com.client.dynamic import Dispatch

with tempfile.TemporaryDirectory(dir=u.BASE) as temp:
    root=Path(temp)
    with mock.patch.multiple(u,BASE=root,MODE=root/'unattended.mode',STATE=root/'unattended.state'):
        assert not u.info()['enabled']
        u.MODE.write_text('ac')
        with mock.patch.object(u,'power',side_effect=['ac','battery','unknown']),mock.patch.object(u,'request',return_value=True) as req,mock.patch.object(u,'listener',side_effect=['online','conflict','missing']),mock.patch.object(u,'launch') as spawn:
            snaps=[]
            def tick(_):
                snaps.append(u.info())
                if len(snaps)==3:u.MODE.write_text('off')
            with mock.patch.object(time,'sleep',side_effect=tick):u.watch()
            assert [s['keep_awake'] for s in snaps]==[True,False,False]
            assert req.call_args_list==[mock.call(True),mock.call(False),mock.call(False)]
            assert spawn.call_count==1 and not u.STATE.exists()
        u.MODE.write_text('normal')
        u.STATE.write_text(json.dumps(dict(power='ac',awake=False,service='online')))
        with mock.patch.object(time,'time',return_value=u.STATE.stat().st_mtime+60):assert not u.info()['watching']
        link=u.shortcut(True,root)
        assert link.is_file() and u.shortcut(True,root)==link
        u.shortcut(False,root)
        assert not link.exists()
        assert Path(Dispatch('WScript.Shell').SpecialFolders('Startup')).is_dir()
print('PASS guard power switching, stale heartbeat, conflict handling and isolated shortcut lifecycle')