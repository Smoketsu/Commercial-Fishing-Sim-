using System;
using System.Collections.Generic;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Unity.Networking.Transport.Relay;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
namespace Minnow
{
    public sealed partial class SeaTrial : MonoBehaviour
    {
        public static SeaTrial Active {get;private set;}
        public NetworkManager net;
        public UnityTransport transport;
        public Vessel vessel;
        public Ocean ocean;
        public ShipView view;
        public Camera eyes;
        public InletView inlet;

        readonly Watch sim=new Watch();
        readonly InputWindow[] streams=new InputWindow[6];
        readonly Command[] commands=new Command[6], history=new Command[128];
        CrewPeer local;
        Frame previous;                 // The boat of the last tick, where the next one starts. Between ticks vessel.Pose is already a step ahead, up to 9 cm. Something let go from there could start inside a wall and hang in the air.
        Frame predictionHull;
        Snapshot latest,older,display;
        Snapshot shownFrom;       // The update that display started from. The host's is always older.
        Frame shownHull;          // The boat in the update that display leads to.
        float shownShare;         // How far display is from it to the next one, 0 to 1. Up to 2.5 on a guest whose next one is late, more if the two are only a tick apart.
        Playback<Snapshot> playback=new Playback<Snapshot>(); // Guest: the host's updates, shown at an even pace.
        Sailor predicted;
        int tick,epoch,sequence;
        float received,correction,peak;
        V smoothing;
        string status="Ready";
        bool running;
        VesselEvidence evidence;
        bool evidenceStarted;
        bool outdated; // This scene lacks models the game needs, so the game never started.
        ulong Me=>net.LocalClientId+1;

        // Raise the matching number whenever a struct sent over the network changes layout, a new Mode is added, a rule that
        // guests predict changes, such as where people can walk in port, or a region or offer changes, because every player
        // works those out alone.
        // This is the only place that sets it. The scene generator reads it from here.
#if MINNOW_COMMERCIAL
        public const ushort Protocol=679;
#else
        public const ushort Protocol=678;
#endif
        public const ushort NetPracticeProtocol=680;
        public const ushort LinePracticeProtocol=681;
        public const ushort TestProtocol=682; // Test companies. Raise it with either number above.
        public const ushort NetFishingProtocol=683;
        public const ushort HeronPracticeProtocol=684;
        public const ushort NorthboundPracticeProtocol=685;
        public const ushort SquidPracticeProtocol=687;
        public const ushort TunaPracticeProtocol=688;
        public const ushort GillPracticeProtocol=689;

