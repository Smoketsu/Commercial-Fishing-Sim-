using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Unity.Netcode;
using UnityEngine;

namespace Minnow
{
    public struct PortOrder : INetworkSerializeByMemcpy
    {
        public PortAction Action;
        public int Revision,Trip,Lines,Seat,A,B,C,D,E,F;
    }

    public sealed partial class SeaTrial
    {
        public Transform harbor;
        Payday company;
        Company board;
        string skipper,slotName="inlet";
        Guid profile;
        readonly Dictionary<ulong,(Guid profile,string name)> boarding=new Dictionary<ulong,(Guid,string)>();
        readonly Dictionary<int,Sailor> reserved=new Dictionary<int,Sailor>();
        bool publish;
        bool testRequest=false; // True only while the test menu is hosting or joining. Picks the test save folder and protocol.
        // Host only. The captain's pick for this contract when the company owns more than one kit. With both bigger boats, Drum takes
        // the Blue Heron out and None the Northbound. Null until the captain picks, and again once the contract is done.
        // shortcut: not saved, so after a reload the game picks again. Save it when the save format next changes.
        RailKit? railChoice;
        // Host only. The kit to fit next: the captain's pick, or else the one that catches the signed contract's fish.
        // With both bigger boats it is the boat, but a pick never sends out one whose catch doesn't count, see Contracts.OnlyBoat. A contract for squid or tuna always takes their gear on Tin Minnow.
        RailKit NextRail=>OwnGear(company.Book)?company.Book.Trade.KitFor(company.Book.Contract.Fish,RailKit.None):
            TwoBoats(company.Book)?Contracts.ForHeron(company.Book.Contract,railChoice)?RailKit.Drum:RailKit.None:railChoice is RailKit pick?pick:
            company.Book.Trade==null || company.Book.Continue?RailKit.None:company.Book.Trade.KitFor(company.Book.Contract.Fish,RailKit.None);
        // The signed contract goes out on Tin Minnow with the squid or tuna gear that comes with her, so there is no kit to choose.
        static bool OwnGear(Company b)=>b.Trade!=null && !b.Continue && b.Trade.KitFor(b.Contract.Fish,RailKit.None) is RailKit.Squid or RailKit.Tuna &&
            b.Trade.Fit(RailKit.Squid)==RailKit.Squid;
        float nextReportRequest;
        public void RequestReport(ulong sender)
        {
            if(net.IsServer && company!=null && company.Book.Seat(sender)>=0) publish=true;
        }
        bool Sailing=>!returnClock.Active && (company==null || (!company.Frozen && company.Book.Stage==TripStage.Sailing));
        // What the newest snapshot and report together allow. Waiting until both tell of the same company.
        PortView Synced=>PortSync.Resolve(latest.Tick>0,latest.DayClock,latest.BookRevision,latest.BookGeneration,latest.RecoveryClock.Active,board);
        // The same, but still the desk while a report and its snapshot arrive apart in port.
        PortView ShownScreen=>Synced==PortView.Waiting && latest.DayClock<0 && board!=null && board.Stage!=TripStage.Sailing?PortView.Desk:Synced;
        // Decides the keys, the mouse and the signs. Someone walking the quay keeps them while the two arrive apart. The desk waits, because its buttons need the newest books.
        PortView ScreenState=>ashore?ShownScreen:Synced;
        bool AtPier=>ScreenState==PortView.Desk;
        Training SkillsOf(ulong id)
        {
            if(board==null || id==0) return null;
            for(int i=0;i<board.Members.Count;i++)
                if(board.Members[i].Peer==id) return board.Members[i].Training;
            return null;
        }
        int DockSkill=>SkillsOf(latest.Pilot)?.Bonus(Talent.SoftDock)??0;
        int ExposureFor(ulong id)=>Danger.Exposure-(SkillsOf(id)?.Warmth??0);
        public Company Ledger=>board;

