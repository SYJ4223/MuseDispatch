import tkinter as tk
from tkinter import ttk,messagebox
from tkinter.scrolledtext import ScrolledText
import json,sys,os,subprocess,uuid
from client import tool,LOCAL,BASE,call

def toolbar(root,selected):
    bar=ttk.Frame(root,padding=(12,8))
    bar.pack(fill='x')
    def safe(fn):
        def invoke():
            try:fn()
            except Exception as err:messagebox.showerror('操作未完成',str(err),parent=root)
        return invoke
    def current():
        jid=selected()
        if not jid:raise ValueError('请先选中一条任务')
        return jid
    def window(title,size):
        w=tk.Toplevel(root)
        w.title(title)
        w.geometry(size)
        w.transient(root)
        w.columnconfigure(0,weight=1)
        return w
    def report(title,data):
        w=window(title,'680x540')
        text=ScrolledText(w,wrap='word',padx=12,pady=12)
        text.pack(expand=True,fill='both')
        text.insert('1.0',json.dumps(data,indent=2,ensure_ascii=False))
        text.config(state='disabled')
    def compose(parent='',resume=None):
        w=window('续做 · '+parent if parent else ('补充并续做' if resume else '新任务'),'670x565')
        f=ttk.Frame(w,padding=18)
        f.pack(fill='both',expand=True)
        agent=tk.StringVar(value='自动分配')
        minute=tk.IntVar(value=20)
        output=tk.StringVar(value='final.html')
        ttk.Label(f,text='在原工作区继续 · '+parent if parent else '任务目标与验收条件').pack(anchor='w')
        task=ScrolledText(f,height=8,wrap='word',padx=10,pady=10)
        task.pack(fill='both',expand=True,pady=8)
        row=ttk.Frame(f)
        row.pack(fill='x')
        from preferences import load
        active=load()['agents']
        budget=tk.IntVar(value=5)
        failover=tk.BooleanVar(value=False)
        choices=['自动分配']+['Codex' if a=='codex' else 'DeepSeek Harness' for a in active]+([] if parent or len(active)<2 else ['双方案协作'])+([] if parent else ['自动拆解'])
        ttk.Combobox(row,state='readonly',textvariable=agent,values=choices,width=20).pack(side='left')
        ttk.Label(row,text='  每单时限（分钟）').pack(side='left')
        ttk.Spinbox(row,from_=5,to=60,textvariable=minute,width=5).pack(side='left')
        dest=ttk.Frame(f)
        ttk.Label(dest,text='交付单文件名').pack(side='left')
        ttk.Entry(dest,textvariable=output).pack(side='left',padx=8)
        limits=ttk.Frame(f)
        ttk.Label(limits,text='计划调用上限').pack(side='left')
        ttk.Spinbox(limits,from_=3,to=8,textvariable=budget,width=4).pack(side='left',padx=7)
        ttk.Checkbutton(limits,text='允许失败后换执行器',variable=failover).pack(side='left')
        project=ttk.Frame(f)
        sources={}
        info=tk.StringVar(value='空白项目')
        def choose(local):
            if local:
                from tkinter import filedialog
                from panel import snapshot
                paths=filedialog.askopenfilenames(parent=w,title='选择要复制的文件，可多选')
                if not paths:return
                jid=snapshot(paths)
            else:
                jid=current()
            listing=tool('artifacts',job_id=jid)
            names=[x['name'] for x in listing['files']]
            if not names or listing['truncated']:raise ValueError('项目为空或超过 100 个文件，请改用选择文件')
            if not local and not messagebox.askyesno('确认使用副本',f'复制 {jid} 的 {len(names)} 个文件供本计划使用？',parent=w):return
            sources.clear()
            sources[jid]=names
            info.set(f'副本 · {len(names)} 个文件')
        ttk.Button(project,text='选择文件',command=safe(lambda:choose(True))).pack(side='left')
        ttk.Button(project,text='使用任务列表选中的项目',command=safe(lambda:choose(False))).pack(side='left')
        ttk.Button(project,text='清除选择',command=lambda:(sources.clear(),info.set('未选新文件'))).pack(side='left')
        ttk.Label(project,textvariable=info).pack(side='left')
        if resume:
            task.insert('1.0',resume['brief'])
            ttk.Label(f,text=resume['reason'],wraplength=585,foreground='#995500').pack(anchor='w')
            info.set('沿用计划成果')
            budget.set(resume['budget'])
            minute.set(resume['minutes'])
        def mode_changed(*_):
            dest.pack_forget()
            limits.pack_forget()
            project.pack_forget()
            if agent.get()=='双方案协作':dest.pack(fill='x',pady=7)
            if agent.get()=='自动拆解':
                limits.pack(fill='x',pady=7)
                project.pack(fill='x')
        agent.trace_add('write',mode_changed)
        ttk.Label(f,wraplength=530,text='双方案协作最多调用 4 单。自动拆解计入规划、汇总和接管调用，每单限 5–30 分钟。请勿提交凭据或要求对外操作。').pack(anchor='w',pady=10)
        if resume:
            agent.set('自动拆解')
            row.winfo_children()[0].configure(state='disabled')
        request='desk-'+uuid.uuid4().hex
        def submit():
            args=dict(task=task.get('1.0','end').strip(),request_id=request,timeout_minutes=minute.get())
            if not args['task']:raise ValueError('请填写需求')
            if agent.get()=='自动拆解':
                result=tool('plan_submit',task=args['task'],request_id=request,
                            sources=sources or None,resume_from=resume['id'] if resume else '',
                            max_calls=budget.get(),minutes_per_call=minute.get(),failover=failover.get())
            elif agent.get()=='双方案协作':
                result=tool('collaborate',**args,output_file=output.get().strip())
            else:
                if agent.get()=='自动分配':
                    r=tool('route',task=args['task'])
                    args.update({k:r[k] for k in ['agent','model','effort']})
                else:args['agent']='codex' if agent.get()=='Codex' else 'deepseek'
                result=tool('submit',**args,follow_up=parent)
            if result.get('stage')=='blocked':
                messagebox.showwarning('需要补充',result['reason']+' 请到拆解计划中选择补充并续做。',parent=w)
                w.destroy()
                return
            w.destroy()
            messagebox.showinfo('已提交',result['id'],parent=root)
        ttk.Button(f,text='提交任务',command=safe(submit)).pack(anchor='e')
        task.focus()
    def note():
        jid=current()
        data=tool('project_memory',job_id=jid)
        w=window('项目备忘 · '+jid,'560x360')
        ttk.Label(w,text='同一工作区的后续任务会读取备忘。留空保存可清除，请勿填写凭据。').pack(pady=8)
        t=ScrolledText(w,wrap='word',height=10)
        t.pack(fill='both',expand=True,padx=12)
        t.insert('1.0',data['note'])
        def save():
            tool('project_memory',job_id=jid,note=t.get('1.0','end-1c'))
            w.destroy()
        ttk.Button(w,text='保存备忘',command=safe(save)).pack(pady=8)
        def append_note():
            text=t.get('1.0','end-1c').strip()
            if text.startswith(data['note']):
                text=text[len(data['note']):].strip()
            if not text:raise ValueError('请在现有内容后填写要追加的项目记录')
            tool('project_memory',job_id=jid,note=text,append=True)
            w.destroy()
        ttk.Button(w,text='追加项目记录',command=safe(append_note)).pack(pady=4)
    def action(mode):
        jid=current()
        if mode=='取消':
            if messagebox.askyesno('取消此单',jid+'  将保留已落盘文件。',default='no'):
                report('取消结果',tool('task_cancel',job_id=jid))
        elif messagebox.askyesno('验收',jid+'  已核对实际交付并确认通过？',default='no'):
            tool('task_review',job_id=jid,verdict='completed')
    def flows():
        w=window('协作流程 · 每 3 秒更新','740x400')
        table=ttk.Treeview(w,columns=('id','stage','file','why'),show='headings',selectmode='browse')
        for k,t,n in zip(table['columns'],['协作编号','阶段','交付文件','停止原因'],[210,95,125,245]):
            table.heading(k,text=t)
            table.column(k,width=n)
        table.pack(fill='both',expand=True)
        def poll():
            try:
                items=tool('workflow_status')['flows']
                for i,row in enumerate(items):
                    fid=row['id']
                    v=(fid,dict(drafts='并行制作',review='交叉审查',merge='合并修复',reviewing='已交付',blocked='受阻',cancelled='已取消').get(row['stage'],row['stage']),row['file'],row['reason'])
                    if table.exists(fid):table.item(fid,values=v)
                    else:table.insert('',i,iid=fid,values=v)
            except Exception as err:w.title('同步失败 · '+str(err)[:65])
            w.after(3000,poll)
        def choose(stop):
            if not table.selection():return
            fid=table.selection()[0]
            if stop and not messagebox.askyesno('取消整组',fid,default='no',parent=w):return
            report(fid,tool('workflow_cancel' if stop else 'workflow_status',flow_id=fid))
        ttk.Button(w,text='查看子任务',command=safe(lambda:choose(False))).pack(side='left',pady=10)
        ttk.Button(w,text='取消整组',command=safe(lambda:choose(True))).pack(side='right')
        poll()
    def plans():
        w=window('自动拆解计划','680x440')
        table=ttk.Treeview(w,columns=('id','state','reason'),show='headings',selectmode='browse')
        for key,title,width in [('id','计划编号',240),('state','状态',100),('reason','说明',300)]:
            table.heading(key,text=title)
            table.column(key,width=width)
        table.pack(fill='both',expand=True)
        for row in tool('plan_status')['plans']:
            table.insert('','end',iid=row['id'],values=(row['id'],row['stage'],row['reason']))
        def action(cancel):
            selected=table.selection()
            if not selected:return
            if cancel and not messagebox.askyesno('取消计划','停止新增步骤及正在运行的子任务？',parent=w):return
            report('计划详情',tool('plan_cancel' if cancel else 'plan_status',plan_id=selected[0]))
        ttk.Button(w,text='查看详情',command=safe(lambda:action(False))).pack(side='left',pady=8)
        def selected_plan():
            if not table.selection():raise ValueError('请选择计划')
            return tool('plan_status',plan_id=table.selection()[0])
        def resume_plan():
            data=selected_plan()
            if data.get('continued_by'):raise ValueError('已续做，见 '+data['continued_by'])
            if data['stage']!='blocked':raise ValueError('请选择受阻计划')
            w.destroy()
            compose(resume=data)
        def deliver():
            from settings import ROOT
            import re
            data=selected_plan()
            if not data.get('artifacts',{}).get('files'):raise ValueError('尚无汇总文件')
            project=tool('status',job_id=data['jobs']['final']['id'])['project']
            path=ROOT/project
            if not re.fullmatch('[a-f0-9]{32}',project) or not path.is_dir() or path.resolve()!=path or path.is_junction():raise ValueError('目录无效')
            os.startfile(str(path))
        ttk.Button(w,text='补充并续做',command=safe(resume_plan)).pack(side='left')
        ttk.Button(w,text='打开成果目录',command=safe(deliver)).pack(side='left')
        ttk.Button(w,text='刷新',command=safe(lambda:(w.destroy(),plans()))).pack(side='left')
        ttk.Button(w,text='停止计划',command=safe(lambda:action(True))).pack(side='right',pady=8)
    def files():
        jid=current()
        report('产物与日志 · '+jid,dict(产物=tool('artifacts',job_id=jid),进度=tool('task_progress',job_id=jid),事件=tool('task_logs',job_id=jid)))
    def center():
        report('工具中心',dict(服务=tool('health'),工具=[x['name'] for x in call('tools/list',{})['tools']],资源=tool('catalog'),插件=tool('plugin_catalog'),执行器=tool('capabilities')))
    def panel():
        subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-B',str(BASE/'panel.py')],creationflags=subprocess.CREATE_NO_WINDOW)
    from pathlib import Path
    for label,fn in [('＋ 新任务',compose),('协作流程',flows),('拆解计划',plans),('接力',lambda:compose(current())),('项目备忘',note),('验收',lambda:action('验收')),('取消',lambda:action('取消')),('文件日志',files),('工具中心',center),('本机授权',panel),('网页监控',lambda:os.startfile(LOCAL[:-3]+'monitor'))]:
        ttk.Button(bar,text=label,command=safe(fn),width=8).pack(side='left',padx=2)
