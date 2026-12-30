import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import uuid, time, os, sys
from contextlib import closing
import engine as e, v3

def snapshot(paths):
    files=[Path(s) for s in paths]
    if not 1<=len(files)<=100:raise ValueError('每次选择 1 到 100 个文件')
    base=Path(os.path.commonpath([f.parent for f in files]))
    if base.resolve()!=base or base.is_junction():raise ValueError('请选择普通目录')
    jid='local-'+uuid.uuid4().hex[:16]
    project=uuid.uuid4().hex
    with closing(e.db()) as c:
        names=[f.relative_to(base).as_posix() for f in files]
        v3.copy_inputs(c,project,{'local':names},base)
        c.execute('begin immediate')
        now=int(time.time())
        c.execute("insert into jobs(id,agent,task,project,status,result,created,finished,verdict) values(?,'local','本机导入项目副本',?,'done',?,?,?,'completed')",(jid,project,'已导入 '+str(len(files))+' 个文件',now,now))
        e.record(c,jid,'import')
        c.commit()
    return jid

def decide(jid,approved,expected=None):
    with closing(e.db()) as c:
        c.execute('begin immediate')
        pending=c.execute('select expires,preview from approvals where job=?',(jid,)).fetchone()
        if not pending or expected is not None and tuple(pending)!=expected:raise ValueError('请求已变化，请重新确认')
        preview=pending[1]
        if not c.execute('delete from approvals where job=? and expires>?',(jid,int(time.time()))).rowcount:raise ValueError('请求已过期或已处理')
        if approved:
            path=v3.workspace(c,jid)
            if preview:
                p=v3.checked(path,preview)
                if p.suffix.lower() not in ('.txt','.md'):raise ValueError('仅支持文本')
                with p.open('rb') as f:text=f.read(256000).decode('utf-8-sig',errors='replace')
                from tkinter.scrolledtext import ScrolledText
                w=tk.Toplevel(root)
                w.title('只读预览 · '+preview)
                box=ScrolledText(w,wrap='word')
                box.pack(fill='both',expand=True)
                box.insert('1.0',text)
                box.config(state='disabled')
            else:os.startfile(str(path),'explore')
        e.record(c,jid,('preview:' if preview else 'folder:')+('opened' if approved else 'denied'))
        c.commit()

def choose():
    paths=filedialog.askopenfilenames(title='选择可共享的项目文件，勿选密钥、隐私文件或账号配置')
    if not paths or not messagebox.askyesno('导入副本',f'复制这 {len(paths)} 个文件到调度工作区？授权的 Muse 客户端和执行任务的模型将可读取副本。请确认不含敏感信息。',default='no'):return
    try:
        jid=snapshot(paths)
        value.set(jid)
        root.clipboard_clear()
        root.clipboard_append(jid)
        messagebox.showinfo('已复制编号','将编号发给你在 Muse 空间中使用的助手。原文件保持不变。\n'+jid)
    except Exception as exc:messagebox.showerror('未导入',str(exc))

def handle(allow):
    if not box.selection():return
    jid=box.selection()[0]
    expected=shown.get(jid)
    if not expected:return
    target='只读预览 '+expected[1] if expected[1] else '打开工作目录'
    if allow and not messagebox.askyesno('仅允许一次',jid+'\n'+target+'？',default='no'):return
    try:decide(jid,allow,expected)
    except Exception as exc:messagebox.showerror('请求处理失败',str(exc))


