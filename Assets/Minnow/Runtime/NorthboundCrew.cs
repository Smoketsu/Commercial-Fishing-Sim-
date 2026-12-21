using System;
using Unity.Collections;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Pots
{
    // Dedicated two-seat LAN drill. No shared Sea Trial network or save types.
    public sealed class NorthboundCrew : MonoBehaviour
    {
        const string Orders = "NB20/inputs/3", States = "NB20/pose/3";
        const string Receipt="NB20/result/3";
        const int Port=7820;
        public TextAsset vessel;
        public Material paint;
        NorthboundDeck deck;
        NetworkManager net;
        PotPair pair;
        PotKeyboard keys;
        PotCapture capture;
        PotRun run;
        PotStation local;
        ulong remote;
        int generation, next, lastSent, serial, received;
        bool started, server, playing, ready;
        string address="127.0.0.1", message="Choose a station";
        CrabHaulHost.Pose pose;
        float pulse;
        struct State : INetworkSerializeByMemcpy
        {
            public CrabHaulHost.Pose Pose;
            public int Serial, Mode, Station;
        }

        void Start()
        {
            var args=Environment.GetCommandLineArgs();
            auto=Array.IndexOf(args,"-nbAuto")>=0;
            fullSuite=Array.IndexOf(args,"-nbCycle")>=0;
            deadline=Now+(fullSuite?480:300);
            if (vessel==null || paint==null) { message="R6 missing. Regenerate the scene."; if(auto) MarkExit(false,message); return; }
            Application.runInBackground=true;
            deck = gameObject.AddComponent<NorthboundDeck>();
            deck.Load(vessel,paint);
            pose=new CrabHaulHost(0,true).Read();
            keys = new PotKeyboard();
            ready=true;
            int index=Array.IndexOf(args,"-nbJoin");
            if(index>=0) { if(index+1<args.Length && !args[index+1].StartsWith("-")) address=args[index+1]; Connect(false); }
            else if(Array.IndexOf(args,"-nbHost")>=0) Connect(true);
        }
        void Connect(bool asHost)
        {
            if (started || !ready) return;
            server=asHost;
            if(capture==null) capture=new PotCapture(server);
            var go=new GameObject("Northbound NGO / practice only");
            var transport=go.AddComponent<UnityTransport>();
            net=go.AddComponent<NetworkManager>();
            net.NetworkConfig=new NetworkConfig {
                NetworkTransport=transport, EnableSceneManagement=false, ProtocolVersion=203,
                TickRate=50, ConnectionApproval=true
            };
            transport.SetConnectionData(server ? "127.0.0.1" : address,Port,server ? "0.0.0.0" : null);
            net.ConnectionApprovalCallback=Approve;
            net.OnClientConnectedCallback+=Joined;
            net.OnClientDisconnectCallback+=Left;
            started=server ? net.StartHost() : net.StartClient();
            if (!started) { message="Could not start transport"; Destroy(go); if(auto) MarkExit(false,message); return; }
            net.CustomMessagingManager.RegisterNamedMessageHandler(Orders,OnKeys);
            net.CustomMessagingManager.RegisterNamedMessageHandler(States,OnState);
            net.CustomMessagingManager.RegisterNamedMessageHandler(Receipt,OnReceipt);
            Debug.Log("NB20 ready "+(server?"host":"client"));
            message=server ? "Waiting for the second player" : "Connecting";
        }
        void Approve(NetworkManager.ConnectionApprovalRequest req,NetworkManager.ConnectionApprovalResponse res)
        {
            res.Approved=req.ClientNetworkId==0 || remote==0;
            res.CreatePlayerObject=false;
            res.Pending=false;
        }
        void Joined(ulong id)
        {
            if (!server) { joins++; message="Joined. Waiting for host."; return; }
            if (id==0) return;
            if (remote!=0) { net.DisconnectClient(id); return; }
            remote=id; joins++; actionAt=Now+1.5;
            if (pair!=null && !pair.Host.Complete && pair.Guest==0)
            {
                pair.Attach(id); resumes++;
                StartClock(pair.Host.Tick);
                Broadcast();
            }
            else message="Crew connected. Host selects a run.";
        }
        void Left(ulong id)
        {
            if (!server)
            {
                if(!rejoining) drops++; playing=false;
                message="Disconnected. Restart this client to rejoin.";
                return;
            }
            if (id==0 || id!=remote) return;
            remote=0; drops++;
            if (pair!=null && !pair.Host.Complete) pair.Detach();
            playing=false;
            message="Waiting for replacement. Trial paused.";
        }
        void StartClock(int tick)
        {
            if(!server && tick>0 && tick<pose.EndTick) resumes++;
            next=tick; reply=false;
            keys.Begin(tick);
            playing=tick<pose.EndTick;
            message="Connected";
            pulse=0;
        }
        void Begin(PotRun mode)
        {
            if (!server || remote==0) return;
            pair=new PotPair(++generation,remote,local,mode==PotRun.SetScript || mode==PotRun.SetLive);
            run=mode;
            pose=pair.Host.Read();
            serial=lastSent=0;
            StartClock(0);
            Broadcast();
        }

        void OnKeys(ulong sender,FastBufferReader reader)
        {
            if (!server || pair==null || sender!=remote || sender==0 || reader.Length-reader.Position!=12) return;
            reader.ReadValueSafe(out int epoch);
            reader.ReadValueSafe(out int tick);
            reader.ReadValueSafe(out int value);
            if (value<0 || value>7) return;
            pair.Enqueue(sender,epoch,tick,(PotKeys)value);
        }
        void OnState(ulong sender,FastBufferReader reader)
        {
            if (server || sender!=NetworkManager.ServerClientId) return;
            reader.ReadValueSafe(out State s);
            var p=s.Pose;
            if (p.Generation<generation || (generation==p.Generation && s.Serial<=received)) return;
            if (p.Generation>generation)
            {
                generation=p.Generation;
                run=(PotRun)s.Mode;
                local=(PotStation)s.Station;
                pose=p;
                StartClock(p.Tick);
            }
            received=s.Serial;
            pose=p;
            Finish();
        }
        void Broadcast()
        {
            if (remote==0) return;
            pose=pair.Host.Read();
            State packet=new State { Pose=pose,Serial=++serial,Mode=(int)run,Station=1-(int)local };
            using(var w=new FastBufferWriter(512,Allocator.Temp))
            {
                w.WriteValueSafe(packet);
                net.CustomMessagingManager.SendNamedMessage(States,remote,w,NetworkDelivery.ReliableSequenced);
            }
            lastSent=pose.Tick;
            pulse=Time.unscaledTime+.25f;
        }
        void Send(int tick,PotKeys command)
        {
            using(var w=new FastBufferWriter(16,Allocator.Temp))
            {
                w.WriteValueSafe(generation);
                w.WriteValueSafe(tick);
                int value=(int)command;
                w.WriteValueSafe(value);
                net.CustomMessagingManager.SendNamedMessage(Orders,NetworkManager.ServerClientId,w,NetworkDelivery.ReliableSequenced);
            }
        }
        void Finish()
        {
            if (!pose.Done || !playing) return;
            playing=false;
            message=pose.Secured?"Secured":"Unsecured";
            Debug.Log($"NB20 {run} {local} generation {generation} tick {pose.Tick} brake {pose.BrakeTick} lower {pose.LowerTick} rail {pose.PeakRail:F1} table {pose.PeakTable:F1} secured {pose.Secured}");
        }
        // Unattended checks use the same named messages as the keyboard path.
        bool fullSuite;
        int RunCount => fullSuite ? 2 : 4;
        bool auto, rejoining, leftLoaded, exiting, reply;
        int runs, joins, drops, finalCode, resumes;
        double deadline, actionAt, exitAt;
        static double Now => Time.realtimeSinceStartupAsDouble;
        void MarkExit(bool pass, string why)
        {
            if(exiting) return;
            exiting=true;
            finalCode=pass ? 0 : 1;
            exitAt=Now+(server?2.0:1.0);
            Debug.Log($"{(pass?"PASS":"FAIL")} NB20 {(server?"host":"client")} tick={pose.Tick} runs={runs} mode={run} joins={joins} drops={drops} resumed={resumes} rail={pose.PeakRail:F1} table={pose.PeakTable:F1} secured={pose.Secured} {why}");
        }
        void OnReceipt(ulong sender,FastBufferReader reader)
        {
            if(!auto || exiting || (server ? sender!=remote : sender!=0)) return;
            reader.ReadValueSafe(out State result);
            if(result.Pose.Generation!=generation || !result.Pose.Done) return;
            if(server)
            {
                if(sender!=remote || result.Mode!=(int)run || runs>=generation) return;
                if(!pose.Equals(result.Pose) || !PassRun()) { MarkExit(false,"end state diverged"); return; }
                runs++;
                using(var w=new FastBufferWriter(512,Allocator.Temp))
                {
                    w.WriteValueSafe(result);
                    net.CustomMessagingManager.SendNamedMessage(Receipt,remote,w,NetworkDelivery.ReliableSequenced);
                }
                if(runs==RunCount) MarkExit(true,"all end states matched");
                else actionAt=Now+1.3;
            }
            else if(sender==0 && result.Pose.Equals(pose) && runs<generation)
            {
                runs++;
                if(runs==RunCount) MarkExit(PassRun(),"server confirmed results");
            }
        }
        bool PassRun()
        {
            if(fullSuite)
            {
                bool counts=generation==1 ? joins==1 && drops==0 && resumes==0 :
                                           joins==2 && drops==1 && resumes==1;
                return counts && run==PotRun.SetScript && PotInputs.CyclePassed(pose);
            }
            if (pose.Id!=3 || pose.Tick!=1000 || pose.LowerTick!=PotInputs.Release) return false;
            if (generation==4 && (joins!=2 || drops!=1 || resumes!=1)) return false;
            if (run==PotRun.Late) return !pose.Secured && pose.PeakRail>0 && pose.BrakeTick==PotInputs.LateBrake;
            return pose.Secured && pose.Seated && pose.BrakeTick==PotInputs.Brake &&
                (run==PotRun.NoGuide ? pose.PeakRail>0 : pose.PeakRail==0);
        }
        System.Collections.IEnumerator Reconnect()
        {
            rejoining=true; leftLoaded=true; playing=false; drops++;
            net.Shutdown();
            double timeout=Now+6;
            while(net && (net.IsListening || net.ShutdownInProgress) && Now<timeout) yield return null;
            if(!net || net.IsListening || net.ShutdownInProgress) { MarkExit(false,"shutdown timeout"); yield break; }
            net.OnClientConnectedCallback-=Joined;
            net.OnClientDisconnectCallback-=Left;
            
            Destroy(net.gameObject);
            yield return new WaitForSecondsRealtime(2);
            generation=received=0;
            started=false;
            rejoining=false;
            Connect(false);
        }
        void AutoDrive()
        {
            if(exiting) { if(Now>=exitAt) Application.Quit(finalCode); return; }
            if(Now>deadline){MarkExit(false,"timeout");return;}
            if (!started || rejoining) return;
            if(server)
            {
                if(remote!=0 && runs==generation && !playing && Now>=actionAt && runs<RunCount)
                {
                    if(fullSuite)
                    {
                        local=runs==0 ? PotStation.Brake : PotStation.Guide;
                        Begin(PotRun.SetScript);
                        return;
                    }
                    local=runs==3 ? PotStation.Guide : PotStation.Brake;
                    Begin(runs==1 ? PotRun.NoGuide : runs==2 ? PotRun.Late : PotRun.Coordinated);
                }
                return;
            }
            bool disconnect=fullSuite ?
                generation==2 && pose.Phase==SetPhase.Hauling && pose.Tension>1200 && pose.U> -17 :
                generation==4 && pose.Tick>=540 && pose.Tick<600 && pose.Braking && pose.Tension>0;
            if(disconnect && !leftLoaded)
            {
                StartCoroutine(Reconnect());
                return;
            }
            if(!playing && pose.Done && generation==runs+1 && !reply)
            {
                if(!PassRun()){ MarkExit(false,"unexpected landing or reconnect"); return; }
                reply=true;
                using(var w=new FastBufferWriter(512,Allocator.Temp))
                {
                    var state=new State{Pose=pose,Mode=(int)run};
                    w.WriteValueSafe(state);
                    net.CustomMessagingManager.SendNamedMessage(Receipt,0,w,NetworkDelivery.ReliableSequenced);
                }
            }
        }
        void Update()
        {
            if(auto) AutoDrive();
            if(!ready || rejoining || exiting) return;
            var k=Keyboard.current;
            if(!auto && started && server && remote!=0 && k!=null)
            {
                if (k.tabKey.wasPressedThisFrame && !playing) local=(PotStation)(1-(int)local);
                if (k.rKey.wasPressedThisFrame) Begin(PotRun.SetLive);
                if (k.digit4Key.wasPressedThisFrame) Begin(PotRun.SetScript);
                if (k.hKey.wasPressedThisFrame) Begin(PotRun.Live);
                if (k.digit1Key.wasPressedThisFrame) Begin(PotRun.Coordinated);
                if (k.digit2Key.wasPressedThisFrame) Begin(PotRun.NoGuide);
                if (k.digit3Key.wasPressedThisFrame) Begin(PotRun.Late);
            }
            if(playing)
            {
                // Keep a bounded lead over acknowledged host motion. Neither side
                // can advance a tick with a guessed or repeated partner command.
                int limit=Math.Min(pose.EndTick,pose.Tick+16);
                if(keys.Due>limit+8) keys.Begin(next);
                int due=Math.Min(limit,keys.Due);
                while(next<due)
                {
                    var v=PotInputs.For(local,(run==PotRun.Live || run==PotRun.SetLive) ? keys.Sample(next) : PotInputs.Example(next,run));
                    if(server) { if(!pair.Enqueue(0,generation,next,v)) break; }
                    else Send(next,v);
                    next++;
                }
                if(server)
                {
                    while(pair.Step()) { }
                    if(lastSent!=pair.Host.Tick || Time.unscaledTime>=pulse) Broadcast();
                    Finish();
                }
            }
            if(pose.Phase!=lastPhase || pose.Generation!=seen)
            {
                seen=pose.Generation; lastPhase=pose.Phase;
                Debug.Log($"NB20 phase {pose.Phase} run={seen} pot={pose.Id} tick={pose.Tick} S={pose.S:F3} U={pose.U:F3} scope={pose.Paid:F2}");
            }
            deck.Show(pose,local);
            capture?.Record(pose,local,run);
        }
        int seen=-1;
        SetPhase lastPhase;
        string Hint()
        {
            bool op=local==PotStation.Brake;
            switch(pose.Phase)
            {
                case SetPhase.Ready:
                case SetPhase.Tilting:
                    return op ? (pose.Clear ? "Hold SPACE to tilt until release" : "Wait for deck clearance") :
                        "Hold F to confirm clear until release";
                case SetPhase.Rolling: return "Stops open. Stand clear of line.";
                case SetPhase.Released:
                case SetPhase.Sinking:
                case SetPhase.Settling: return "Release controls. Watch the marker.";
                case SetPhase.Set:
                case SetPhase.Casting:
                case SetPhase.Recovering: return op ? "Wait for the line in the block" : "Hold F to cast and pull the marker";
                case SetPhase.Feeding: return op ? "Wait for the gate" : (pose.Feed>0 ? "Feeding line" : "Release F and tap E to feed line");
                case SetPhase.Gate: return "Gate closing";
                case SetPhase.Power:
                case SetPhase.Hauling: return op ? "Hold SPACE to haul" : "Watch line tension";
                case SetPhase.Secured: return "Pot 003 secured";
                default:
                    int i=pose.Tick-pose.TransferAt;
                    if(op)
                    {
                        if(pose.LowerTick>=0) return "Lowering";
                        if(pose.BrakeTick>=0) return i<579 ? $"Hold brake   release in {(579-i)*.02:F1}s" : "Release SPACE to lower";
                        return i<312 ? $"Hands off   brake in {(312-i)*.02:F1}s" : "Hold SPACE now";
                    }
                    if(pose.Seated) return "Tap E to latch";
                    return i<451 ? $"Guide in {(451-i)*.02:F1}s" : i<503 ? "Hold F to guide" : "Release F and wait for both feet";
            }
        }
        void OnDestroy()
        {
            keys?.Dispose();
            capture?.Dispose();
            if(!net) return;
            net.OnClientConnectedCallback-=Joined;
            net.OnClientDisconnectCallback-=Left;
            if (net.IsListening) net.Shutdown();
            Destroy(net.gameObject);
        }
        void OnGUI()
        {
            GUI.matrix=Matrix4x4.Scale(Vector3.one*Mathf.Clamp(Mathf.Min(Screen.width/1024f,Screen.height/600f),.7f,2.2f));
            GUI.Box(new Rect(12,12,674,112),"NORTHBOUND    /    003    /    "+message);
            if (!started && ready)
            {
                if (GUI.Button(new Rect(25,51,140,39),"Host LAN")) Connect(true);
                address=GUI.TextField(new Rect(190,51,232,39),address);
                if (GUI.Button(new Rect(433,51,143,39),"Join crew")) Connect(false);
            }
            else
            {
                if(pose.Phase!=SetPhase.HaulOnly)
                {
                    string who=local==PotStation.Brake?"Winch":"Deckhand";
                    string control=run==PotRun.SetScript?"SCRIPTED":"MANUAL";
                    GUI.Label(new Rect(24,36,657,24),$"{(server?"HOST":"CLIENT")}   {who}   {control}   {pose.Phase}    {pose.Tick*.02:F2}s    C camera");
                    GUI.Label(new Rect(24,62,657,24),$"{Hint()}    Line {pose.Paid:F1} m    {pose.Tension:F0} N");
                    GUI.Label(new Rect(24,87,657,24),$"Tick {pose.Tick}   Bottom depth 21 m   Rail {pose.PeakRail:F0} N   Secured {pose.Secured}");
                    GUI.matrix=Matrix4x4.identity;
                    return;
                }
                string help=local==PotStation.Brake ? "SPACE brake / release to lower" : "F guide / E latch when seated";
                GUI.Label(new Rect(24,36,657,24),$"{(server?"HOST":"CLIENT")}    {local}    {run}    {pose.Tick*.02:F2} s    {help}    C camera");
                GUI.Label(new Rect(24,62,657,24),$"Brake {pose.Braking}    Guide {pose.GuideLoad:F0} N    Seated {pose.Seated}    Secured {pose.Secured}    Rail peak {pose.PeakRail:F0} N");
                GUI.Label(new Rect(24,87,657,24),server ? "R set + haul    4 scripted set    Tab swap    H haul only    1–3 haul tests" :
                    $"Host controls start   /   Tick {pose.Tick}    Table peak {pose.PeakTable:F0} N");
            }
            GUI.matrix=Matrix4x4.identity;
        }
    }
}
