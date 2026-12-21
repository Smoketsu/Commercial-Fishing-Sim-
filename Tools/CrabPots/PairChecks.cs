using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Diagnostics;
using System.Threading.Tasks;
using Minnow.Pots;
using static Minnow.Pots.PotStation;

static class PairChecks
{
    static void Need(bool result,string label)
    {
        if (!result) throw new InvalidOperationException(label);
    }
    static CrabHaulHost.Pose[] Script(PotRun mode)
    {
        var results=new CrabHaulHost.Pose[1000];
        var pair=new PotPair(2,17,Brake);
        var replay=new CrabHaulHost(2,true);
        for (int i=0;i<results.Length;i++)
        {
            var v=PotInputs.Example(i,mode);
            Need(pair.Enqueue(0,2,i,PotInputs.For(Brake,v)) && pair.Enqueue(17,2,i,PotInputs.For(Guide,v)) && pair.Step(),"pair");
            results[i]=pair.Host.Read();
            if(mode==PotRun.Coordinated) Need(replay.Advance() && replay.Read().Equals(results[i]),"replay drift "+i);
        }
        var p=results[999];
        Need(p.Secured==(mode!=PotRun.Late) && (p.PeakRail==0)==(mode==PotRun.Coordinated),"outcome");
        Console.WriteLine($"PASS {mode}: brake {p.BrakeTick} lower {p.LowerTick} rail {p.PeakRail:F1} N table {p.PeakTable:F1} N secured {p.Secured}");
        return results;
    }
    public static void Run()
    {
        Need(PotInputs.Edge(9.24)==462 && PotInputs.Edge(9.241)==463,"edge quantization");
        int count=0;
        foreach (var mode in new[]{PotRun.Coordinated,PotRun.NoGuide,PotRun.Late})
        {
            var reference=Script(mode);
            foreach(var role in new[]{Brake,Guide})
            foreach(var fps in new[]{24,30,60,144})
            {
                var pair=new PotPair(2,17,role);
                var guest=role==Brake?Guide:Brake;
                Need(!pair.Enqueue(34,2,0,0) && !pair.Enqueue(17,1,0,0) && !pair.Enqueue(17,2,1,0),"bad packet");
                Need(!pair.Enqueue(17,2,0,role==Brake?PotKeys.Brake:PotKeys.Pull),"role violation");
                bool dropped=false;
                for(int frame=0;frame<fps*23 && !pair.Host.Complete;frame++)
                {
                    int now=Math.Min(1000,frame*50/fps);
                    // Five ticks of lag with periodic stalls in the ordered stream.
                    int until=now==1000?1000:now-5-(frame%43<3?4:0);
                    while(pair.LocalNext<now && pair.LocalNext<pair.Host.Tick+16)
                    {
                        int i=pair.LocalNext;
                        Need(pair.Enqueue(0,2,i,PotInputs.For(role,PotInputs.Example(i,mode))),"local");
                    }
                    while(pair.RemoteNext<until && pair.RemoteNext<pair.Host.Tick+16)
                    {
                        int i=pair.RemoteNext;
                        Need(pair.Enqueue(pair.Guest,2,i,PotInputs.For(guest,PotInputs.Example(i,mode))),"remote");
                        Need(!pair.Enqueue(pair.Guest,2,i,0),"duplicate");
                    }
                    while(pair.Step())
                    {
                        var p=pair.Host.Read();
                        Need(reference[p.Tick-1].Equals(p),"divergence at "+p.Tick);
                        if(!dropped && p.Tick==612)
                        {
                            dropped=true;
                            pair.Detach();
                            Need(!pair.Step() && pair.Host.Paused,"missing seat");
                            pair.Attach(42);
                            Need(!pair.Enqueue(17,2,612,0),"old sender");
                        }
                    }
                }
                Need(pair.Host.Complete && dropped,"incomplete"); count++;
            }
        }
        Console.WriteLine($"PASS {count} delayed and rejoined runs, both roles, 24/30/60/144 fps, exact per-tick agreement");
    }

    // Optional actual two-process loopback exercise. TCP models an ordered link only.
    public static void Guest(int port)
    {
        using var socket=new TcpClient();
        socket.Connect(IPAddress.Loopback,port);
        socket.NoDelay=true;
        using var writer=new BinaryWriter(socket.GetStream());
        using var reader=new BinaryReader(socket.GetStream());
        foreach(var mode in new[]{PotRun.Coordinated,PotRun.SetScript})
        {
            int total=mode==PotRun.SetScript?PotInputs.SetTransfer+850:1000;
            for(int i=0;i<total;i++)
            {
                writer.Write(i);
                writer.Write((byte)PotInputs.For(Guide,PotInputs.Example(i,mode)));
                Need(reader.ReadInt32()==i+1,"ack");
            }
            Need(reader.ReadBoolean(),"remote latch");
        }
    }
    public static void Loopback()
    {
        var listener=new TcpListener(IPAddress.Loopback,0);
        listener.Start();
        try
        {
            int port=((IPEndPoint)listener.LocalEndpoint).Port;
            using var child=Process.Start(new ProcessStartInfo("dotnet") {
                ArgumentList={typeof(PairChecks).Assembly.Location,"--guest",port.ToString()}
            });
            var accept=listener.AcceptTcpClientAsync();
            Need(accept.Wait(10000),"loopback connect");
            using var socket=accept.Result;
            socket.ReceiveTimeout=5000;
            socket.NoDelay=true;
            using var reader=new BinaryReader(socket.GetStream());
            using var writer=new BinaryWriter(socket.GetStream());
            foreach(var mode in new[]{PotRun.Coordinated,PotRun.SetScript})
            {
                var pair=new PotPair(1,81,Brake,mode==PotRun.SetScript);
                for(int i=0;!pair.Host.Complete;i++)
                {
                    Need(pair.Enqueue(81,1,reader.ReadInt32(),(PotKeys)reader.ReadByte()),"socket");
                    Need(pair.Enqueue(0,1,i,PotInputs.For(Brake,PotInputs.Example(i,mode))) && pair.Step(),"step");
                    writer.Write(pair.Host.Tick);
                }
                var end=pair.Host.Read();
                writer.Write(mode==PotRun.SetScript?PotInputs.CyclePassed(end):end.Secured);
                Console.WriteLine($"PASS two .NET processes / loopback TCP / {mode} / {end.Tick} paired commands / secured={end.Secured}");
            }
            Need(child.WaitForExit(5000) && child.ExitCode==0,"guest process");

        }
        finally { listener.Stop(); }
    }
}