        void PrepareProfile()
        {
            skipper=PlayerPrefs.GetString(Application.isEditor ? "minnow.editor":"minnow.name",Application.isEditor ? "Skipper":"Deckhand");
        }
        // LAN test identity. Store a different random key per local callsign so
        // editor and player can share a PC. Never use the display name as ID.
        bool PreparePort(bool host,bool payday)
        {
            if(!Payday.ValidName(skipper)) {status="Enter a short callsign in plain English letters.";return false;}
            string key="minnow.profile."+skipper;
            if(!Guid.TryParse(PlayerPrefs.GetString(key,""),out profile))
            {
                profile=Guid.NewGuid();
                PlayerPrefs.SetString(key,profile.ToString("N"));
            }
            PlayerPrefs.SetString(Application.isEditor ? "minnow.editor":"minnow.name",skipper);
            PlayerPrefs.Save();
            net.NetworkConfig.ConnectionData=Encoding.ASCII.GetBytes(profile.ToString("N")+skipper);
            company=null;board=null;railChoice=null;hire=Hire.None;nextReportRequest=0;inDesk=false;PutAwayDesk();publish=false;boarding.Clear();reserved.Clear();ResetDesk();
            if(host && payday)
            {
                if(string.IsNullOrWhiteSpace(slotName) || slotName.Length>16 ||
                    !System.Text.RegularExpressions.Regex.IsMatch(slotName,"^[a-zA-Z0-9_-]+$"))
                {status="Use letters, digits, - or _ for the save slot.";return false;}
#if MINNOW_COMMERCIAL
                string path=Path.Combine(Application.persistentDataPath,"Payday-Commercial","company-"+slotName+".bin");
#else
                string path=Path.Combine(Application.persistentDataPath,"Payday","company-"+slotName+".bin");
#endif
                if(testRequest)path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slotName+".bin");
#if DEVELOPMENT_BUILD
                if(testHost)path=Path.Combine(testDir,"company-"+slotName+".bin"); // The scripted crew's save lies with its report, never among the player's companies.
#endif
                try
                {
#if MINNOW_COMMERCIAL
                    var book=File.Exists(path)?PortCodec.Load(path):Company.Trial();
                    if(book.Trade==null)throw new InvalidDataException("Use a separate trial copy.");
#else
                    var book=PortCodec.Load(path);
#endif
                    if(testRequest && !File.Exists(path))book=Company.Test();
                    if(book.Testing!=testRequest)throw new InvalidDataException("Test and ordinary companies cannot open each other's saves.");
                    if(Lacks(book))throw new InvalidDataException(NoNorthbound);
                    company=new Payday(book,b=>Keep(path,b),Guid.NewGuid().GetHashCode());
                    if(!company.Admits(profile) || (book.Members.Count>0 && book.Members[0].Profile!=profile))
                    {
                        status="Resume as "+book.Members[0].Name+" or choose a new save slot.";
                        company=null;return false;
                    }
                }
                catch(Exception e)
                {
                    status="Cannot load company. Save untouched. "+e.Message;company=null;return false;
                }
            }
            harbor.gameObject.SetActive(company!=null);
            return true;
        }

        bool ApproveSeat(ulong client,byte[] data)
        {
            if(company==null || client==NetworkManager.ServerClientId) return true;
            if(data==null || data.Length<33 || data.Length>48 ||
                !Guid.TryParseExact(Encoding.ASCII.GetString(data,0,32),"N",out var id) ||
                id==profile || !company.Admits(id)) return false;
            string name=Encoding.ASCII.GetString(data,32,data.Length-32);
            if(!Payday.ValidName(name)) return false;
            foreach(var entry in boarding.Values) if(entry.profile==id) return false;
            boarding[client]=(id,name);
            return true;
        }
        bool BoardSeat(CrewPeer peer,int slot)
        {
            if(company==null) return true;
            var client=peer.OwnerClientId;
            if(!boarding.TryGetValue(client,out var who) && !peer.IsOwner) return false;
            boarding.Remove(client);
            int member=company.Join(peer.IsOwner ? profile:who.profile,peer.IsOwner ? skipper:who.name,peer.Key);
            if(member<0) return false;
            if(reserved.TryGetValue(member,out var prior))
            {
                prior.Id=peer.Key;prior.Ack=0;prior.Revision++;
                if(prior.Mode!=Mode.Ghost && prior.Mode!=Mode.Climbing && prior.Local && (Deck.Blocked(prior.Pos,prior.Height,sim.Cargo) ||
                    Rigging.Blocked(sim.Fitted,prior.Pos,prior.Height))) prior.Board(Deck.Spawn(slot));
                sim.Crew[slot]=prior;reserved.Remove(member);
            }
            sim.Duties[slot]=company.WorkFor(peer.Key);
            publish=true;return true;
        }
        void ExitSeat(ulong client)
        {
            boarding.Remove(client);
            ulong peer=client+1;
            int slot=sim.Find(peer);
            if(slot<0) return;
            if(company!=null)
            {
                int member=company.Book.Seat(peer);
                if(member>=0 && company.Book.Stage==TripStage.Sailing)
                    reserved[member]=sim.ReleaseSeat(peer);
                company.Leave(peer);
                publish=true;
            }
            sim.Leave(peer);
        }