        void Awake()
        {
            string missing=view.MissingGear() ?? (inlet && inlet.Outdated?"the quay workers' newest parts":null); // What this scene was generated without.
            if(missing!=null)
            {
                outdated=true;enabled=false;                     // Also stops this component's updates and screens.
                gameObject.AddComponent<OldScene>();
                Debug.LogError("Generate Sea Trial again. This scene has no "+missing+".");
                return;
            }
            Active=this;Deck.Use(Boat.TinMinnow);Region.Use(RegionId.GullInlet);
            Application.runInBackground=true;
            sim.Log=Debug.Log;
            PrepareDial();PrepareRepairs();PrepareGlyphs();PrepareKeys();
            Time.fixedDeltaTime=Motor.Dt;
            net.NetworkConfig.ProtocolVersion=Protocol;
            net.NetworkConfig.ConnectionApproval=true;
            net.ConnectionApprovalCallback=Approve;
            net.OnClientDisconnectCallback+=Disconnected;
            vessel.Struck=HullStruck;
            ocean.Set(0,1,0);
            vessel.ResetAtSea(false);
            CacheLimbs();PrepareContacts();PrepareSpray();LoadComfort();PrepareGraphics();ReadDeckOptions();PrepareDeckSound();PrepareEngineering();PrepareProfile();
            evidence=VesselEvidence.Open(this,false);
#if !MINNOW_NO_TEST_MENU
            gameObject.AddComponent<TestMenu>().trial=this;
#endif
            allowPranks=PlayerPrefs.GetInt("minnow.pranks",1)!=0;
            PrepareMenu();PrepareAhead();
        }
        void OnEnable()=>Keys.On();
        void OnDisable()=>Keys.Off();
        // Shown in place of the game when the scene is too old for it.
        sealed class OldScene : MonoBehaviour
        {
            void OnGUI()=>GUI.Box(new Rect(Screen.width/2f-230,Screen.height/2f-40,460,80),
                "\nThis scene is older than the game.\nGenerate Sea Trial again.");
        }
        void OnDestroy()
        {
            if(outdated)return;                                  // Nothing was set up.
            LampGlow.Draw(false);                                // Practice scenes have no graphics levels.
            evidence?.Dispose();
            RemoveVices();RemoveSki();RemoveTrail();RemoveTuning();RemoveLookout();RemoveJunk();RemoveNet();RemoveLine();RemoveSquid();RemoveTuna();RemoveGill();RemoveIce();iceCoast?.Dispose();IceScenery.Forget();NeedleView.Forget();BellPractice.Forget();ShelfView.Forget();SoundingView.Forget();NoioView.Forget();Deck.Use(Boat.TinMinnow);Region.Use(RegionId.GullInlet);
            DisposeEngineering();ClearChart();if(marine) Destroy(marine);if(sonarScreen)Destroy(sonarScreen);
            if (Active==this) Active=null;

            ResetComms();
            ClearPresence();DisposeSpray();
            if(rainMesh) Destroy(rainMesh);
            DisposeDial();DisposeRepairs();DisposeGlyphs();DisposeMenu();
            if (net!=null) net.OnClientDisconnectCallback-=Disconnected;
            Unlock();
        }
        void Approve(NetworkManager.ConnectionApprovalRequest req, NetworkManager.ConnectionApprovalResponse res)
        {
            res.Approved=net.ConnectedClientsIds.Count<6 && ApproveSeat(req.ClientNetworkId,req.Payload);
            res.CreatePlayerObject=res.Approved;
            res.Pending=false;
            if (!res.Approved) res.Reason=company!=null?company.Refusal:Payday.Full;
        }
        public Snapshot Latest => latest;
        public void HostTrial() {if(Busy)return;dynamicPractice=false;Connect(true);}
        string testSeed="83";
        int practiceSeed;
        void DynamicTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;Connect(true);
        }
        public void HostCompany(string slot)
        {
            if(net.IsListening || Busy)return;                    // The start under way keeps its own save.
            slotName=slot;
            Connect(true,true);
        }
        // payday: play the company save. netRig, lineRig: the practice kit to fit, at most one. catching: net practice with fish.
        // boat: the bigger boat to practise with. It brings its own gear.
        // route: the way through Unity Relay, filled in by Dial. Null at first, and always null on a direct connection.
        void Connect(bool host,bool payday=false,bool netRig=false,bool lineRig=false,bool catching=false,Boat boat=Boat.TinMinnow,
            RelayServerData? route=null,bool squid=false,bool tunaRods=false,bool gillnet=false)
        {
            if (net.IsListening || Busy) return;
            pending=null;                                         // A board clicked just before must not start a second trip.
            bool direct=host ? !online : JoinCode.IsAddress(address); // Straight to the host's IPv4 address, without Unity's servers.
            ushort udp=0; // The port typed for hosting or for joining. Only a direct connection uses it.
            if (direct && (!ushort.TryParse(host?port:joinPort,out udp) || udp==0)) {status="Invalid port";return;}
            string code=host || direct ? null : JoinCode.Read(address); // The guest's join code.
            if (code=="") {status="That is not a join code or an IPv4 address. Check it with the host.";return;}
            if (!direct && route==null)
            {
                bool test=testRequest,ice=iceRequest; // The start buttons clear these before the answer arrives, so put them back for the second call.
                Dial(code,found=>
                {
                    testRequest=test;iceRequest=ice;
                    try{Connect(host,payday,netRig,lineRig,catching,boat,found,squid,tunaRods,gillnet);}
                    finally{testRequest=iceRequest=false;}
                });
                return;
            }
            joinCode="";
            // Standalone profiling uses only practice. Do not rewrite player identity or saves.
            if(evidence==null){if(!PreparePort(host,payday))return;}
            else if(payday)return;
            ConfigureRig(payday?RailKit.None:netRig?RailKit.Net:lineRig?RailKit.Longline:squid?RailKit.Squid:tunaRods?RailKit.Tuna:gillnet?RailKit.Gill:boat!=Boat.TinMinnow?RailKit.Drum:RailKit.None,catching,boat);
            ClearPresence();hand=null; // The deckhand of an earlier game stays behind there.
            if(oceanMode!=0)SetOceanMode(0);
            ocean.ReleaseClock();
            returnClock=default;skipReturn=false;
            ClearPower();local=null; CancelPass(); latest=older=display=default; predicted=default;playback=new Playback<Snapshot>();
            activeGesture=0;pendingPerson=0;askedAt=-9;eyeHeight=1.63f;
            sim.SetPranks(allowPranks);
            ClearChart();sim.Reset(); Array.Clear(sim.Crew,0,6); Array.Clear(history,0,128);
            RemoveVices();RemoveSki();RemoveTrail();RemoveTuning();RemoveLookout();RemoveJunk();
            towSeen=default;towIdle=1000;keelTick=-1;looseTrip=-1; // Trips count from 0 again, so mugs that broke before go back to their places.
            sequence=tick=epoch=0; peak=correction=0; smoothing=V.Zero; exterior=false;
            jump=false; yaw=pitch=0; wasLocal=true;
            string bind="0.0.0.0";
#if DEVELOPMENT_BUILD
            if(testCrew!=null || groundsCrew!=null || lineDrill!=null || netCrew!=null || shipDrill!=null || crabDrill!=null || iceDrill)bind="127.0.0.1";
#endif
            // The last of these two calls decides whether the transport goes direct or through the relay.
            if(route.HasValue)transport.SetRelayServerData(route.Value);
            else transport.SetConnectionData(host ? "127.0.0.1" : address,udp,host ? bind : null);
#if DEVELOPMENT_BUILD
            // A scripted test host accepts players from this PC only.
            if(testCrew!=null && host)transport.ConnectionData.ServerListenAddress="127.0.0.1";
#endif
            tutorial=null;
            if(company!=null) Moor(false);
            else if(host)StartPractice(asked);
            else {vessel.ResetAtSea(false);previous=vessel.Pose;}
#if DEVELOPMENT_BUILD
            if(host && netScript)transport.SetConnectionData("127.0.0.1",udp,"127.0.0.1");
#endif
            status="Connecting..."; // Before the start: a host is aboard, and its status "Connected", when StartHost returns.
            running=host ? net.StartHost() : net.StartClient();
            if(running)RegisterPower();
            else RemoveIce(); // Puts Gull Inlet back behind the start menu.
            if(!running)status=host && direct ? $"Could not host on port {udp}. Is the game already open on this PC? Close it or change the port." : // A taken port is the usual cause.
                "Could not connect. Check your internet connection and try again.";
        }
        void Disconnected(ulong client)
        {
            if (net.IsServer) ExitSeat(client);
            if (status!=NoNorthbound && status!=HostNorthbound && (client==net.LocalClientId || !net.IsServer && client==NetworkManager.ServerClientId))
            {
                // The host's reason can get lost on the way, and this can run twice. Without one, the last clear message stays.
                if(!string.IsNullOrEmpty(net.DisconnectReason))status=net.DisconnectReason;
                else if(status=="Connecting...")status=Payday.NoAnswer;
                else if(status=="Connected")status="Disconnected";
            }
        }
        readonly List<CrewPeer> crew=new List<CrewPeer>();       // Everyone aboard, on every computer.
        // Dresses each crew place as the player in it chose. Alone, that is whoever is at this computer.
        void DressCrew()
        {
            for(int i=0;i<6;i++)
            {
                ulong id=display.At(i).Id;                       // Who is in this place, or 0.
                if(id==0)continue;
                CrewPeer found=null;                             // The connection of whoever is in this place.
                foreach(var peer in crew)if(peer.Key==id){found=peer;break;}
                view.Wear(i,found ? found.Look.Value:id==Me ? CrewWardrobe.Mine:0);
            }
        }
        public void Register(CrewPeer peer)
        {
            if (net.IsServer)
            {
                if (!peer.IsOwner)
                {
                    sim.Leave(PracticeId);
                    if(oceanMode!=0)SetOceanMode(0);
                }
                int slot=sim.Join(peer.Key);
                if (slot<0 || !BoardSeat(peer,slot)) {sim.Leave(peer.Key);net.DisconnectClient(peer.OwnerClientId);return;}
                streams[slot]=new InputWindow();
                if(peer.IsOwner)StandPlayer();
            }
            crew.Add(peer);
            if (peer.IsOwner) {local=peer; menu=false; Lock();status="Connected";}
        }
        public void Unregister(CrewPeer peer)
        {
            crew.Remove(peer);
            if (net.IsServer) ExitSeat(peer.OwnerClientId);
            if (peer==local) {ClearPresence();ClearChart();ResetComms();local=null; Unlock();}
        }
        public void Receive(ulong id,InputPacket packet)
        {
            int i=sim.Find(id);
            if (i<0) return;
            streams[i].Push(packet.A); streams[i].Push(packet.B); streams[i].Push(packet.C);
        }
        public void Use(ulong id,ActionKey action)
        {
            if(AtQuay){QuayAction(id,action);return;}
            if(action==ActionKey.Shoo){Shoo(id);return;}
            if(action==ActionKey.DropAnchor && company!=null && company.Book.Tied)return;
            if (net.IsServer && Sailing && (company==null || (action!=ActionKey.Respawn && action!=ActionKey.Overboard))) sim.Act(sim.Find(id),action,previous);
        }
        public void HandleTote(ulong id,ToteAction action,int revision,(float Yaw,float Pitch)? aim=null)
        {
            if (net.IsServer && Sailing) sim.HandleTote(id,action,revision,previous,aim);
        }
        public void HandleFish(ulong id,FishAction action,int rail,int revision)
        {
            if(net.IsServer && Sailing) sim.FishRequest(id,action,rail,revision,vessel.Pose);
        }
        void ResetTrial()
        {
            if (!net.IsHost || company!=null || returnClock.Active) return;
            if(sim.Risk.Enabled!=0) ocean.Set(0,1,0);
            ClearPower();sim.Leave(PracticeId); sim.Reset();
            StartPractice(tutorial?.Kind); // A tutorial starts over.
            ocean.Settle();
            epoch++;
        }
        void FixedUpdate()
        {
            if (!running || !net.IsListening || net.ShutdownInProgress || local==null || !local.IsSpawned) return;
            var cmd=evidence==null?ReadCommand(++sequence):new Command{Seq=++sequence,Yaw=yaw,Pitch=pitch};
            history[sequence%128]=cmd;
            var packet=new InputPacket{A=history[(sequence+126)%128],B=history[(sequence+127)%128],C=cmd};
            if (net.IsHost) Receive(Me,packet);
            else
            {
                if(latest.DayClock!=0 && (board==null || board.Revision<latest.BookRevision) &&
                    Time.unscaledTime>=nextReportRequest)
                {
                    local.RequestReportRpc();
                    nextReportRequest=Time.unscaledTime+1;
                }
                local.MoveRpc(packet);
                if (predicted.Id!=0 && latest.DayClock>=-1 && !latest.RecoveryClock.Active) {skiFrom=predicted.Pos;Predict(cmd);}
                PredictShip();
                return;
            }

            for(int i=0;i<6;i++) commands[i]=sim.Crew[i].Id!=0 ? streams[i].Take() : default;
            StepRaid(); // May end the day, which moves the hull.
            Frame pose=vessel.Pose;
            StepSlap(previous); // The crew still stand where the hull was last tick.
            if(returnClock.Active)
            {
                AdvanceReturn();
                pose=vessel.Pose;
            }
            else if(Sailing)
            {
                if(company!=null)
                {
                    int lines=company.Book.Lines;
                    company.Observe(pose,sim.DockRank);
                    if(lines!=company.Book.Lines) publish=true;
                }
                sim.BuyerQuay=company!=null;
                RunBoard();
                StowLine(false);StowHaul(false);StowSquid(false);StowTuna(false);StowGill(false);StowShip(); // Full boxes only. StowLast closes part-full ones once the day is over.
                FreezeTrip();
                StepHand(pose);
                sim.Tick(commands,previous,pose,ocean);
                StepJunk(previous,pose);
                StepLine(pose);StepHaul(pose);StepSquid(pose);StepTuna(pose);StepGill(pose);StepTutorial(pose);
                previous=pose;
                SetFront();
                if(company==null && sim.Risk.End!=Loss.None)
                {
                    ReturnDrill(ReturnKind.Sinking);
                    pose=vessel.Pose;
                }
                else if(company!=null && company.Tick(sim.Fishing,sim.Risk.End,stowLast??=StowLast))
                {
                    PortTransition(TripStage.Sailing);
                    pose=vessel.Pose;
                }
                else if(Sailing)
                {
                    if(company!=null && company.Book.Tied)
                    {
                        sim.DropPath(PathEnd.Stopped);
                        sim.RaiseAnchor();sim.Risk.Auto=0;sim.Throttle=sim.Rudder=0;
                        vessel.HoldLines(company.TiePoint);
                    }
                    if(sim.Kraken.Carries)
                    {
                        var (place,turn)=sim.Kraken.Path(sim.Kraken.Aloft); // Where the kraken has her after this tick.
                        vessel.Carry(place,turn);
                    }
                    else
                    {
                        vessel.Drive(sim,ocean);KeepOffShoals(pose);
                        if(sim.Kraken.Stage==KrakenStage.Grip)vessel.HoldLines(Fishery.Flat(sim.Kraken.From));
                        if(sim.NetRig!=null && sim.NetRig.Count>0)
                            vessel.body.AddForceAtPosition(sim.NetRig.Reaction.U(),pose.World(NetGear.Roller).U());
                        LoadLine(pose);LoadHaul(pose);LoadSquid(pose);LoadTuna(pose);LoadGill(pose);PullTow(pose);
                    }
                }
                else if(company.Frozen) vessel.body.isKinematic=true;
            }
            else if(AtQuay)WalkQuay(pose);
            if(company?.Book.Trade!=null && board?.Revision!=company.Book.Revision)publish=true;
            PublishBoard();
            if(AtQuay)pose=vessel.Pose; // Buying the Blue Heron just moved the hull and the crew together.
            var c=sim.Crew;
            var snap=new Snapshot{Tick=++tick,Risk=sim.Risk,RecoveryClock=returnClock,Epoch=epoch,Hull=pose,Sea=(byte)ocean.SeaState,
                BookRevision=company?.Book.Revision??0,BookGeneration=(byte)(company?.Book.Generation??0),Panel=sim.Readings,
                DayClock=company==null ? 0:company.Frozen ? -2:Sailing ? company.Left:-1,
                Gain=ocean.Gain,Weather=(byte)ocean.Weather,OceanTime=ocean.water.simulationTime,
                Anchored=sim.Anchored,Pilot=sim.Pilot,Pranks=(byte)(sim.Pranks ? 1:0),Throttle=sim.Throttle,Rudder=sim.Rudder,Cargo=sim.Cargo,
                Hatch=(byte)(sim.HatchOpen ? 1:0),Ice=(byte)(sim.IceOpen ? 1:0),
                Support=vessel.Support,Lamp=(byte)((sim.Lamp ? Snapshot.LampLit:0)|(sim.Horn ? Snapshot.HornOn:0)),Line=sim.Line,Box=sim.Box,Fishing=sim.Fishing,
                A=c[0],B=c[1],C=c[2],D=c[3],E=c[4],F=c[5]};
            Accept(snap);
            if (tick%2==0) local.WorldRpc(snap);
            SharePlot();
            ShareNet();
            ShareLine();
            ShareHaul();
            ShareSquid();
            ShareTuna();
            ShareGill();
            ShareThreat();
            ShareKraken();
            ShareRaid();
            ShareShip();
            ShareBlows();
            ShareIce();
            ShareTow();
            ShareTuning();
            ShareLookout();
            ShareJunk();
            ShareLoose();
            ShareVices(pose);
        }

