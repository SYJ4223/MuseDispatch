"""Pages shared by the desktop console. Remote monitor and MCP retain their own entry points."""
import time
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import StringVar, ttk
from tkinter.scrolledtext import ScrolledText

from client import BASE, LOCAL, tool


def open_script(name):
    interpreter = Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([str(interpreter), '-B', str(BASE / name)], cwd=BASE,
                     creationflags=subprocess.CREATE_NO_WINDOW)


class Pages:
    def __init__(self, notebook, selected):
        self.notebook = notebook
        self.selected = selected
        self.overview = ttk.Frame(notebook, padding=20)
        self.tasks = ttk.Frame(notebook)
        self.artifacts = ttk.Frame(notebook, padding=20)
        self.settings = ttk.Frame(notebook, padding=20)
        for name, frame in [('总览', self.overview), ('任务与项目', self.tasks),
                            ('成果与日志', self.artifacts), ('连接与设置', self.settings)]:
            notebook.add(frame, text=name)

        self.counts = StringVar(value='正在读取任务库…')
        self.service = StringVar(value='尚未检查服务')
        ttk.Label(self.overview, text='MuseDispatch', style='Hero.TLabel').pack(anchor='w')
        ttk.Label(self.overview, textvariable=self.counts).pack(anchor='w', pady=(4, 18))
        ttk.Label(self.overview, textvariable=self.service, wraplength=760, justify='left').pack(anchor='w')
        self.check = ttk.Button(self.overview, text='刷新服务状态', command=self.health)
        self.check.pack(anchor='w', pady=12)
        ttk.Button(self.overview, text='进入任务中心', command=lambda: notebook.select(self.tasks)).pack(anchor='w')

        self.details_title = StringVar(value='在任务页选中一条任务，再查看成果与日志。')
        ttk.Label(self.artifacts, textvariable=self.details_title, wraplength=760).pack(anchor='w')
        self.details = ScrolledText(self.artifacts, wrap='word', padx=12, pady=12, state='disabled')
        self.details.pack(expand=True, fill='both', pady=(10, 0))
        self.load_button = ttk.Button(self.artifacts, text='刷新选中任务', command=self.load_artifacts)
        self.load_button.pack(anchor='w', pady=8)
        actions=ttk.Frame(self.artifacts)
        actions.pack(fill='x')
        self.choice=ttk.Combobox(actions,state='readonly',width=28)
        self.choice.pack(side='left')
        self.shown=None
        for label,op in [('授权 30 分钟','grant'),('复制私网链接','copy'),('撤销本单','revoke')]:
            ttk.Button(actions,text=label,command=lambda op=op:self.delivery(op)).pack(side='left',padx=3)

        for title, description, action in [
            ('连接助手', '配置执行器、模型、私网连接和 Muse 提示词。', lambda: open_script('wizard.py')),
            ('无人值守', '查看登录自启、服务恢复和接电防休眠。', lambda: open_script('unattended.py')),
            ('本机授权', '在本机检查待批准的插件和桌面操作。', lambda: open_script('panel.py')),
            ('首次配置', '重新打开逐屏向导。', lambda: open_script('first_run.py')),
            ('浏览器监控', '打开只读任务页，用查看码解锁。', lambda: os.startfile(LOCAL[:-3]+'monitor')),
        ]:
            row = ttk.Frame(self.settings)
            row.pack(fill='x', pady=5)
            ttk.Button(row, text=title, width=15, command=action).pack(side='left')
            ttk.Label(row, text=description, wraplength=620).pack(side='left', padx=12)

        ttk.Button(self.settings,text='安装、更新与迁移',command=lambda:open_maintenance(self.notebook.winfo_toplevel())).pack(anchor='w',pady=5)
        from tkinter import BooleanVar
        flag=BASE/'artifact-sharing.enabled'
        self.sharing=BooleanVar(value=flag.is_file())
        def share():
            if self.sharing.get():
                from tkinter import messagebox
                if not messagebox.askyesno('启用成果分享','持有监控查看码的人将能预览或下载已结束任务的允许文件。确认开启？',parent=self.notebook):
                    self.sharing.set(False)
                    return
                flag.touch()
            else:
                flag.unlink(missing_ok=True)
        ttk.Checkbutton(self.settings,text='全局分享所有任务的允许文件（单文件授权请到成果与日志）',variable=self.sharing,command=share).pack(anchor='w',pady=5)
        notebook.bind('<<NotebookTabChanged>>', self.changed)

    def changed(self, event):
        if self.notebook.select() == str(self.artifacts) and not self.load_button.instate(['disabled']):
            self.load_artifacts()

    def run(self, button, query, complete):
        button.state(['disabled'])
        result = queue.SimpleQueue()

        def worker():
            try:
                result.put((True, query()))
            except Exception:
                result.put((False, None))

        def poll():
            try:
                ok, value = result.get_nowait()
            except queue.Empty:
                self.notebook.after(100, poll)
                return
            button.state(['!disabled'])
            complete(ok, value)

        threading.Thread(target=worker, daemon=True).start()
        self.notebook.after(100, poll)

    def health(self):
        self.service.set('正在检查本机服务…')

        def show(ok, value):
            if not ok:
                self.service.set('暂时无法读取服务。请到「连接与设置」打开连接助手。')
                return
            health, agents = value
            lines = [f"后台服务 {health['version']} · 已连接"]
            for agent, label in (('codex', 'Codex'), ('deepseek', 'DeepSeek Harness')):
                state = '停用' if agent not in health['enabled'] else '已检测到命令' if agents[agent]['cli_found'] else '缺少命令'
                lines.append(f"{label} · {state}")
            unattended = health['unattended']
            guard = '运行中' if unattended['watching'] else '未运行'
            lines.append(f'无人值守守护 · {guard}')
            self.service.set('\n'.join(lines))

        self.run(self.check, lambda: (tool('health'), tool('capabilities')), show)

    def delivery(self,op):
        from tkinter import messagebox
        import remote_artifacts as files
        from settings import REMOTE
        job=self.selected()
        if not job or job!=self.shown:
            messagebox.showinfo('文件授权','请先刷新选中任务',parent=self.notebook)
            return
        name=self.choice.get()
        try:
            if op=='revoke':
                files.revoke(job)
                if files.FLAG.is_file():messagebox.showwarning('全局分享仍开启','请在连接与设置关闭全局分享。',parent=self.notebook)
            elif op=='grant':
                if files.FLAG.is_file():raise ValueError('请先在连接与设置关闭全局分享')
                if not name:raise ValueError('请先选择文件')
                if not messagebox.askyesno('单文件授权',f'{job} / {name}\n允许持有监控查看码的人读取此文件 30 分钟？将替换本任务原有授权。',parent=self.notebook):return
                files.grant(job,name)
            else:
                if not REMOTE:raise ValueError('尚未配置私网')
                item=next((f for f in tool('artifacts',job_id=job)['files'] if f['name']==name and f.get('delivery_url')),None)
                if not item:raise ValueError('请先授权此文件')
                self.notebook.clipboard_clear()
                self.notebook.clipboard_append(item['delivery_url'])
                messagebox.showinfo('已复制','链接不含查看码，仅在私网使用。',parent=self.notebook)
                return
            self.load_artifacts()
        except Exception as exc:
            messagebox.showerror('文件授权未完成',str(exc),parent=self.notebook)

    def load_artifacts(self):
        self.shown=None
        self.choice.set('')
        self.choice.configure(values=())
        job = self.selected()
        if not job:
            self.details_title.set('在任务页选中一条任务，再查看成果与日志。')
            self.render('')
            return
        self.details_title.set('正在读取 ' + job)
        self.render('')

        def show(ok, value):
            if self.selected() != job:
                self.details_title.set('选中任务已变化，点击刷新查看。')
                return
            self.details_title.set('任务 ' + job)
            if not ok:
                self.render('无法读取成果或日志，请检查本机服务后重试。')
                return
            progress = value['进度']
            files = value['文件']
            lines = [f"状态  {progress['phase']}", '']
            self.shown=job
            self.choice.configure(values=[f['name'] for f in files['files']])
            if files['files']:self.choice.current(0)
            for item in files['files']:
                if item.get('shared_until'):
                    self.choice.set(item['name'])
                    lines.append('授权至 '+time.strftime('%m-%d %H:%M:%S',time.localtime(item['shared_until']))+' · '+item['name'])
            lines.append('交付文件')
            lines.extend(f"{item['name']}  ·  {item['size']:,} 字节" for item in files['files'])
            if not files['files']:
                lines.append('暂无文件')
            if files['truncated']:
                lines.append('仅列出前 100 个文件。')
            lines.extend(['', '活动记录'])
            lines.extend(time.strftime('%H:%M:%S', time.localtime(item['at'])) + '  ' + item['event']
                         for item in value['日志']['events'])
            self.render('\n'.join(lines))

        self.run(self.load_button, lambda: {
            '文件': tool('artifacts', job_id=job), '进度': tool('task_progress', job_id=job),
            '日志': tool('task_logs', job_id=job),
        }, show)

    def render(self, value):
        self.details.config(state='normal')
        self.details.delete('1.0', 'end')
        self.details.insert('1.0', value)
        self.details.config(state='disabled')


