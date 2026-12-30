using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;

class Setup : Form {
    Label info=new Label {Left=24,Top=85,Width=530,Height=70,Text="安装到当前用户目录，无需手动配置 Python。首次安装需要联网。\n缺少 Python 3.12 时会调用 Windows 程序包管理器安装。\n不会更改旧版、登录账号或自动开启远程访问。"};
    Button run=new Button {Text="开始安装",Left=412,Top=199,Width=134,Height=38};
    TextBox folder=new TextBox {Left=24,Top=155,Width=520,Text=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MuseDispatch-6.2")};
    string dir;
    bool busy;
    Setup(){
        Text="MuseDispatch 6.2 安装助手"; Font=new Font("Microsoft YaHei UI",10);
        ClientSize=new Size(572,258);FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;
        Controls.AddRange(new Control[]{new Label{Text="MuseDispatch    /    安装到新目录",Left=24,Top=22,Width=535,Height=48,Font=new Font(Font.FontFamily,16,FontStyle.Bold),ForeColor=Color.FromArgb(22,52,71)},info,folder,run});
        run.Click+=async(s,e)=>{
            busy=true;folder.Enabled=run.Enabled=false;
            try {
                dir=Path.GetFullPath(folder.Text.Trim());
                if(dir.StartsWith(@"\\")||dir.Length>150||dir.IndexOfAny("%!&^".ToCharArray())>=0)throw new Exception("请选择较短的本地路径，避免 % ! & ^ 字符。");
                info.Text="正在解压、检查 Python 并安装依赖，可能需要几分钟…";
                await Task.Run(()=>Install(false));
                Process.Start(new ProcessStartInfo(Path.Combine(dir,@"venv\Scripts\pythonw.exe"),"-E -s -B -X utf8 first_run.py"){WorkingDirectory=dir,UseShellExecute=false});
                busy=false;Close();
            } catch(Exception exc){info.Text=exc.Message;folder.Enabled=run.Enabled=true;busy=false;}
        };
        FormClosing+=(s,e)=>e.Cancel=busy;
    }
    int Cmd(string cmd){
        var pi=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"cmd.exe"),"/d /c "+cmd+" >> install.log 2>&1"){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true};
        using(var proc=Process.Start(pi)){proc.StandardInput.Close();proc.WaitForExit();return proc.ExitCode;}
    }
    void Install(bool test){
        if(Directory.Exists(dir)||File.Exists(dir))throw new Exception("为保护已有数据，请指定全新的目录。失败记录可在原目录 install.log 查看。");
        Directory.CreateDirectory(dir);
        using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("source"))
        using(var z=new ZipArchive(s,ZipArchiveMode.Read)){
            foreach(var f in z.Entries){
                if(!f.FullName.StartsWith("MuseDispatch/"))throw new Exception("安装包结构异常。");
                var name=Path.GetFullPath(Path.Combine(dir,f.FullName.Substring(13)));
                if(!name.StartsWith(dir+@"\",StringComparison.OrdinalIgnoreCase))throw new Exception("安装路径无效。");
                Directory.CreateDirectory(Path.GetDirectoryName(name)); f.ExtractToFile(name);
            }
        }
        if(Cmd("call Setup.cmd --detect")!=0){
            if(test||Cmd("winget.exe install --id Python.Python.3.12 --exact --scope user --source winget --silent --disable-interactivity")!=0)
                throw new Exception("Python 安装失败。请在 Windows 终端安装 Python 3.12（包含 Tk 和 pip），再用新目录重试。详情见 install.log。");
        }
        if(Cmd("call Setup.cmd --wizard")!=0)throw new Exception("安装或自检未通过，请检查网络与 install.log，修复后可在该目录运行 Install.cmd。");
        if(!test){
            string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"MuseDispatch 6.2.lnk");
            if(!File.Exists(link)){
                dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                dynamic item=shell.CreateShortcut(link);
                item.TargetPath=Path.Combine(dir,@"venv\Scripts\pythonw.exe");item.Arguments="-E -s -B -X utf8 wizard.py";item.WorkingDirectory=dir;item.Save();
            }
        }
    }
    [STAThread] static int Main(string[] args){
        Application.EnableVisualStyles();
        var app=new Setup();
        if(args.Length==2&&args[0]=="--test"){
            try{app.dir=Path.GetFullPath(args[1]);app.Install(true);return 0;}catch{return 1;}
        }
        Application.Run(app);return 0;
    }
}