        void Predict(Command cmd)
        {
            if(latest.DayClock==-1){Quayside.Step(ref predicted,cmd,latest.Hull,ocean,Quayside.OnShow(board));return;}
            Frame next=predictionHull.Advance(Motor.Dt);
            Motor.Step(ref predicted,cmd,predictionHull,next,ocean,latest.Cargo,latest.Box.Owner==predicted.Id || latest.Fishing.Hold.Carrier==predicted.Id,Rigged);
            if(predicted.Mode==Mode.Swim) predicted.Pos=InletShore.Swimmer(predicted.Pos,next,latest.DayClock>0);
            if(predicted.Mode==Mode.Ski) Ski.Shore(ref predicted,next,latest.DayClock>0);
            predictionHull=next;
        }
        public void Accept(Snapshot snap)
        {
            if (snap.Tick<=latest.Tick) return;
            if(snap.Epoch!=latest.Epoch || snap.RecoveryClock.Active){ClearPower();askedAt=-9;}
            if(snap.Epoch!=latest.Epoch || snap.RecoveryClock.Active)
            {
                plot=default;reviewing=false;
                chartWanted=menuNext=false;orders.Clear();
                if(chartOpen){chartOpen=false;if(snap.DayClock>=0 && !menu)Lock();}
            }
            if(chart!=null && chartEpoch==snap.Epoch && snap.DayClock>=0)chart.Trace(snap.Hull.Origin);
            if(DeckDisplay.Continuous(latest.Tick,snap.Tick,latest.Epoch,snap.Epoch) && snap.DayClock>0 && ((latest.DayClock>6000 && snap.DayClock<=6000) ||
                (latest.DayClock>1500 && snap.DayClock<=1500))) Chime();
            if(latest.RecoveryClock.Active && !snap.RecoveryClock.Active && snap.DayClock==-1) Chime();
            ObserveDeck(snap);
            older=latest; latest=snap; received=Time.unscaledTime;
#if MINNOW_OPS_TRACE
            if(older.BookRevision!=latest.BookRevision || older.Epoch!=latest.Epoch ||
                older.RecoveryClock.Active!=latest.RecoveryClock.Active || latest.Tick%50==0)
                TracePort("world");
#endif
            if (net.IsServer) {ObservePresence(snap);return;}
            // Start afresh after a new trip, a rescue scene, or a boat put down elsewhere: farther than she could sail since the last update.
            // She sails slower than 15 m/s, but the kraken throws her faster than that.
            float reach=3+Mathf.Max(15,1.2f*Mathf.Max(older.Hull.Velocity.Length(),snap.Hull.Velocity.Length()))*(snap.Tick-older.Tick)*Motor.Dt; // Metres.
            playback.Arrive(snap.Tick,snap,Time.unscaledTimeAsDouble,older.Tick==0 || older.Epoch!=snap.Epoch ||
                older.RecoveryClock.Active!=snap.RecoveryClock.Active || V.Distance(older.Hull.Origin,snap.Hull.Origin)>reach);
            ocean.Set(snap.Sea,snap.Gain,snap.Weather);
            bool charted=Charted; // Until then the host's rough sea state above has to do.
            if(charted && snap.Risk.Spatial && !snap.RecoveryClock.Active && snap.DayClock>=0)
            {
                var cell=snap.Risk.Plan(snap.Fishing.TripSeed);
                var location=snap.Hull.Origin;
                ocean.LocalSea(cell.Sea(location),cell.Wind(location));
            }
            if(older.Tick==0 || older.Epoch!=snap.Epoch)ocean.Follow(snap.OceanTime,true);
            if(older.Epoch!=snap.Epoch || older.RecoveryClock.Active && !snap.RecoveryClock.Active || charted && !wasCharted)ocean.Settle();
            wasCharted=charted;
            ObservePresence(snap);
            var old=predicted;
            predicted=snap.Get(Me); predictionHull=snap.Hull;
            if (predicted.Id==0 || snap.DayClock<-1 || snap.RecoveryClock.Active) {smoothing=V.Zero;return;}
            // Replay only unacknowledged inputs; never replay an interaction or a station claim.
            // A real host never acknowledges a move not sent yet. At the largest number, Ack+1 would wrap round and replay moves already played.
            if(predicted.Ack<sequence)
            for(int n=Math.Max(predicted.Ack+1,sequence-24);n<=sequence;n++)
            {
                Command cmd=history[n%128];
                if (cmd.Seq==n) Predict(cmd);
            }
            if (old.Id==predicted.Id && old.Mode==predicted.Mode && older.Epoch==snap.Epoch)
            {
                V error=old.Pos-predicted.Pos;
                correction=error.Length(); peak=Mathf.Max(peak,correction);
                smoothing=correction<.65f ? smoothing+error : V.Zero;
                skiFrom-=error; // The same step, from the corrected place.
            }
            else {smoothing=V.Zero;skiFrom=predicted.Pos;}
        }
        void LateUpdate()
        {
            if(evidence!=null){
                if(!evidenceStarted){
                    evidenceStarted=true;
                    Connect(evidence.Seat==0);
                    if(evidence.Seat==0)Preset(1);
                }
                if(local && local.IsSpawned && latest.Tick>0){
                    int count=0;
                    for(int i=0;i<6;i++)if(latest.At(i).Id!=0)count++;
                    evidence.Step(count,latest.Tick,-1,true);
                }
            }
            if (running && !net.IsListening && !net.ShutdownInProgress)
            {
                RemoveNet();RemoveLine();RemoveSquid();RemoveTuna();RemoveGill();RemoveHeron();RemoveIce();Region.Use(RegionId.GullInlet);
                ocean.Set(0,1,0); // The last trip's storm must not follow the crew into the menu.
                harbor.gameObject.SetActive(false);
                ClearPower();ClearChart();ResetComms();local=null; running=false;menu=false;Unlock();vessel.ResetAtSea(false);
                if (status=="Connecting...") status=Payday.NoAnswer;
                else if (status=="Connected") status="Disconnected";
            }
            if(local!=null && local.IsSpawned) VoiceFrame();
            if(underway && (local==null || latest.Get(Me).Id==0 || latest.DayClock<0 || latest.RecoveryClock.Active))StopDeckSound();
            partyGate.Step(underway,Time.unscaledDeltaTime); // Here, so that no frame is left out.
            warning.volume=Level(Bus.Alerts);
            if(reelAudio)reelAudio.volume=Level(Bus.Gear);
            if(bellSource)bellSource.volume=Level(Bus.Alerts);
            if(local==null || latest.Tick==0 || latest.DayClock<0 || latest.RecoveryClock.Active)
            {
                if(ocean.contact)ocean.contact.Clear();
                ocean.ReleaseClock();
            }
            view.LightHelm(local!=null && ScreenState==PortView.Sailing ? ocean : null);
            BuoyView();
            bool idle=local==null || latest.Tick==0; // Nobody aboard yet, so the main menu is up.
            if(menuScene && (!idle || Scouting))menuScene.Hide();
            if(creator && creator.Open && !idle)creator.Leave(); // A trip started another way, such as by a test.
            if(netRigView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0 && PortKit!=RailKit.Net))netRigView.Hide();
            if(lineKitView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0 && PortKit!=RailKit.Longline))lineKitView.Hide();
            if(gillView!=null && (local==null || latest.RecoveryClock.Active || PortKit!=RailKit.Gill && (latest.DayClock<0 || Rigged!=RailKit.Gill)))gillView.Hide(); // Before the net below, which hides the rods that this puts back.
            if(haulView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))haulView.Hide();
            if(squidView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0)){squidView.Dispose();squidView=null;} // Puts the rods back.
            if(tunaView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0)){tunaView.Dispose();tunaView=null;}
            if(sharks!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))sharks.Hide();
            if(harpoonView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))DropHarpoon();
            if(krakenView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))krakenView.Hide();
            if(iceView!=null && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))iceView.Hide();
            ShowIceCoast();
            if(launchDrawn && (local==null || latest.RecoveryClock.Active || latest.DayClock<0))HideLaunch();
            bool buoyed=idle && menuScene && evidence==null && !Scouting; // The buoy and its own view are on screen.
            if(haze)haze.enabled=!buoyed;
            // In port a new report may arrive just before or after its snapshot. Keep the quay up between them.
            var place=ShownScreen;
            ShowNight(place);                                           // Before the coast, whose sky follows it.
            if(inlet)inlet.gameObject.SetActive(Region.Now.Id==RegionId.GullInlet); // Also behind the menu, so leaving another region brings it back.
            if(inlet)inlet.enabled=!buoyed;                             // Off, it gives the sun back. Its coast is far out of sight.
            if(inlet && !buoyed)
            {
                int held=latest.Fishing.Owned(Me);
                bool bite=held>=0 && latest.Fishing.At(held).Phase==RodPhase.Dip;
                inlet.ListenerGain=EnvironmentGain;inlet.closet=view.closet;
                inlet.Show(latest,board,local!=null,place,ocean,eyes,Time.unscaledTime-received,Radiocall || bite);
            }
            UnityEngine.Profiling.Profiler.BeginSample("Coast and birds"); // Name in Unity's profiler. Release builds leave it out.
            ShowRegion();
            ocean.Look(buoyed?null:SeaLook.Of(Region.Now.Id)); // The menu's painted sunrise was matched to the darker water of the settings.
            (surfView??=new SurfView(ocean)).Show(Region.Now.Id,!buoyed);
            if(local==null || latest.RecoveryClock.Active)ocean.Dive(false); // Otherwise the player on show decides, below.
            UnityEngine.Profiling.Profiler.EndSample();
            if(local!=null && latest.RecoveryClock.Active)
            {
                fightCamera=default;vices?.Hide();skiers?.Hide();trails?.Hide();HideTuning();lookoutView?.Hide();junkView?.Hide();
                ClearGauges();
                ShowReturn();
                return;
            }
            ClearReturn();
            // Ice Strait's pier fills the same place, two centimetres lower, so Gull Inlet's quay would show through it. So does the White Shelf's, five centimetres lower. The Sounding and Noio Bay have docks of their own there.
            bool showHarbor=local!=null && board!=null && place!=PortView.Waiting && !(Region.Now.Id is RegionId.IceStrait or RegionId.WhiteShelf or RegionId.TheSounding or RegionId.NoioBay);
            if(harbor.gameObject.activeSelf!=showHarbor) harbor.gameObject.SetActive(showHarbor);
            if(idle)
            {
                StartPending();
                ClearPresence();DangerIdle();
                ClearGauges();vices?.Hide();skiers?.Hide();trails?.Hide();HideTuning();lookoutView?.Hide();junkView?.Hide();
                view.fish.Hide();
                fightCamera=default;
                if(buoyed){menuScene.Show(eyes,ocean,view,chosen);return;}
                view.Idle();
                eyes.fieldOfView=fov;
                eyes.transform.position=new Vector3(8,5,-12);
                eyes.transform.LookAt(new Vector3(0,1.4f,0));
#if UNITY_EDITOR || DEVELOPMENT_BUILD
                if(inlet)inlet.IdleCamera(eyes);
#endif
                return;
            }
            Snapshot to; // The update that display leads to.
            if(net.IsServer || playback.Empty)
            {
                shownFrom=older;to=latest;
                float interval=Mathf.Max(1,to.Tick-shownFrom.Tick)*Motor.Dt;
                shownShare=shownFrom.Tick==0 || shownFrom.Epoch!=to.Epoch ? 1:Mathf.Clamp01((Time.unscaledTime-received)/interval);
            }
            else (shownFrom,to,shownShare)=playback.Show(Time.unscaledTimeAsDouble);
            float alpha=shownShare;
            shownHull=to.Hull;
            display=Snapshot.Blend(shownFrom,to,alpha,out float left);
            bool stalled=!net.IsServer && Time.unscaledTime-received>.32f;
            if(stalled){ocean.ReleaseClock();if(ocean.contact)ocean.contact.Clear();}
            else if(!net.IsServer)ocean.Follow(Mathf.LerpUnclamped(shownFrom.OceanTime,to.OceanTime,alpha),false);
            Sailor self=net.IsServer || predicted.Mode==Mode.Held ? display.Get(Me) : predicted;
            if (self.Id==0) {if(ocean.contact)ocean.contact.Clear();strikeWave?.Hide();return;}
            // Snapshot.Blend only interpolates position and rotation. Keep point
            // velocities on this same clock without altering crew prediction.
            var a=shownFrom.Hull;var b=to.Hull;
            float known=Mathf.Min(alpha,1); // While an update is late, keep the last speeds the host sent.
            var contactFrame=new Frame(display.Hull.Origin,display.Hull.Rotation,
                V.Lerp(a.Velocity,b.Velocity,known),V.Lerp(a.Angular,b.Angular,known),
                V.Lerp(a.Centre,b.Centre,known));
            if(ocean.contact && KrakenNow.Carries)ocean.contact.Clear(); // No wake from a boat in the air.
            else if(ocean.contact && display.DayClock>=0 && !stalled)
            {
                float clock=(shownFrom.Tick+(to.Tick-shownFrom.Tick)*alpha)*Motor.Dt;
                float gas=Mathf.Lerp(shownFrom.Throttle,to.Throttle,alpha);
                BlowSpray(ocean.contact);
                ocean.contact.Show(contactFrame,display.Epoch,clock,gas,eyes,
                    display.Risk.Alert || display.Risk.Water.Alarm || display.Risk.Storm);
            }
            smoothing*=Mathf.Exp(-Time.deltaTime*18);
            if (smoothing.LengthSquared()>.65f*.65f) smoothing=V.Zero;
            if(!net.IsServer && self.Mode==Mode.Ski)self.Pos=V.Lerp(skiFrom,self.Pos,Mathf.Clamp01((Time.time-Time.fixedTime)/Motor.Dt)); // Smooth between ticks.
            self.Pos+=smoothing;
            FloatSkiers(ref self);
            // An airborne guest and the delayed render hull must use the same reference time
            // near takeoff and touchdown. At sea keep the swimmer in world space.
            if (!net.IsServer && self.Mode==Mode.Air)
                self.Pos=display.Hull.World(predictionHull.Local(self.Pos));
            BodyFrame();
            RefreshGauges();
            ShowTable(self);
            bool placed=!net.IsServer || latest.Epoch==epoch; // The camera is placed in this frame. Not for the one frame that still shows the old trip: it would turn the new view by the old heading.
            if(placed)CameraPose(self,display.Hull);
            EyeMotion(self,placed);
            ocean.Dive(Danger.Wet(self.Mode));
            Tipsy(self);
            DressCrew();
            view.Sights.Clear();
            view.Show(display,Me,exterior,self,left,LettingGo && display.Box.Revision==askedRevision ? askedYaw:(float?)null);
            ShowLoose(contactFrame,stalled);
            ShowSlap();
            ShowPresence();
            view.Mooring(latest.DayClock<0 || board!=null && board.Tied,latest.DayClock<0);
            var mouse=UnityEngine.InputSystem.Mouse.current;
            bool winding=!menu && mouse!=null && mouse.leftButton.isPressed && !mouse.rightButton.isPressed;
            DeckSound(self,stalled);
            if(!stalled && display.DayClock>=0)RenderDanger(self);
            else DangerIdle();
            ShowShip(self);
            GatherFish();
            if(self.Mode==Mode.Ghost || Deck.Big) // Only Tin Minnow has rods.
            {
                if(Deck.Big)view.fish.Shoals(display,ocean,eyes);else view.fish.Hide();
                if((self.Mode==Mode.Deck || self.Mode==Mode.InPot) && !exterior)view.HoldLoad(eyes.transform);
            }
            else
            {
                view.fish.Draw(display,self,view,ocean,eyes,winding);
                if(Rigged==RailKit.Squid)foreach(var school in view.fish.schools)school.gameObject.SetActive(false); // Fish for the rods feed at the surface by day only.
            }
            if(PortKit==RailKit.Net)ShowPortNet();
            else if(NetAboard)ShowNet();
            else if(netRigView!=null){netRigView.Dispose();netRigView=null;} // Puts the two aft port rods back.
            ShowHaul();
            ShowSquid();
            ShowTuna();
            ShowGill();
            ShowThreat();
            ShowHarpoon();
            ShowKraken();
            ShowLine();
            ShowIce(self);
            ShowLaunch();
            EngineeringView(stalled);
            ShowSki(self);
            ShowTrail(self);
            ShowTuning();
            ShowLookout();
            ShowJunk();
            ShowVices(self);
            if(HoldingIceTool && self.Mode==Mode.Deck)IceHands();
            else if(!SlapHands(self) && !WorkHands(self) && !SkiHands(self) && !TrailHands(self) && !JunkHands(self))EmptyHands(self);
            ShowOwnGloves();
            AimDrill();
        }
        partial void AimDrill(); // Moves the camera for a scripted picture. Only development builds have it.
    }
}