        void Moor(bool sailing)
        {
            vessel.ResetAtSea(sailing);
            vessel.body.position=(sailing?Harbor.Berth:Quayside.Moored(Deck.Boat)).U()+Vector3.up*vessel.FloatHeight;
            previous=vessel.Pose;
        }
        void PortTransition(TripStage before)
        {
            var after=company.Book.Stage;
            if(before!=after && company.Book.Continue)railChoice=null; // That contract is done, and the next one may need the other boat.
            if(before!=after && (after==TripStage.Sailing || after==TripStage.Settlement))
            {
                reserved.Clear();DismissHand();
                if(after==TripStage.Sailing)
                {
                    FitBoat(BoatFor(company.Book,NextRail));
                    Region.Use(Waters(company.Book)); // Before the trip, whose storm and schools depend on it.
                    sim.StartTrip(company.Book.Last.Seed);
                    sim.Refit=company.Book.Trade?.Refit??default; // What the shop has made better on this boat.
                    // Before the grounds open, because each kit also places its own fish. Clear the last trip's kit first.
                    var rail=Fitting(company.Book,NextRail);
                    sim.FitNet(false);sim.FitLine(false);sim.FitSquid(false);sim.FitTuna(false);sim.FitGill(false);
                    if(rail==RailKit.Net)sim.FitNet(true,true);else if(rail==RailKit.Squid)sim.FitSquid(true);else if(rail==RailKit.Tuna)sim.FitTuna(true);else if(rail==RailKit.Gill)sim.FitGill(true);else sim.FitLine(rail==RailKit.Longline);
                    sim.EnableGrounds(company.Book.Last.Seed);
                    // The sharks of a signed contract, on every day of it. Only Tin Minnow's net and squid lamps draw them, so other gear meets none.
                    if(rail==RailKit.Net || rail==RailKit.Squid)sim.Threat=Threat.Start(company.Book.Contract.Threat,company.Book.Last.Seed);
                    for(int slot=0;slot<6;slot++) sim.Duties[slot]=company.WorkFor(sim.Crew[slot].Id);
                }
                else
                {
                    Region.Use(Waters(company.Book));
                    // Settlement is durable before any shot starts, including on retry.
                    returnClock=ReturnClock.Begin(ReturnClock.Cause(company.Book.Last),sim.Risk.Water);
#if UNITY_EDITOR || DEVELOPMENT_BUILD
                    var book=company.Book;
                    var receipt=book.Last;
                    Debug.Log($"[Minnow QA] day={receipt.Day} crew={receipt.Crew.Length} ticks={receipt.Ticks} "+
                        $"firstFishTick={sim.Fishing.Hold.FirstLanding} loss={receipt.Disaster} late={receipt.Late} "+
                        $"gross={receipt.Gross} owed={book.Owed} generation={book.Generation}");
                    foreach(int seat in receipt.Crew)
                    {
                        var duty=company.LastDuty(seat);
                        if(duty==null) continue;
                        Debug.Log($"[Minnow QA] seat={seat+1} job={duty.Skills.Focus} workSec={duty.Ticks/50} "+
                            $"engineSec={duty.EngineTicks/50} ghostSec={duty.GhostTicks/50} "+
                            $"quietMaxSec={duty.LongestQuiet/50} reviewIdle={duty.LongestQuiet>=6000}");
                    }
#endif
                    sim.Reset();
                }
                ReturnWeather();
                ocean.Settle();
                Moor(after==TripStage.Sailing);
                epoch++;
            }
            if(company.Frozen && !vessel.body.isKinematic) vessel.body.isKinematic=true;
            publish=true;
        }
        // The rest of this block only acts on companies with commercial books: those past contract one, every company
        // in a MINNOW_COMMERCIAL build, and test companies in any build.
        // Called locally after authoritative gear resolution. Never expose this as a client RPC.
        public bool CommitLanding(int generation,int revision,params CargoItem[] changed)
        {
            if(!net.IsServer || company==null || !Sailing ||
                !company.TransferCargo(generation,revision,ref sim.Fishing,changed))return false;
            publish=true;return true;
        }
        Func<Fishery> stowLast; // StowLast, kept so that passing it on makes no new object every tick.
        // Host, at the very end of a day. Closes part-full boxes and books everything finished. Returns the rod fish as they are after that.
        Fishery StowLast()
        {
            StowLine(true);StowHaul(true);StowSquid(true);StowTuna(true);StowGill(true);StowShip();
            return sim.Fishing;
        }
        public int LandingRevision=>company?.HoldRevision??0;
        // The hull owner supplies a host-side fit check. Without a fitter, leave the counter locked.
        public Func<Installation,bool> CanInstall {get;set;}
        bool ledgerOnly;
        bool Simulated=>ledgerOnly || company?.Book.Testing==true; // Gear without a model may still be bought on paper.
        // Tin Minnow's kits and the bigger boats are really in the game, so buying them needs no simulated fitting.
        bool RealFit(Installation fit)=>fit is Installation.LineKit or Installation.Net or Installation.Gillnet or Installation.Heron ||
            fit==Installation.Northbound && HasNorthbound || Upgrade.Of(fit)!=null;
        bool FitsTrial(Installation fit)=>RealFit(fit) || fit!=Installation.Northbound && (CanInstall!=null?CanInstall(fit):Simulated);
        // Host. Sells the catch and ends the day, unless pelicans come for it first. sender: who asked. trip, lines: the trip and the tie-up they saw.
        void Sell(ulong sender,int trip,int lines)
        {
            // Close part-full boxes only when the sale can go ahead, so every iced fish is in it.
            if(trip!=company.Book.Generation || lines!=company.Book.Lines || !company.Moored(vessel.Pose,sim.DockRank))return;
            StowLast();
            if(kit!=null && kit.Iced.Count>0 || haul!=null && haul.Count(Berth.Iced)>0 || squid!=null && squid.Count(Berth.Iced)>0 || tuna!=null && tuna.Waiting>0 || gill!=null && gill.Tally(Berth.Iced)>0)return; // A box was refused. Selling now would lose its fish.
            if(RaidFirst())return;
            company.Bell(sender,trip,lines,vessel.Pose,sim.Fishing,sim.DockRank);
        }
        public void PortRequest(ulong sender,PortOrder order)
        {
            if(!net.IsServer || returnClock.Active || company==null || company.Book.Seat(sender)<0) return;
            var before=company.Book.Stage;
            var rev=order.Revision;
            switch(order.Action)
            {
                case PortAction.Captain:case PortAction.Mate:
                    company.Choose(sender,rev,order.Action==PortAction.Captain,order.Seat);break;
                case PortAction.Train:case PortAction.Spec:case PortAction.Buy:
                    company.Outfit(sender,rev,order.Action,order.Seat,order.A,order.B);break;
                case PortAction.Install:
                    if(order.Seat>=0 && order.Seat<Enum.GetValues(typeof(Installation)).Length)
                        company.PurchaseFit(sender,rev,order.Trip,(Installation)order.Seat,order.A,FitsTrial);
                    break;
                case PortAction.Reroll:company.Reroll(sender,rev,order.A);break;
                case PortAction.Rail:
                    if(company.Book.Stage==TripStage.Sailing || company.Book.Seat(sender)!=company.Book.Captain || OwnGear(company.Book) || company.Book.Continue ||
                        (TwoBoats(company.Book)?order.Seat!=(int)RailKit.None && order.Seat!=(int)RailKit.Drum || Contracts.OnlyBoat(company.Book.Contract)!=null:
                            company.Book.Trade?.Kits.Contains((RailKit)order.Seat)!=true))return;
                    railChoice=(RailKit)order.Seat;break;
                case PortAction.Depart:
                    if(order.A<0 || order.A>(int)Hire.OldHand)return; // Before it becomes a byte, where 257 would be a greenhorn.
                    if(company.Book.Continue)railChoice=null; // The new contract may need the other kit.
                    company.Depart(sender,rev,order.Seat,(Hire)order.A);break;
                case PortAction.Tie:case PortAction.CastOff:case PortAction.Bell:
                    int i=sim.Find(sender);
                    if(sim.Kraken.Here && order.Action!=PortAction.CastOff)break; // She can't be tied up or sell her catch in its arm.
                    if(sim.Raid.Busy)break; // The sale has begun. It goes through when the pelicans are gone.
                    if(i>=0 && (sim.Crew[i].Mode==Mode.Helm || sim.Crew[i].Mode==Mode.Deck))
                    {
                        if(order.Action==PortAction.Bell)Sell(sender,order.Trip,order.Lines);
                        else if(company.SetLines(sender,order.Trip,order.Lines,vessel.Pose,order.Action==PortAction.Tie,sim.DockRank))
                            sim.Throttle=sim.Rudder=0;
                    }
                    break;
                case PortAction.Payroll:
                    if(before!=TripStage.Settlement) return;
                    int[] wages={order.A,order.B,order.C,order.D,order.E,order.F};
                    Array.Resize(ref wages,company.Book.Last.Crew.Length);
                    company.Pay(sender,rev,wages);break;
                case PortAction.Retry:if(sender==1 && rev==company.Book.Revision) company.Retry();break;
                default:return;
            }
            PortTransition(before);
        }
        // Writes the company to its file. A test build also says when that held up the game: the time in milliseconds and the clean-ups of
        // memory meanwhile. None means that the disk was slow. A slow frame without this line has another cause than the save.
        static void Keep(string path,Company book)
        {
            var clock=System.Diagnostics.Stopwatch.StartNew();int sweeps=GC.CollectionCount(0);
            PortCodec.Save(path,book);
            if(Debug.isDebugBuild && clock.ElapsedMilliseconds>=20)
                Debug.Log($"[Minnow QA] the save took {clock.ElapsedMilliseconds} ms, clean-ups of memory {GC.CollectionCount(0)-sweeps}");
        }
        public void ReadBoard(byte[] bytes)
        {
            var next=PortCodec.ReadReport(bytes);
            // An ordinary company gets its books when it clears contract one. After that they never change.
            if(board!=null && (board.Trade!=null && board.Trade.Id!=next.Trade?.Id || board.Revision>next.Revision ||
                board.Generation>next.Generation))return;
            if(!net.IsServer && Lacks(next)){status=NoNorthbound;net.Shutdown();return;}
            if(board!=null && board.Stage==TripStage.Sailing && next.Stage==TripStage.Settlement &&
                ReturnClock.Cause(next.Last)==ReturnKind.None) Chime();
            if(board!=null && board.Stage==TripStage.Settlement && next.Last?.Signer>=0) Chime();
            if(board!=null && board.Lines!=next.Lines) saleHeld=0;
            if(board==null || board.Last?.Day!=next.Last?.Day || board.Stage!=next.Stage) ResetDesk();
            board=next;
            Expect(board.Contract.Region);foreach(var offer in Offered(board))Expect(offer.Region);
            // Host and guests change boats on the same report, so both see her at the dock as soon as she is bought.
            FitBoat(BoatFor(board,board.Rail));
            Region.Use(Waters(board));Prices.Use(board.Contract.List); // Guests put the same prices on fish as the host.
#if MINNOW_OPS_TRACE
            TracePort("report");
#endif
        }
#if MINNOW_OPS_TRACE
        // Local diagnostics only. No names, profile IDs or changes to the wire layout.
        void TracePort(string channel)
        {
            if(board==null)return;
            var d=board.Last;
            Debug.Log($"[OPS19] {channel},{latest.Tick},{latest.Epoch},{latest.BookRevision},{board.Revision},"+
                $"{board.Generation},{board.Stage},{ScreenState},{board.Cash},{board.Banked},{d?.Day??0},"+
                $"{d?.Gross??0},{d?.Signer??-1},{(d==null?"":string.Join("|",d.Wages))}");
        }
#endif
        void PublishBoard()
        {
            if(!publish || company==null || local==null) return;
            company.Book.CounterReady=CanInstall!=null || Simulated;
            company.Book.SimulatedFits=CanInstall==null && Simulated;
            company.Book.Rail=NextRail;
            var data=PortCodec.Report(company.Book);
            ReadBoard(data);
            local.ReportRpc(data);
            publish=false;
        }
    }
}