def open_maintenance(root):
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    import maintenance as m
    dialog=tk.Toplevel(root)
    dialog.title('安装、更新与迁移')
    frame=ttk.Frame(dialog,padding=20)
    frame.pack(fill='both',expand=True)
    status=tk.StringVar(value='组件安装后，重新打开助手以刷新环境。')
    ttk.Label(frame,textvariable=status,wraplength=540).pack(anchor='w',pady=8)
    def action(label, work, success):
        button=ttk.Button(frame,text=label)
        button.pack(fill='x',pady=4)
        def run():
            status.set('正在处理，请稍候…')
            def query():
                try:
                    return True,work()
                except (ValueError,OSError) as error:
                    return False,str(error)[:230]
                except Exception as error:
                    return False,type(error).__name__
            def done(ok,value):
                if not dialog.winfo_exists():
                    return
                if ok and value[0]:
                    success(value[1])
                else:
                    status.set('操作未完成 · '+(value[1] if ok else '请检查网络和本机环境'))
            button.state(['disabled'])
            result=queue.SimpleQueue()
            def poll():
                try:value=result.get_nowait()
                except queue.Empty:
                    dialog.after(100,poll)
                    return
                button.state(['!disabled'])
                done(True,value)
            threading.Thread(target=lambda:result.put(query()),daemon=True).start()
            dialog.after(100,poll)
        button.configure(command=run)
        return button
    for name in m.COMMANDS:
        component=action('安装 '+name,lambda name=name:m.install_component(name),
                         lambda _,name=name:status.set(name+' 的安装程序已执行，请重新打开助手并登录。'))
        invoke=component.cget('command')
        component.configure(command=lambda name=name,cmd=invoke: dialog.tk.call(cmd) if messagebox.askyesno(
            '安装组件','通过 Windows 程序包管理器或 npm 安装 '+name+'？',parent=dialog) else None)
    def after_info(info):
        if not info:
            status.set('没有比当前构建更新的正式版。')
            return
        status.set('发现正式版 '+info[0]+'。可下载并校验安装包。')
        action('下载、校验并打开新版',lambda:m.prepare_update(info),lambda p:os.startfile(p))
    action('检查 GitHub 新版本',m.update_info,after_info)
    def migrate():
        old=filedialog.askdirectory(title='选择旧版安装目录',parent=dialog)
        if not old:return
        work=filedialog.askdirectory(title='选择旧版工作区（默认是旧版安装目录下的 workspaces）',
                                     initialdir=Path(old)/'workspaces',parent=dialog)
        if not work:return
        action('确认导入旧版任务和配置',lambda:m.import_previous(old,work),
               lambda _:status.set('导入完成。可关闭此窗口，再运行首次配置。')).invoke()
    ttk.Button(frame,text='导入旧版数据',command=migrate).pack(fill='x',pady=4)
