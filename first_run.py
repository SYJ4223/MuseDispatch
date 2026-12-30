"""First-run walkthrough. Network and service operations reuse the connection assistant."""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk
from urllib.parse import urlsplit

import preferences
import wizard


TAILSCALE = 'https://tailscale.com/download/windows'
EXECUTORS = {'codex': 'Codex', 'deepseek': 'DeepSeek Harness'}


def space_url(value):
    try:
        url = urlsplit(value.strip())
        if url.scheme == 'https' and url.hostname and not url.username and not url.password and url.path.rstrip('/') != '/mcp':
            if not any(ch.isspace() for ch in value.strip()):
                return value.strip()
    except ValueError:
        pass
    return ''


class FirstRun:
    def __init__(self, root):
        self.root = root
        root.title('MuseDispatch · 首次配置')
        root.option_add('*Font', ('Microsoft YaHei UI', 11))
        root.minsize(650, 390)
        self.body = ttk.Frame(root, padding=26)
        self.body.pack(fill='both', expand=True)
        self.host = ''
        self.configured = preferences.load()['agents']
        self.welcome()

    def screen(self, title, detail, action, callback, back=None, extra=None):
        self.root.protocol('WM_DELETE_WINDOW', self.root.destroy)
        for child in self.body.winfo_children():
            child.destroy()
        ttk.Label(self.body, text=title, font=('Microsoft YaHei UI', 19, 'bold')).pack(anchor='w', pady=(0, 14))
        ttk.Label(self.body, text=detail, wraplength=590, justify='left').pack(anchor='w')
        self.content = ttk.Frame(self.body)
        self.content.pack(fill='both', expand=True, pady=14)
        self.status = ttk.Label(self.body, wraplength=580, foreground='#145c73')
        self.status.pack(anchor='w', pady=(0, 8))
        actions = ttk.Frame(self.body)
        actions.pack(fill='x')
        if back:
            ttk.Button(actions, text='返回', command=back).pack(side='left')
        if extra:
            ttk.Button(actions, text=extra[0], command=extra[1]).pack(side='left', padx=8)
        self.primary = ttk.Button(actions, text=action, command=callback)
        self.primary.pack(side='right')
        self.primary.focus_set()

    def copy(self, value, message):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.status.config(text=message)

    def welcome(self):
        self.screen('开始配置 MuseDispatch', '安装已完成。接下来选择本机执行器，再连接你自己的 Muse 空间。',
                    '开始配置', self.choose, extra=('复制本机 Agent 部署提示词', self.copy_agent))
        ttk.Button(self.content,text='安装组件或导入旧版数据',command=self.maintenance_window).pack(anchor='w')

    def maintenance_window(self):
        from desktop_pages import open_maintenance
        open_maintenance(self.root)

    def copy_agent(self):
        text = (wizard.BASE / 'AgentPrompt.txt').read_text('utf8')
        self.copy(text, '已复制。可以发给能操作 Windows 的本机 Agent，或返回向导继续。')

    def choose(self):
        self.screen('选择执行器', '首次可以只接一个。按你已经安装并登录的执行器选择。',
                    '保存并检查', self.check_agents, self.welcome)
        modes = [(['codex'], '仅 Codex'), (['deepseek'], '仅 DeepSeek Harness'),
                 (list(preferences.BOTH), 'Codex 和 DeepSeek Harness')]
        self.choice = tk.StringVar(value=next(label for values, label in modes if values == self.configured))
        for values, label in modes:
            ttk.Radiobutton(self.content, text=label, value=label, variable=self.choice).pack(anchor='w', pady=4)
        self.modes = {label: values for values, label in modes}

    def check_agents(self):
        chosen = self.modes[self.choice.get()]
        try:
            if chosen != preferences.load()['agents']:
                port = wizard.local_port()
                if wizard.owns_port(port):
                    from client import tool
                    health = tool('health')
                    active = ('drafts', 'review', 'merge')
                    if health['queued'] or health['running'] or any(flow['stage'] in active for flow in tool('workflow_status')['flows']):
                        self.status.config(text='请等待任务结束，再切换执行器。')
                        return
                saved = preferences.load()
                preferences.save(chosen, saved['deepseek'], saved['codex'])
            self.configured = chosen
            self.verify_agents()
        except Exception:
            self.status.config(text='读取配置失败，请检查安装目录权限。')

    def verify_agents(self):
        missing = [EXECUTORS[agent] for agent in self.configured if not preferences.ready(agent)]
        if missing:
            self.screen('准备执行器', '尚未检测到 ' + '、'.join(missing) +
                        '。按安装指引配置并登录。首次安装组件后可能需要重新打开向导。',
                        '打开配置与安装指引', lambda: preferences.options(self.root, self.resume_agents), self.choose,
                        ('重新检测', self.verify_agents))
            return
        self.network()

    def resume_agents(self):
        self.configured = preferences.load()['agents']
        self.verify_agents()

    def network(self):
        self.screen('连接 Tailscale 私网',
                    '先在这台 Windows 电脑上安装并登录 Tailscale。已经登录时，可以直接检测连接。',
                    '检测私网', lambda: self.run(self.inspect_network, self.confirm_route), self.choose,
                    ('下载 Tailscale', lambda: os.startfile(TAILSCALE)))
        ttk.Button(self.content, text='仅在本机使用', command=self.local).pack(anchor='w')

    def local(self):
        self.run(lambda report: wizard.connect(wizard.local_port(), '', report), lambda _: self.local_done())

    def local_done(self):
        self.screen('本机服务已启动', '可以打开监控查看任务。以后从 MuseDispatch 目录运行 Connect.cmd 可维护连接。',
                    '打开本机监控', lambda: os.startfile(wizard.monitor_url()), self.network)

    def inspect_network(self, report):
        report('正在检查登录、设备域名和私网路由…')
        host = wizard.device()
        port = wizard.local_port()
        target = f'http://127.0.0.1:{port}/mcp'
        existing = wizard.route_exists(wizard.tailscale('serve', 'status', '--json'), host, target)
        return host, port, existing

    def confirm_route(self, result):
        host, port, existing = result
        description = '此路径已指向本安装，将复用现有路由。' if existing else '继续后将创建仅私网可访问的 /mcp 路由。'
        self.screen('确认 MCP 路由', f'https://{host}/mcp\n{description}',
                    '连接并自检', lambda: self.run(lambda report: self.connect(host, port, existing, report), self.handoff),
                    self.network)

    def connect(self, host, port, existing, report):
        wizard.connect(port, host, report, allow_create=not existing)
        return host

    def handoff(self, host):
        self.host = host
        self.screen('把提示词发给 Muse',
                    '在 Muse 的连接器设置里加入同一个 Tailscale 私网。复制提示词并发给 Muse，按提示创建或选择空间。',
                    '复制 Muse 提示词', self.copy_muse, self.network)
        ttk.Label(self.content, text=f'https://{host}/mcp', wraplength=580).pack(anchor='w')

    def copy_muse(self):
        self.screen('在 Muse 中创建空间',
                    '将刚复制的提示词发给 Muse，给自己的空间取名。需要令牌时，把本机 token.txt 的内容填进 Muse 的安全凭证框。',
                    '我已拿到空间链接', self.finish, lambda: self.handoff(self.host),
                    ('定位本机令牌文件', self.open_token_folder))
        self.copy(wizard.prompt(self.host), '已复制。Muse 完成自检后会返回你的空间链接。')

    def open_token_folder(self):
        subprocess.Popen(['explorer.exe', '/select,', str(wizard.BASE / 'token.txt')])

    def finish(self):
        self.screen('打开你的 Muse 空间',
                    '粘贴 Muse 返回的空间链接，打开后检查任务台是否能看到真实状态。',
                    '打开空间链接', self.open_space, self.copy_muse)
        self.link = ttk.Entry(self.content, width=58)
        self.link.pack(anchor='w', fill='x')
        self.link.focus_set()

    def open_space(self):
        link = space_url(self.link.get())
        if not link:
            self.status.config(text='请输入 Muse 返回的 HTTPS 空间链接。')
            return
        os.startfile(link)

    def run(self, work, success):
        # Hide navigation during the operation so a late callback cannot rewrite another page.
        self.root.protocol('WM_DELETE_WINDOW', lambda: None)
        actions = self.primary.master
        buttons = [child for child in actions.winfo_children()+self.content.winfo_children() if isinstance(child,ttk.Button)]
        for child in buttons:
            child.config(state='disabled')
        messages = queue.SimpleQueue()

        def worker():
            try:
                messages.put(('ok', work(lambda value: messages.put(('status', value)))))
            except wizard.Problem as error:
                messages.put(('error', str(error)))
            except Exception:
                messages.put(('error', '连接检查失败。请检查 Tailscale、端口或 server.err，再重试。'))

        def poll():
            while not messages.empty():
                kind, value = messages.get()
                if kind == 'ok':
                    success(value)
                    return
                self.status.config(text=value)
                if kind == 'error':
                    self.root.protocol('WM_DELETE_WINDOW', self.root.destroy)
                    for child in buttons:
                        child.config(state='normal')
                    return
            self.root.after(100, poll)

        threading.Thread(target=worker, daemon=True).start()
        poll()


def main():
    root = tk.Tk()
    FirstRun(root)
    wizard.start_tray()
    root.mainloop()


if __name__ == '__main__':
    main()
