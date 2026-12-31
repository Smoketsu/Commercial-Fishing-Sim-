using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    public enum Stage:byte { Rack, Setting, Soak, Picked, Haul, Rail, Supported, Tail, Done, Closed }
    public enum Place:byte { Slot, Sea, Returned, Lost }
    public enum Cargo:byte { None, Cradle, Tray, Hands, Table, Iced, Bait, Dropped, Lost }
    public enum Drive:byte { Brake, Neutral, Slow, Run, Ease }
    public enum Act:byte
    {
        None, Take, Lift, Seat, Park, Cancel, ArmA, ReleaseA, ReleaseB, PickA, PickB, Thread,
        Slow, Run, Ease, Neutral, Brake, Emergency, Reset, Clear, Test, Support, Unhook, LiftTray,
        Lay, Ice, Portion, Stow, CutLeader, CutMain, Abandon, Ping, Helm, ThrowRing, Pull, Gloves,
        Pass, Inspect, Drop, Mark, Steady, SelectPump, Pierce, Reseat, CrossLead, Untwist, ArmB, Weight, LiftLead, Draw, Belay, StowWeight,
        Restow // Rack a fresh line after a finished set. Handled by DeckKit, never by Set.
    }
    public enum Call:byte { Ready, Brake, Slack, Cross, Fish, TableFull, Clear, Power, Rescue, Snag, Miss, Stop, Lost, Slow, Turn, Seat, Ping, Secure, Splash }
    public sealed class Hook
    {
        public int Id, Claim, Step, RackTick, Air=-1, Soak, HeldBy, Grip, Frozen, WetTick=-1;
        public Place Place;
        public bool Bait, Stripped, Snag, Eligible, Damaged, Reserved;
        public Sample Sample;
        public Species Kind=>Sample.Kind;
        public Cargo Cargo;
        public V P,Velocity,Drop;
        public readonly Gangion Branch=new Gangion();
        public int Grade(int tick)=>Frozen>0?Frozen:FishMark.Percent(FishMark.GradeOf(tick-Air));
        public ushort Told=Unknown;          // Guests only: the size and freshness the host sent for this fish.
        public const ushort Unknown=65535;    // No FishMark has this number.
        public FishMark Mark(int tick)=>Told!=Unknown?new FishMark(Told):new FishMark(FishMark.Roll(Sample.Group,Sample.Index),FishMark.FreshAt(Air,-1,tick)); // For the screens.
    }
    public sealed class Hand
    {
        public int Seq, Lease, Target, LastMove, GestureTick, GestureSlot;
        public V Pos;
        public float Yaw,Pitch;
        public bool Online, Portion, Gloves=true, Swim, Ring, Duck;
        public Act Gesture;
    }
    public sealed partial class Set
    {
        public const float Spacing=6, Dt=.02f;
        // Needle Sound's own positions, for its practice scene and tools. The rules below use Fit.
        public static readonly V Guide=Fitting.Needle.Guide, Control=Fitting.Needle.Control, Table=Fitting.Needle.Table,
            Wheel=Fitting.Needle.Wheel, Ring=Fitting.Needle.Ring, Selector=Fitting.Needle.Selector, Cleat=Fitting.Needle.Cleat;
        public readonly Fitting Fit; // This boat's positions and gear limits.
        public int Deadline=63000;   // Tick at which wet gear is given up. The game sets its own trip clock.
        public readonly Hook[] Hooks;
        public readonly Hand[] Crew=new Hand[7];
        public readonly int Epoch, Seed;
        public readonly IStock Stock;
        public readonly bool Known;
        public Species Protected;    // Fish that must be let go alive here, or None. Not sent: every screen knows the region.
        public int Tick, Revision=1, Loose, Spent, Released, Next, Direction, Driver, Pilot, Owner, Event, Crossed, Returned, Lost,
                   WetLoss, Overboard, Stopped, Fouls, SnagTicks, Misses, Steadier, MarkedBy;
        public float Left, Feed, Load, Peak, Material, Eased, Slack, Side, Track, WheelTravel;
        public bool Armed, Estop, Tripped, NetIsolated=true, Snagged, Engaged, Cut, FromB, SwitchedOff;
        public Stage Stage;
        public Drive Drive;
        public Call Call;
        public V A,B,Reaction,Lead,Pin;
        public Frame Hull;
        public bool Freeing(Hook h)=>h!=null&&h.Reserved&&Protected!=Species.None&&h.Kind==Protected; // h carries a fish that has to be let go.
        public Hook Current=>Next>=0&&Next<Released?Hooks[Next]:null;
        public V Slot(int i)=>Fit.Slot(i,Hooks.Length);
        public int RequiredUnits=>Drive<Drive.Slow?0:Priority&&Stage==Stage.Haul&&Drive==Drive.Run?3:2;
        public int Bare {get {int n=0;foreach(var h in Hooks)if(h.Place==Place.Slot&&!h.Bait)n++;return n;}}
        public int HeldBait {get{int n=0;foreach(var c in Crew)if(c!=null&&c.Portion)n++;return n;}}
        public int Count(Cargo c){int n=0;foreach(var h in Hooks)if(h.Cargo==c)n++;return n;}
        public int Baited {get{int n=0;foreach(var h in Hooks)if(h.Bait)n++;return n;}}
        public int FreeEnd=>FromB?1:2;
        public int Reachable {get{int n=0;foreach(var h in Hooks)if(h.Place==Place.Sea&&h!=Current)n++;return n;}}
        public static int WatchSeconds(int rank)=>3*Math.Clamp(rank,0,4);
        public Set(int epoch,int seed,int count=12,bool known=false,int portions=-1,IStock stock=null,Fitting fit=null)
        {
            Fit=fit??Fitting.Needle;
            if(Array.IndexOf(Fit.Counts,count)<0)throw new ArgumentOutOfRangeException(nameof(count));
            if(known&&(count!=12||stock!=null))throw new ArgumentException("Known return is practice only");
            Seed=seed;Epoch=epoch;Known=known;Stock=stock??new PracticeBank();
            Hooks=new Hook[count];Loose=portions<0?count:portions;
            for(int i=0;i<count;i++)Hooks[i]=new Hook{Id=i+1};
            for(int i=1;i<=6;i++)Crew[i]=new Hand();
        }
        public void Join(int id)
        {
            var c=Crew[id];if(c.Online)return;
            c.Online=true;c.Lease++;c.Seq=0;c.Pos=Fit.Join+Fit.JoinStep*(id-1);c.Yaw=-90;c.Pitch=30;
            Revision++;
        }
        void Cancel(int id)
        {
            ReturnMarker(id);
            var c=Crew[id];if(c.Portion){Loose++;c.Portion=false;}
            foreach(var h in Hooks)if(h.Claim==id){h.Claim=0;if(h.Step!=Wrapped)h.Step=Free;}
            c.Target=0;
        }
        void Drop(int id)
        {
            foreach(var h in Hooks)if(h.HeldBy==id){h.Cargo=Cargo.Dropped;h.Drop=Crew[id].Pos;h.HeldBy=0;}
        }
        public void Leave(int id)
        {
            var c=Crew[id];if(!c.Online)return;
            Release(id);c.Online=false;c.Lease++;Revision++;
        }
        // The boat's own rules took this hand away from the line: rod, tote, rescue, fall or helm.
        // Their fish stays on deck, their bait goes back to the tub, and a running hauler brakes.
        public void StandDown(int id)=>Release(id);
        // Brake from outside the rail station. Used for a rescue anywhere on the boat.
        public void Halt(Call call){if(Drive!=Drive.Brake)Brake(call);}
        void Release(int id)
        {
            Cancel(id);Drop(id);
            if(HoldSeat==id)HoldSeat=HoldUntil=0;
            if(Driver==id)Brake();
            if(Pilot==id)Pilot=0;
            if(Steadier==id)Steadier=0;
        }
        public void Fall(int id)
        {
            if(!Crew[id].Online||Crew[id].Swim||Overboard!=0)return;
            Release(id);Crew[id].Swim=true;Overboard=id;Brake(Call.Rescue);Revision++;
        }
        public void Signal(Call call){Call=call;Event++;}
        void Brake(Call call=Call.Brake)
        {
            Drive=Drive.Brake;Driver=0;Feed=0;Boost=false;HoldSeat=HoldUntil=0;Revision++;Signal(call);
        }
        public void Interlock(bool isolated)
        {
            if(NetIsolated==isolated)return;
            NetIsolated=isolated;Brake(Call.Stop);
        }
        /// <summary>This seat, 1 to 6, holds a line, a fish or bait.</summary>
        public bool Working(int seat)=>Driver==seat || Handler==seat || Steadier==seat || Crew[seat].Portion || Crew[seat].Target!=0 || Carry(seat)!=null;
        public Hook Carry(int id){foreach(var h in Hooks)if(h.HeldBy==id)return h;return null;}
        public Hook At(Cargo c){foreach(var h in Hooks)if(h.Cargo==c)return h;return null;}
        static float Range(V a,V b){a.Y=b.Y=0;return V.Distance(a,b);}
        public static bool InReach(V pos,V target)=>Range(pos,target)<=1.43f;
        public bool CanWork(int i)=>i>=0&&i<Hooks.Length&&(Hooks[i].Place==Place.Returned||
            Hooks[i].Place==Place.Slot&&(Stage!=Stage.Setting||Drive==Drive.Brake||i/4>Released/4));
        public bool Send(int id,int epoch,int rev,int lease,int seq,Act act,int i=0)
        {
            if(id<1||id>6||epoch!=Epoch||Stage==Stage.Closed)return false;
            var c=Crew[id];
            if(!c.Online||c.Swim||lease!=c.Lease||seq<=c.Seq)return false;
            c.Seq=seq;
            if(act==Act.Emergency&&InReach(c.Pos,Fit.Control)){Estop=true;Brake(Call.Stop);return true;}
            if(rev!=Revision)return false;
            if(Overboard!=0)
            {
                if(!InReach(c.Pos,Fit.Ring))return false;
                var s=Crew[Overboard];
                if(act==Act.ThrowRing&&!s.Ring){s.Ring=true;Revision++;return true;}
                if(act!=Act.Pull||!s.Ring)return false;
                s.Pos=Fit.Aboard;s.Ring=s.Swim=false;Overboard=0;Revision++;Signal(Call.Clear);return true;
            }
            if(act==Act.Ping)
            {
                if(Stage==Stage.Haul&&Drive>=Drive.Slow)
                {
                    if(Requesting)return false;
                    HoldSeat=id;HoldUntil=Tick+200;
                }
                Signal(Call.Ping);return true;
            }
            if(act==Act.Cancel){Cancel(id);return true;}
            if(act==Act.Drop){Drop(id);Cancel(id);return true;}
            if(Handler==id&&act!=Act.ReleaseA&&act!=Act.ReleaseB&&act!=Act.Brake&&act!=Act.Reset)return false;
            if(act==Act.Gloves){c.Gloves=!c.Gloves;return true;}
            if(Fit.Safety&&act==Act.Helm&&InReach(c.Pos,Fit.Wheel)&&Carry(id)==null&&(Pilot==0||Pilot==id))
            {Pilot=Pilot==id?0:id;Revision++;return true;}
            if(Fit.Safety&&act==Act.Mark&&InReach(c.Pos,Fit.Marker)){Track=Hull.World(Fit.Guide).X;MarkedBy=id;return true;}
            if(act==Act.Pass&&i>0&&i<=6&&i!=id&&i!=Handler&&Crew[i].Online&&!Crew[i].Swim&&InReach(c.Pos,Crew[i].Pos)
                &&Carry(i)==null&&!Crew[i].Portion&&Crew[i].Target==0)
            {
                var load=Carry(id);
                if(load!=null){load.HeldBy=i;load.Grip=0;return true;}
                if(!c.Portion)return false;
                if(c.Target!=0)
                {
                    var hook=Hooks[c.Target-1];
                    if(!PhysicalRack||hook.Step!=PickedBait||hook.Claim!=id||
                        !InReach(Crew[i].Pos,Slot(c.Target-1))||Driver==i||Pilot==i)return false;
                    hook.Claim=i;Crew[i].Target=c.Target;c.Target=0;
                }
                c.Portion=false;Crew[i].Portion=true;return true;
            }
            if(act==Act.Lay&&InReach(c.Pos,Fit.Table)&&At(Cargo.Table)==null&&Carry(id)!=null)
            {var h=Carry(id);h.Cargo=Cargo.Table;h.HeldBy=0;Signal(Call.Clear);return true;}
            if((act==Act.Ice||act==Act.Portion)&&InReach(c.Pos,Fit.Table)&&At(Cargo.Table)!=null&&Carry(id)==null)
            {
                var h=At(Cargo.Table);
                if(act==Act.Portion){if(h.Kind!=Species.Cod)return false;h.Cargo=Cargo.Bait;Loose++;}
                else {h.Frozen=h.Grade(Tick);h.Cargo=Cargo.Iced;}
                Signal(Call.Clear);return true;
            }
            if(Carry(id)!=null)return false;
            if(act==Act.LiftTray&&!c.Portion&&c.Target==0)
            {
                var h=At(Cargo.Tray);
                if(h==null||!InReach(c.Pos,Fit.Tray))
                {h=null;foreach(var d in Hooks)if(d.Cargo==Cargo.Dropped&&InReach(c.Pos,d.Drop)){h=d;break;}}
                if(h==null)return false;h.HeldBy=id;h.Cargo=Cargo.Hands;h.Grip=0;return true;
            }
            if(!NetIsolated||Estop&&act!=Act.Reset)return false;
            if(Fit.Priority&&act==Act.SelectPump&&Stage==Stage.Haul&&InReach(c.Pos,Fit.Selector)&&!SwitchedOff
                &&!Snagged&&c.Target==0&&!c.Portion&&Pilot!=id)
            {
                // A selector detent changes neither ownership nor brake state.
                // An absolute setting is safe to repeat. Do not invalidate a brake in flight.
                if(i!=0&&i!=1)return false;
                Priority=i==1;return true;
            }
            if(PhysicalRack&&RackAction(act))return RackWork(id,act,i);
            if(act>=Act.Take&&act<=Act.Park)
            {
                if(!CanWork(i)||!InReach(c.Pos,Slot(i)))return false;
                var h=Hooks[i];
                if(act==Act.Take&&Loose>0&&!c.Portion&&c.Target==0&&!h.Bait&&h.Claim==0)
                {Loose--;c.Portion=true;return true;}
                if(act==Act.Lift&&c.Portion&&c.Target==0&&h.Claim==0&&!h.Bait)
                {h.Claim=id;h.Step=1;c.Target=i+1;return true;}
                if(h.Claim!=id)return false;
                if(act==Act.Seat&&h.Step==1&&c.Portion)
                {h.Bait=true;c.Portion=false;h.Step=2;Signal(Call.Seat);return true;}
                if(act==Act.Park&&h.Step==2){Cancel(id);Signal(Call.Ready);return true;}
                return false;
            }
            if(!InReach(c.Pos,Fit.Control)||c.Portion||c.Target!=0)return false;
            if(act==Act.Reset&&Estop){Estop=false;Brake(Call.Clear);return true;}
            if(act==Act.Brake){Brake();return true;}
            if(Recovering&&act!=Act.Inspect&&act!=Act.Abandon)return WorkEnd(id,act);
            if(PhysicalDeployment)
            {
                if(act==Act.ArmA||act==Act.ReleaseA||act==Act.ArmB||act==Act.ReleaseB||act==Act.Weight)
                    return Deploy(id,act);
                if(act==Act.Clear||act==Act.LiftLead)return FreeCross(act);
                if(Stage<=Stage.Setting&&act==Act.Neutral)return false;
                if(Stage==Stage.Setting&&Phase!=EndPhase.Paying&&(act==Act.Slow||act==Act.Run))return false;
            }
            if(act==Act.ArmA&&Stage==Stage.Rack){Armed=!Armed;Revision++;return true;}
            if(act==Act.ReleaseA&&Stage==Stage.Rack&&Armed&&!BusyBank(0))
            {Owner=id;A=Surface(Hull.World(Fit.Guide));Stage=Stage.Setting;Brake(Call.Ready);return true;}
            if(act==Act.ReleaseB&&Stage==Stage.Setting&&Released>0&&Drive==Drive.Brake)
            {B=Surface(Hull.World(Fit.Guide));Stage=Stage.Soak;Crossed=0;Revision++;Signal(Call.Secure);return true;}
            if(act==Act.PickA||act==Act.PickB)return Pickup(act==Act.PickB,c);
            if(act==Act.Thread&&Stage==Stage.Picked){Stage=Stage.Haul;Brake(Call.Clear);return true;}
            if(act==Act.Clear&&Crossed>0&&Drive==Drive.Brake)
            {Crossed=0;mismatch=0;Revision++;Signal(Call.Clear);return true;}
            if(act==Act.Neutral&&!Snagged&&(Driver==0||Driver==id))
            {Drive=Drive.Neutral;Feed=0;Boost=false;Driver=0;Revision++;Signal(Call.Clear);return true;}
            if(act==Act.Test&&Snagged&&Drive==Drive.Brake)
            {
                if(Eased<1.2f||Side>.34f||Load>4400){Signal(Eased<1.2f?Call.Slack:Call.Turn);return false;}
                Current.Snag=false;Snagged=false;Revision++;Signal(Call.Clear);return true;
            }
            if(act==Act.Slow||act==Act.Run||act==Act.Ease)
            {
                if(BlindPending&&act==Act.Ease)return false;
                if(Tripped||Crossed!=0||Driver!=0&&Driver!=id||Stage!=Stage.Haul&&Stage!=Stage.Setting||
                   Snagged&&act!=Act.Ease||Stage==Stage.Setting&&(BusyBank(Released)||Released==Hooks.Length||act==Act.Ease)||
                   Stage==Stage.Haul&&At(Cargo.Tray)!=null&&act!=Act.Ease)return false;
                Driver=id;Drive=act==Act.Run?Drive.Run:act==Act.Ease?Drive.Ease:Drive.Slow;Revision++;return true;
            }
            if(Drive!=Drive.Brake)return false;
            if(act==Act.Steady&&Stage==Stage.Rail&&Current.Kind==Species.Halibut&&Steadier==0)
            {Steadier=id;return true;}
            if(act==Act.Support&&Stage==Stage.Rail&&Current.Reserved)
            {
                var h=Current;
                if(Freeing(h))
                {
                    // Unhooked in the water at the rail, never lifted. It goes back to its school, and the hook is left to take aboard.
                    if(!Stock.Close(h.Sample,false))return false;
                    h.Reserved=false;Steadier=0;Revision++;Signal(Call.Splash);return true;
                }
                if(h.Kind==Species.Halibut&&Steadier==0){Steadier=id;Signal(Call.Secure);return true;}
                if(!Stock.Close(h.Sample,true))return false;
                h.Reserved=false;h.Cargo=Cargo.Cradle;Stage=Stage.Supported;Steadier=0;Revision++;return true;
            }
            if(act==Act.Unhook&&(Stage==Stage.Supported||Stage==Stage.Rail&&!Current.Reserved))
            {
                if(Stage==Stage.Supported){if(At(Cargo.Tray)!=null)return false;Current.Cargo=Cargo.Tray;}
                ReturnOne();return true;
            }
            if(act==Act.Stow&&Stage==Stage.Tail){Stage=Stage.Done;Revision++;Signal(Call.Secure);return true;}
            if(act==Act.Inspect&&(Snagged||Stage!=Stage.Done))
            {guard=id;expires=Tick+160;guardRev=Revision;return true;}
            if(guard!=id||Tick>=expires||Revision!=guardRev)return false;
            guard=0;
            if(act==Act.Abandon){Finish();return true;}
            if(!Snagged||act!=Act.CutLeader&&act!=Act.CutMain)return false;
            Lose(Current);Snagged=false;Eased=0;
            if(act==Act.CutMain){Cut=true;Stage=Reachable>0?Stage.Soak:Stage.Tail;Brake(Call.Lost);}
            else Advance();
            return true;
        }
        int guard,expires,guardRev;
        public bool Guarded(int id)=>guard==id&&Tick<expires&&guardRev==Revision;
        // Someone still has a hook of the next tub in hand, so the line can't run out.
        public bool TubBusy=>Released<Hooks.Length&&BusyBank(Released);
        bool BusyBank(int i){for(int k=i;k<Hooks.Length&&k/4==i/4;k++)if(Hooks[k].Claim!=0||Hooks[k].Step==Wrapped)return true;return false;}
        void Lose(Hook h)
        {
            if(h.Reserved){Stock.Close(h.Sample,false);h.Reserved=false;}
            if(h.Bait){Spent++;h.Bait=false;}
            if(h.Cargo==Cargo.Cradle){WetLoss++;h.Cargo=Cargo.Lost;}
            h.Damaged=true;h.Place=Place.Lost;Lost++;
        }
        public void Finish()
        {
            if(Stage==Stage.Closed)return;
            for(int id=1;id<=6;id++)Release(id);
            foreach(var h in Hooks)if(h.Place==Place.Sea)Lose(h);
            Stage=Stage.Closed;Snagged=Lifted=false;Crossed=0;Brake(Lost>0?Call.Lost:Call.Secure);
        }
    }
}
