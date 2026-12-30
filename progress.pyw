from settings import BASE,ROOT
import json, sqlite3, time, sys, tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from contextlib import closing

root=tk.Tk()
root.title('MuseDispatch 6.2.0 控制台')
root.geometry('1160x790')
root.minsize(960,520)
root.configure(bg='#f4f7fa')
font=('Microsoft YaHei UI',10)
root.option_add('*Font',font)
top=tk.Frame(root,bg='#163447',padx=21,pady=14)
top.pack(fill='x')
tk.Label(top,text='MuseDispatch   /   调度台 6.2.0',font=(font[0],15,'bold'),bg='#163447',fg='white').pack(side='left')
state=tk.Label(top,bg='#163447',fg='#abe6de')
state.pack(side='right')
style=ttk.Style()
style.theme_use('clam')
style.configure('Treeview',rowheight=33,font=font,background='white',fieldbackground='white',foreground='#173747')
style.configure('Treeview.Heading',font=font,background='#e2eaf0',padding=5)
style.map('Treeview',background=[('selected','#14665e')],foreground=[('selected','white')])
from controls import toolbar
from desktop_pages import Pages
style.configure('Hero.TLabel',font=(font[0],25,'bold'),foreground='#163447')
notebook=ttk.Notebook(root)
notebook.pack(fill='both',expand=True,padx=14,pady=14)
pages=Pages(notebook,lambda: tree.selection()[0] if tree.selection() else '')
toolbar(pages.tasks,lambda: tree.selection()[0] if tree.selection() else '')
filters=ttk.Frame(pages.tasks,padding=(16,4))
filters.pack(fill='x')
search=tk.StringVar()
project_only=tk.BooleanVar()
project_filter=None
ttk.Label(filters,text='搜索任务').pack(side='left')
ttk.Entry(filters,textvariable=search,width=30).pack(side='left',padx=8)
def filter_project():
    global project_filter
    selected=tree.selection()
    if project_only.get() and selected:
        project_filter=rows[selected[0]]['project']
    else:
        project_filter=None
        project_only.set(False)
    refresh(schedule=False)
ttk.Checkbutton(filters,text='仅选中任务的项目',variable=project_only,command=filter_project).pack(side='left')
ttk.Button(filters,text='在成果页查看',command=lambda:notebook.select(pages.artifacts)).pack(side='right')
box=ttk.Frame(pages.tasks)
box.pack(fill='x',padx=16,pady=(15,0))
tree=ttk.Treeview(box,columns=('agent','status','created','duration','id'),show='headings',height=7,selectmode='browse')
for k,title,width in zip(tree['columns'],('执行者','状态','提交时间','耗时 / 剩余','任务编号'),(145,110,137,126,380)):
    tree.heading(k,text=title)
    tree.column(k,width=width,minwidth=65,anchor='w')
bar=ttk.Scrollbar(box,command=tree.yview)
tree.configure(yscrollcommand=bar.set)
bar.pack(side='right',fill='y')
tree.pack(fill='x',expand=True)
for k,color in [('running','#006bdb'),('queued','#a56705'),('failed','#b73238'),('interrupted','#b73238'),('done','#177065')]:
    tree.tag_configure(k,foreground=color)
tk.Label(pages.tasks,text='选中任务查看原文   ·   待验收表示收到回复，请核对实际产出   ·   每 3 秒刷新',bg='#f4f7fa',fg='#435767').pack(anchor='w',padx=17,pady=9)
body=ScrolledText(pages.tasks,wrap='word',font=font,padx=14,pady=10,relief='flat',fg='#193348',state='disabled')
body.pack(fill='both',expand=True,padx=16,pady=(0,15))
labels=dict(queued='排队中',running='执行中',done='待验收',blocked='受阻',cancelled='已取消',timed_out='超时',completed='已验收',failed='失败',interrupted='已中断')
rows={}
shown=None
def show(event=None):
    global shown
    sel=tree.selection()
    r=rows.get(sel[0]) if sel else None
    if r==shown: return
    shown=r
    body.config(state='normal')
    body.delete('1.0','end')
    if r:
        opts=json.loads(r['options'])
        details=[opts.get(k) for k in ('model','effort','skill') if opts.get(k)]
        if opts.get('sources'):details.append('副本来源 '+ '、'.join(opts['sources']))
        if r['usage']:details.append('令牌统计 '+r['usage'])
        if details:body.insert('end',' · '.join(details)+'\n')
        body.insert('end',f"任务编号    {r['id']}\n工作目录    {ROOT / r['project']}\n\n任务内容\n{r['task']}\n\n执行反馈\n{r['result'] or labels.get(r['status'],r['status'])}")
    body.config(state='disabled')
tree.bind('<<TreeviewSelect>>',show)
def refresh(schedule=True):
    try:
        with closing(sqlite3.connect((BASE/'queue.sqlite').as_uri()+'?mode=ro',uri=True,timeout=.5)) as c:
            c.row_factory=sqlite3.Row
            data=c.execute("select *, (select at from events where job=jobs.id and event='running' order by seq limit 1) as began from jobs order by rowid desc").fetchall()
        total=len(data)
        counts=[sum(r['status']==s for r in data) for s in ('running','queued')]
        query=search.get().strip().casefold()
        data=[r for r in data if (not project_filter or r['project']==project_filter)
              and (not query or query in (r['id']+' '+r['task']+' '+r['agent']).casefold())]
        rows.clear()
        rows.update((r['id'],r) for r in data)
        for key in tree.get_children():
            if key not in rows: tree.delete(key)
        for i,r in enumerate(data):
            k,s=r['id'],r['verdict'] or r['status']
            if s=='failed' and r['result']=='执行超时':s='timed_out'
            elapsed=int((r['finished'] or time.time())-r['created'])
            duration=f'{elapsed//60}分{elapsed%60:02}秒' if r['finished'] or s in ('running','queued') else '—'
            if s=='running' and r['began']:
                remaining=max(0,r['timeout_minutes']*60+r['began']-int(time.time()))
                duration=f'余{remaining//60}分{remaining%60:02}秒'
            vals=('本机副本' if r['agent']=='local' else 'Codex' if r['agent']=='codex' else 'DeepSeek Harness',labels.get(s,s),time.strftime('%m-%d %H:%M:%S',time.localtime(r['created'])),duration,k)
            if tree.exists(k): tree.item(k,values=vals,tags=(s,))
            else: tree.insert('',i,iid=k,values=vals,tags=(s,))
        if data and not tree.selection(): tree.selection_set(data[0]['id'])
        show()
        pages.counts.set(f'执行中 {counts[0]}     排队 {counts[1]}     历史任务 {total}')
        state.config(text=f'执行中 {counts[0]}    排队 {counts[1]}    显示 {len(data)}/{total}    ·    {time.strftime("%H:%M:%S")}')
    except sqlite3.Error as e:
        state.config(text='读取失败，3 秒后重试  '+str(e))
    if schedule:root.after(3000,refresh)
search.trace_add('write',lambda *_:refresh(schedule=False))
refresh()
if '--test' in sys.argv:
    root.withdraw()
    root.update()
    assert len(tree.get_children())==len(rows)
    assert len(notebook.tabs())==4
    search.set('test-filter-unmatched-394ae3')
    assert not tree.get_children()
    search.set('')
    notebook.select(pages.settings)
    root.update()
    print("OK desktop pages",len(rows))
    root.destroy()
else:
    root.after(100,pages.health)
    root.mainloop()
