using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text.Json;
using System.Diagnostics;
using System.Reflection;
using Minnow;
using Minnow.Heron;
using Job=Minnow.Heron.Job;

static class CrewRun
{
    // Local lockstep harness: one host, five child processes. Each returns inputs from
    // its own wire packet. No Unity or transport performance assumptions.
    static void Client(int port)
    {
        using var socket=new TcpClient("127.0.0.1",port){NoDelay=true};
        var input=new BinaryReader(socket.GetStream());
        var output=new BinaryWriter(socket.GetStream());
        var bot=new HeronDrill();
        while(true){
            int size=input.ReadInt32();if(size==0)return;
            var w=HeronWire.Read(input.ReadBytes(size),out int seat);
            var cmd=bot.Sample(w,seat,w.Tick+1);
            output.Write(cmd.X);output.Write(cmd.Z);output.Write(cmd.Yaw);output.Write(cmd.Pitch);
            output.Write((byte)cmd.Keys);output.Write((byte)bot.Action);output.Write(bot.Alternate);
            output.Write(w.CatchKg);output.Write(w.Tick);output.Flush();
        }
    }
    public static void Launch(string[] args)
    {
        if(args[0]=="--seat"){Client(int.Parse(args[1]));return;}
        using var log=new StreamWriter(args.Length>1?args[1]:"crew.jsonl");
        var format=new JsonSerializerOptions{IncludeFields=true};
        var w=new HeronWatch(Run.Fishing){DrillStart=10,Storm=1};
        var local=new HeronDrill();
        var children=new Process[6];
        var sockets=new TcpClient[6];
        var inputs=new BinaryReader[6];var outputs=new BinaryWriter[6];
        using var listener=new TcpListener(IPAddress.Loopback,0);listener.Start();
        int port=((IPEndPoint)listener.LocalEndpoint).Port;
        var actions=new int[6];var cmds=new Command[6];
        var jobs=new Job[6];var alt=new bool[6];
        try{
            w.Join(0);
            for(int i=1;i<6;i++){
                var start=new ProcessStartInfo(Environment.ProcessPath){UseShellExecute=false};
                if(Path.GetFileNameWithoutExtension(Environment.ProcessPath)=="dotnet")start.ArgumentList.Add(Assembly.GetExecutingAssembly().Location);
                start.ArgumentList.Add("--seat");start.ArgumentList.Add(port.ToString());
                children[i]=Process.Start(start);
                var peer=sockets[i]=listener.AcceptTcpClientAsync().WaitAsync(TimeSpan.FromSeconds(15)).GetAwaiter().GetResult();
                peer.NoDelay=true;peer.ReceiveTimeout=5000;peer.SendTimeout=5000;
                inputs[i]=new BinaryReader(peer.GetStream());outputs[i]=new BinaryWriter(peer.GetStream());
                w.Join(i);
            }
            int complete=0;
            while(w.Tick<4000){
                for(int i=1;i<6;i++){
                    var payload=HeronWire.Write(w,i);
                    outputs[i].Write(payload.Length);outputs[i].Write(payload);outputs[i].Flush();
                }
                cmds[0]=local.Sample(w,0,w.Tick+1);jobs[0]=local.Action;alt[0]=local.Alternate;
                for(int i=1;i<6;i++){
                    var r=inputs[i];
                    cmds[i]=new Command{Seq=w.Tick+1,X=r.ReadSingle(),Z=r.ReadSingle(),Yaw=r.ReadSingle(),Pitch=r.ReadSingle(),Keys=(Buttons)r.ReadByte()};
                    jobs[i]=(Job)r.ReadByte();alt[i]=r.ReadBoolean();
                    if(r.ReadInt32()!=w.CatchKg||r.ReadInt32()!=w.Tick)throw new Exception("Snapshot disagreement");
                }
                for(int i=0;i<6;i++){
                    if(!w.Move(i,cmds[i]))throw new Exception("Invalid movement");
                    if(jobs[i]!=Job.None&&w.Use(i,w.Tick+1,jobs[i],alt[i])){
                        actions[i]++;Console.WriteLine($"{w.Time,6:0.00}  {HeronDrill.Roles[i],10}  {jobs[i]}");
                    }
                }
                w.Step();
                if(w.CatchKg!=w.Made*25)throw new Exception("Catch conservation");
                log.WriteLine(JsonSerializer.Serialize(new{sim=w,actions},format));
                if(w.Mark==192&&w.Shut[2]&&w.Shut[8]&&w.Count[2]==2&&w.Count[8]==2&&w.Boxes==4&&w.Waiting==0){
                    if(++complete>=250)break;
                }
            }
            for(int i=1;i<6;i++){outputs[i].Write(0);outputs[i].Flush();}
            Console.WriteLine($"Tick {w.Tick}, {w.CatchKg} kg, P3 {w.Count[2]} S3 {w.Count[8]}, actions {string.Join("/",actions)}");
            if(complete<250||Array.Exists(actions,n=>n<1))throw new Exception("Crew route incomplete");
            for(int i=1;i<6;i++)if(!children[i].WaitForExit(5000)||children[i].ExitCode!=0)throw new Exception("Client exit");
        }finally{
            for(int i=1;i<6;i++){
                sockets[i]?.Dispose();
                if(children[i]!=null&&!children[i].HasExited)children[i].Kill();
                children[i]?.Dispose();
            }
        }
    }
}
