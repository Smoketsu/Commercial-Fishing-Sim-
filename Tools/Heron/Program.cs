using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Minnow;
using Minnow.Heron;
using Job=Minnow.Heron.Job;

static class Program
{
    static HeronWatch w;
    static readonly Stopwatch clock=new Stopwatch();
    static readonly object locker=new object();
    static readonly string token=Guid.NewGuid().ToString("N");
    static byte[] Read(string file)
    {
        using var stream=typeof(Program).Assembly.GetManifestResourceStream(file);
        using var output=new MemoryStream();
        stream.CopyTo(output);return output.ToArray();
    }
    static readonly JsonSerializerOptions Format=new JsonSerializerOptions{IncludeFields=true};
    static double elapsed;
    static int sequence;
    static byte[] Play(string query)
    {
        var a=query.Split(',');
        if(a.Length!=8)throw new FormatException();
        int Num(int k)=>int.Parse(a[k],System.Globalization.CultureInfo.InvariantCulture);
        int run=Num(0);
        if(run>=0&&run<5||w==null)
        {
            w=new HeronWatch((Run)Math.Clamp(run,0,4));w.Join(0);clock.Restart();elapsed=0;
        }
        var h=w.Crew[0];
        var cmd=new Command{Seq=++sequence,X=Num(1),Z=Num(2),Yaw=Num(3)/10f,Pitch=Num(4)/10f,Keys=(Buttons)Num(5)};
        if(run<0)w.Move(0,cmd);
        int action=Num(6);if(action==1||action==2)w.Use(0,sequence,w.Context(0,action==2),action==2);
        if(Num(7)==1)w.Storm=(w.Storm+1)%3;
        double now=clock.Elapsed.TotalSeconds;
        elapsed=Math.Max(elapsed,now-.65);
        while(elapsed+.02<=now){w.Step();elapsed+=.02;}
        return JsonSerializer.SerializeToUtf8Bytes(new{sim=w,help=HeronUI.Prompt(w,0),status=HeronUI.Status(w)},Format);
    }
    static async Task Serve(TcpClient client,int port)
    {
        using(client)
        try{
            using var input=client.GetStream();
            using var reader=new StreamReader(input,Encoding.ASCII,false,2048,true);
            string request=await reader.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(4));
            if(request==null||request.Length>512)return;
            string[] fields=request.Split(' ');if(fields.Length!=3)return;
            string host=null,origin=null;
            for(int k=0;k<60;k++){
                string line=await reader.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(4));
                if(string.IsNullOrEmpty(line))break;
                if(line.StartsWith("Host:",StringComparison.OrdinalIgnoreCase))host=line[5..].Trim();
                if(line.StartsWith("Origin:",StringComparison.OrdinalIgnoreCase))origin=line[7..].Trim();
            }
            if(host!="127.0.0.1:"+port||origin!=null&&origin!="http://"+host)return;
            string path=fields[1],type="text/html; charset=utf-8";byte[] body;
            if(!path.StartsWith("/"+token+"/",StringComparison.Ordinal))return;
            path=path.Substring(token.Length+2);
            if(path.StartsWith("frame?",StringComparison.Ordinal)&&fields[0]=="POST"){
                lock(locker)body=Play(path.Substring(6));type="application/json";
            }else if(path=="")body=Read("index.html");
            else if(path=="mesh"){body=Read("mesh");type="application/octet-stream";}
            else if(path=="three.min.js"||path=="helm.js"||path=="surface.js"){body=Read(path);type="text/javascript";}
            else return;
            var header=Encoding.ASCII.GetBytes($"HTTP/1.1 200 OK\r\nContent-Type: {type}\r\nContent-Length: {body.Length}\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n");
            await input.WriteAsync(header);await input.WriteAsync(body);
        }
        catch(Exception ex) when(ex is IOException||ex is TimeoutException||ex is FormatException||ex is OverflowException||ex is SocketException){}
    }
    static async Task Main(string[] args)
    {
        if(Array.IndexOf(args,"--crew")>=0||Array.IndexOf(args,"--seat")>=0){CrewRun.Launch(args);return;}
        if(Array.IndexOf(args,"--test")>=0){Check.All();return;}
        using var listener=new TcpListener(IPAddress.Loopback,0);listener.Start();
        int port=((IPEndPoint)listener.LocalEndpoint).Port;
        string url=$"http://127.0.0.1:{port}/{token}/";
        Console.WriteLine("BLUE HERON   /   Offline practice\nKeep this window open while playing. Close to quit.\n"+url);
        if(Array.IndexOf(args,"--no-browser")<0)
            try{Process.Start(new ProcessStartInfo(url){UseShellExecute=true});}catch(Exception e){Console.WriteLine(e.Message);}
        for(;;)_=Serve(await listener.AcceptTcpClientAsync(),port);
    }
}
