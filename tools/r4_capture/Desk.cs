using System;
using System.IO;
using System.Net;
using System.Text;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Threading.Tasks;

using System.Linq;
using System.Collections.Generic;

class Desk : Form {
    const string Game="https://game.maj-soul.com/1/";
    string root=Application.StartupPath, output=Path.GetFullPath(Path.Combine(Application.StartupPath,"..","Data"));
    Process worker;
    Label state,stats,folder,estimate;
    Button start,pause,stop,browse,open,refresh,launch,mark;
    ComboBox tabs,events,format;
    NumericUpDown hz,jitter,seconds,frames,mib;
    bool busy,paused,closing;
    int tries;
    string finish;
    Timer timer=new Timer();
    Color ink=Color.FromArgb(28,48,70), teal=Color.FromArgb(0,113,106);
    T Put<T>(T c,int x,int y,int w,int h,string text) where T:Control {
        c.SetBounds(x,y,w,h); c.Text=text;Controls.Add(c);return c;
    }
    Label L(string text,int x,int y,int w) {
        return Put(new Label{TextAlign=ContentAlignment.MiddleLeft,AutoEllipsis=true},x,y,w,28,text);
    }
    Button B(string t,int x,int y,int w,Action action){
        var b=Put(new Button{FlatStyle=FlatStyle.Flat,BackColor=Color.White,Cursor=Cursors.Hand},x,y,w,34,t);
        b.FlatAppearance.BorderColor=Color.LightSteelBlue;
        b.Click+=(s,e)=>{try{action();}catch(Exception ex){state.Text=ex.Message;}};
        return b;
    }
    NumericUpDown N(string t,int x,int y,int v,int max,int min){
        L(t,x,y,115);
        return Put(new NumericUpDown{Maximum=max,Minimum=min,Value=v,TextAlign=HorizontalAlignment.Right},x+120,y+2,112,28,v.ToString());
    }
    void Section(string text,int y){
        var l=L(text,24,y,262);l.ForeColor=teal;l.Font=new Font(Font,FontStyle.Bold);
    }
    Desk(){
        Text="雀魂采集台   /   R4";Font=new Font("Microsoft YaHei UI",10);
        AutoScaleMode=AutoScaleMode.Dpi;
        ClientSize=new Size(564,582);FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;
        BackColor=Color.FromArgb(245,248,251);ForeColor=ink;
        StartPosition=FormStartPosition.CenterScreen;
        state=L("正在打开雀魂…",24,14,393);state.Font=new Font(Font,FontStyle.Bold);
        var pin=Put(new CheckBox(),438,15,108,26,"窗口置顶");
        pin.CheckedChanged+=(s,e)=>TopMost=pin.Checked;
        Section("01    游戏窗口",53);
        tabs=Put(new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,DropDownWidth=480},24,89,300,32,"");
        refresh=B("重新检测",335,85,96,FindPages);
        launch=B("打开游戏",442,85,98,Launch);
        Section("02    采集参数",131);
        L("任一上限即停，暂停计入总时长",304,131,250);
        hz=N("目标频率 Hz",24,171,2,30,1);jitter=N("间隔抖动 %",304,171,0,50,0);
        seconds=N("总时长 秒",24,213,120,86400,1);mib=N("容量 MiB",304,213,512,65536,1);
        frames=N("最大帧数",24,255,1000,500000,1);
        L("图片格式",304,255,78);
        format=Put(new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList},387,256,153,30,"");
        format.Items.AddRange(new object[]{"JPEG 95  高清","JPEG 90  省空间","PNG  标准无损","PNG  快速无损"});
        format.SelectedIndex=0;
        Section("03    保存位置",296);
        folder=L(output,24,333,309);
        browse=B("更改目录",335,330,96,Choose);
        open=B("打开目录",442,330,98,()=>{Directory.CreateDirectory(output);Process.Start("explorer.exe",Quote(output));});
        Section("04    采集记录",378);
        stats=L("尚未采集  ·  只读游戏页面，最小化后继续运行",24,410,518);
        estimate=L("保留原分辨率  ·  校准牌面或制作标注时建议选 PNG",24,438,518);
        estimate.ForeColor=teal;
        format.SelectedIndexChanged+=(s,e)=>{
            if(worker!=null)return;
            estimate.Text=format.SelectedIndex==3
                ?"快速 PNG  ·  文件较大，建议先短采并查看每分钟用量"
                :"保留原分辨率  ·  校准牌面或制作标注时建议选 PNG";
        };
        events=Put(new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList},24,480,300,30,"");
        events.Items.AddRange(new object[]{"舍牌动画","宝牌翻开","立直","吃碰杠","操作提示","遮挡","其他"});
        events.SelectedIndex=0;
        mark=B("标记当前事件",335,476,205,()=>Send("mark "+new[]{"discard","dora","riichi","meld","prompt","occlusion","other"}[events.SelectedIndex]));
        start=B("开始采集",24,529,210,Begin);start.BackColor=teal;start.ForeColor=Color.White;
        pause=B("暂停",248,529,138,()=>{Send(paused?"resume":"pause");paused=!paused;pause.Text=paused?"继续":"暂停";state.Text=paused?"已暂停":"采集中";});
        stop=B("结束并保存",400,529,140,Stop);
        hz.ValueChanged+=(s,e)=>Send("hz "+hz.Value);
        jitter.ValueChanged+=(s,e)=>Send("jitter "+jitter.Value);
        tabs.SelectedIndexChanged+=(s,e)=>start.Enabled=worker==null && tabs.SelectedIndex>=0;
        timer.Interval=1100;timer.Tick+=(s,e)=>FindPages();
        Shown+=(s,e)=>{SetRunning(false);launch.PerformClick();};
        FormClosing+=(s,e)=>{if(worker!=null){e.Cancel=true;closing=true;Stop();}};
    }
    static string Quote(string s){return "\""+s+"\"";}
    void Choose(){
        using(var f=new FolderBrowserDialog()){
            f.Description="选择本地采集目录"; f.SelectedPath=output;
            if(f.ShowDialog()==DialogResult.OK)folder.Text=output=f.SelectedPath;
        }
    }
    void Launch(){
        var edge=new[]{Environment.SpecialFolder.ProgramFilesX86,Environment.SpecialFolder.ProgramFiles,Environment.SpecialFolder.LocalApplicationData}
            .Select(p=>Path.Combine(Environment.GetFolderPath(p),@"Microsoft\Edge\Application\msedge.exe")).FirstOrDefault(File.Exists);
        if(edge==null)throw new Exception("未找到 Microsoft Edge");
        var profile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"BCA-R4-Edge");
        Process.Start(edge,"--remote-debugging-address=127.0.0.1 --remote-debugging-port=9341 --user-data-dir="+Quote(profile)+" --new-window "+Game);
        tries=0;timer.Start();state.Text="等待雀魂网页…";
    }
    class Page {public string id{get;set;} public string type{get;set;} public string title{get;set;} public string url{get;set;} public override string ToString(){return title+"  ·  "+id.Substring(0,6);}}
    async void FindPages(){
        if(busy||worker!=null)return;
        busy=true;start.Enabled=false;tabs.Items.Clear();
        try{
            var pages=await Task.Run(()=>{
                var req=WebRequest.CreateHttp("http://127.0.0.1:9341/json/list");
                req.Proxy=null;req.Timeout=1800;req.AllowAutoRedirect=false;
                using(var response=req.GetResponse())
                using(var stream=new StreamReader(response.GetResponseStream()))
                    return new JavaScriptSerializer().Deserialize<Page[]>(stream.ReadToEnd());
            });
            if(IsDisposed)return;
            foreach(var page in pages)
                if(page.type=="page" && page.url!=null && page.url.StartsWith("https://game.maj-soul.com/",StringComparison.Ordinal) && page.id!=null && page.id.Length>=6)tabs.Items.Add(page);
            if(tabs.Items.Count>0){
                timer.Stop();
                if(tabs.Items.Count==1){tabs.SelectedIndex=0;state.Text="已连接雀魂  ·  就绪";}
                else state.Text="有多个游戏页面，请选择或关闭多余页面";
                return;
            }
        }catch(Exception){if(IsDisposed)return;}
        finally{busy=false;}
        state.Text="未检测到游戏，请等待加载或重新检测";
        if(++tries>=20)timer.Stop();
    }
    void SetRunning(bool on){
        format.Enabled=tabs.Enabled=refresh.Enabled=launch.Enabled=browse.Enabled=seconds.Enabled=mib.Enabled=frames.Enabled=!on;
        start.Enabled=!on && tabs.SelectedIndex>=0;
        pause.Enabled=stop.Enabled=mark.Enabled=on;
        paused=false;pause.Text="暂停";
    }
    void Send(string cmd){
        if(worker==null)return;
        try{worker.StandardInput.WriteLine(cmd);worker.StandardInput.Flush();}catch(Exception){state.Text="采集已停止";}
    }
    void Stop(){
        Send("quit");state.Text="正在保存，请稍候…";
        mark.Enabled=pause.Enabled=stop.Enabled=false;
    }
    void Begin(){
        var page=(Page)tabs.SelectedItem;
        if(page==null||worker!=null)return;
        Directory.CreateDirectory(output);
        var info=new ProcessStartInfo(Path.Combine(root,"python.exe"),
            "-B -X utf8 app\\tools\\r4_capture\\run.py --game-only --target "+Quote(page.id)+" --out "+Quote(output.TrimEnd('\\')+"\\.")+
            " --hz "+hz.Value+" --jitter "+jitter.Value+" --seconds "+seconds.Value+" --mib "+mib.Value+" --frames "+frames.Value+
            new[]{" --format jpeg --quality 95"," --format jpeg --quality 90",
                " --format png"," --format png --fast-png"}[format.SelectedIndex]);
        info.WorkingDirectory=root;info.UseShellExecute=false;info.CreateNoWindow=true;
        info.RedirectStandardInput=true;info.RedirectStandardOutput=true;info.RedirectStandardError=true;
        info.StandardOutputEncoding=info.StandardErrorEncoding=Encoding.UTF8;
        var p=new Process{StartInfo=info};
        p.Start();worker=p;SetRunning(true);state.Text="正在连接采集器…";stats.Text="等待首帧";estimate.Text="";finish="";
        Task.Run(()=>{
            var errors=p.StandardError.ReadToEndAsync();
            string line;
            while((line=p.StandardOutput.ReadLine())!=null){
                string msg=line;
                BeginInvoke((Action)(()=>UpdateLine(msg)));
            }
            p.WaitForExit();bool ok=p.ExitCode==0 && errors.Result.Length==0;
            BeginInvoke((Action)(()=>{
                worker=null;p.Dispose();SetRunning(false);
                stats.Text=stats.Text.Replace("采集中 |","本次 |").Replace("暂停 |","本次 |");
                state.Text=ok?"采集结束  ·  "+finish:"连接或写盘失败，请检查目录并重新检测";
                if(!ok && format.SelectedIndex==3)
                    estimate.Text="若快速 PNG 持续失败，请改选标准无损或缩小游戏窗口";
                if(closing)Close();
            }));
        });
        Send("start");
    }
    void UpdateLine(string s){
        if(s.StartsWith("平均 "))estimate.Text=s;
        if(s.Contains("帧 |")){
            stats.Text=s;
            if(stop.Enabled)state.Text=paused?"已暂停":"正在采集";
        }
        if(s.StartsWith("已标记"))state.Text=s+" 帧";
        if(s.StartsWith("结束 ")){
            var reasons=new Dictionary<string,string>{{"duration","已到时长"},{"frames","已到帧数"},{"png_limit","容量上限"},{"image_limit","容量上限"},{"free_space","磁盘空间不足"},{"quit","已保存"},{"document_changed","页面变化，已停止"}};
            if(!reasons.TryGetValue(s.Substring(3),out finish))finish=s;
        }
    }
    [STAThread] static void Main(){
        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Desk());
    }
}