def extra_panel():
    import extensions as x, json, threading, queue
    from windows_local import windows
    from tkinter.scrolledtext import ScrolledText
    w=tk.Toplevel(root)
    w.title('桌面与插件 · 每次仅允许一个操作')
    pending=ttk.Treeview(w,columns=('job','plugin','until'),show='headings',height=6,selectmode='browse')
    for col,label in zip(pending['columns'],('任务','操作','截止时间')):pending.heading(col,text=label)
    pending.pack(fill='both',expand=True,padx=10,pady=10)
    detail=ScrolledText(w,width=82,height=14,wrap='word')
    detail.pack(fill='both',expand=True,padx=10)
    ttk.Label(w,text='桌面操作请选目标窗口。插件输出最多回传 4000 字给授权客户端，请勿批准敏感内容。').pack()
    choice=ttk.Combobox(w,state='readonly',width=80)
    choice.pack(fill='x',padx=10)
    state={}
    feedback=tk.StringVar()
    results=queue.SimpleQueue()
    def select(*_):
        state.clear()
        choice.set('')
        choice['values']=()
        if not pending.selection():return
        key=pending.selection()[0]
        with closing(e.db()) as c:
            row=c.execute('select job,payload from local_actions where id=?',(key,)).fetchone()
        job,payload=row
        data=json.loads(payload)
        info=dict(任务=job,请求=data)
        try:
            targets=[]
            if data['plugin']=='desktop':
                targets=list(windows(data['app']).items())
                choice['values']=[f'{h} · PID {v[0]} · {v[2]}' for h,v in targets]
                if not targets:info['提示']='找不到窗口，请检查进程名或重新选择任务'
            elif data['plugin'] not in x.FILES:info['本机程序及参数']=x.presets()[data['plugin']]
        except Exception:info['提示']='配置异常，请拒绝'
        state.update(key=key,payload=payload,targets=targets)
        detail.config(state='normal')
        detail.delete('1.0','end')
        detail.insert('end',json.dumps(info,ensure_ascii=False,indent=2))
        detail.config(state='disabled')
    pending.bind('<<TreeviewSelect>>',select)
    def process(key,payload,allow,target):
        try:
            x.decide(key,payload,allow,target)
            results.put(key[:8]+' · '+x.action_status(key)['state'])
        except Exception as exc:results.put('未执行 · '+str(exc))
    def approve(allow):
        if not state:return
        key,payload=state['key'],state['payload']
        data=json.loads(payload)
        target=None
        if allow and data['plugin']=='desktop':
            if choice.current()<0:return messagebox.showwarning('请选择目标','必须选择一个窗口',parent=w)
            target=state['targets'][choice.current()]
        if allow and not messagebox.askyesno('仅执行一次',str(data.get('action',data['plugin']))+' '+data.get('button',data.get('file',''))+'\n'+choice.get()+'\n确认已核对上述请求并允许回传结果？',parent=w,default='no'):return
        feedback.set('处理中，请保持本机授权窗口开启')
        threading.Thread(target=process,args=(key,payload,allow,target)).start()
    ttk.Button(w,text='拒绝',command=lambda:approve(False)).pack(side='right',padx=12,pady=10)
    ttk.Button(w,text='仅允许这一次',command=lambda:approve(True)).pack(side='right')
    ttk.Label(w,textvariable=feedback).pack(side='left',padx=10)
    def poll():
        while not results.empty():feedback.set(results.get())
        with closing(e.db()) as c:
            rows=c.execute("select * from local_actions where state='pending' and expires>? order by expires",(int(time.time()),)).fetchall()
        for k in pending.get_children():
            if not any(r['id']==k for r in rows):pending.delete(k)
        for k,j,t,p,*_ in rows:
            if not pending.exists(k):pending.insert('','end',iid=k,values=(j,json.loads(p)['plugin'],time.strftime('%H:%M:%S',time.localtime(t))))
        w.after(900,poll)
    poll()

shown={}
def refresh():
    with closing(e.db()) as c:
        pending={j:(t,f) for j,t,f in c.execute('select job,expires,preview from approvals where expires>?',(int(time.time()),))}
        count=c.execute("select count(*) from local_actions where state='pending' and expires>?",(int(time.time()),)).fetchone()[0]
    extras.config(text=f'桌面与插件 · {count} 条待确认')
    shown.clear()
    shown.update(pending)
    for k in box.get_children():
        if k not in pending:box.delete(k)
    for k,(t,f) in pending.items():
        if not box.exists(k):box.insert('','end',iid=k)
        box.item(k,values=(k,'预览 '+f if f else '打开目录',time.strftime('%H:%M:%S',time.localtime(t))))
    root.after(3000,refresh)

if __name__=='__main__':
    root=tk.Tk()
    root.title('MuseDispatch · 本机授权 4.3.0')
    frame=ttk.Frame(root,padding=18)
    frame.pack(fill='both',expand=True)
    value=tk.StringVar()
    ttk.Button(frame,text='选择项目文件并导入副本',command=choose).pack(anchor='w')
    ttk.Entry(frame,textvariable=value,width=64,state='readonly').pack(fill='x',pady=9)
    ttk.Label(frame,text='待确认 · 打开目录或只读预览文本，10 分钟内有效').pack(anchor='w',pady=6)
    box=ttk.Treeview(frame,columns=('job','action','expire'),show='headings',height=6,selectmode='browse')
    box.heading('action',text='操作')
    box.heading('job',text='任务编号')
    box.column('job',width=410)
    box.column('expire',width=100)
    box.heading('expire',text='失效时间')
    box.pack(fill='both',expand=True)
    ttk.Button(frame,text='拒绝',command=lambda:handle(False)).pack(side='right',pady=10)
    ttk.Button(frame,text='确认打开一次',command=lambda:handle(True)).pack(side='right',padx=10)
    extras=ttk.Button(frame,command=extra_panel)
    extras.pack(side='left')
    refresh()
    if '--test' in sys.argv:
        root.withdraw()
        extra_panel()
        root.update()
        root.destroy()
    else:root.mainloop()