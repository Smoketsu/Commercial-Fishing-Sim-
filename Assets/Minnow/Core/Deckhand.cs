using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The hired hand who sails with a player who has no crew. It is one more sailor in Watch.Crew, moved with the same keys a player sends,
    // and it asks for the same things through the same requests, so it can do nothing that a player could not. It runs on the host only,
    // never takes the wheel, and is not in the company's books. SeaTrial.Deckhand.cs brings it aboard. Guide: Docs/Deckhand.md.
    // This file holds what it does on every boat. Deckhand.Small.cs works Tin Minnow's gear and Deckhand.Big.cs the two bigger boats.
    public enum Hire : byte { None, Greenhorn, Deckhand, OldHand } // Who was hired for a day. Saved by number. None: a crew sailed, or the day is from before they were paid.
    public sealed partial class Deckhand
    {
        // Who can be hired, best last. Share: percent of the day's sale they are paid. Pause: ticks between two presses. Pace: part of a full walking pace, over 1 for one who runs.
        // Note: what the desk says of them. Skill also shows with a rod in hand, see Fight.
        public static readonly (Hire Who,string Name,int Share,int Pause,float Pace,string Note)[] ForHire={
            (Hire.Greenhorn,"Greenhorn",10,60,.6f,"Slow on deck and slow to land a fish"),(Hire.Deckhand,"Deckhand",15,25,1,"Works at a steady pace"),(Hire.OldHand,"Old hand",25,12,1.5f,"Runs, mends fast and lands fish fastest")};
        // Their row of ForHire. Someone from a day before they were paid works like the plain deckhand.
        public static (Hire Who,string Name,int Share,int Pause,float Pace,string Note) Terms(Hire who)=>ForHire[(who==Hire.None?Hire.Deckhand:who)-Hire.Greenhorn];
        public const ulong Id=ulong.MaxValue;     // Its crew id, the same as the mate of practice. A real player who joins takes its place.
        readonly int Pause;                       // Ticks between two presses. Half a second for the plain deckhand.
        readonly float pace;                      // Part of a full walking pace, over 1 for one who runs.
        readonly Hire who;                        // How skilled it is.
        public static readonly V Chest=new V(-.81f,0,-.35f); // Where to stand to use Tin Minnow's ice chest, deck metres.

        readonly Watch w;                         // The boat it works on.
        readonly int slot;                        // Its crew slot, 0 to 5.
        readonly Footpath path;                   // Finds the way round the deck.
        public bool Working=true;                 // The player wants it to work the gear. It sees to leaks and weed either way.
        bool onLine;                              // It works the longline or hauls the gillnet. Otherwise it fishes with a rod while that kit is aboard.
        public string Doing {get;private set;}="";// What it is doing now, in a few words for the screen.
        int wait;                                 // Ticks until its next press.
        int click;                                // Counts its presses on the bigger boats, which ignore a number they have seen.
        bool pumping;                             // It started the bilge pump, so it stops it again.
        int seq;                                  // Input number of this tick.
        Frame hull;                               // The boat this tick.
        float left;                               // Metres to the place Go walks to in this tick, or a lot when nothing asked it to walk.

        // w: the boat. slot: the crew slot that Watch.Join gave it. who: how skilled it is.
        public Deckhand(Watch w,int slot,Hire who=Hire.Deckhand)
        {
            this.w=w;this.slot=slot;this.who=who;path=new Footpath(w);
            (_,_,_,Pause,pace,_)=Terms(who);netCrew=new NetCrew{Pause=Pause};
        }
        Sailor Self=>w.Crew[slot];

        // The player's one order. It switches between work and standing by. With the longline or the gillnet aboard there is one more step: rods, then that.
        public void Order()
        {
            if((Line!=null || Gill!=null) && Working && !onLine)onLine=true;
            else if(Working)Working=onLine=false;
            else Working=true;
        }
        // What that order would do now, in a few words for the screen.
        public string Next=>Line!=null && Working && !onLine?"Work the longline":Gill!=null && Working && !onLine?"Haul the net":Working?"Stand by":Net!=null?"Work the net":"Back to work";

        // One tick of input for its crew slot. Call before Watch.Tick. seq: input number. hull: the boat now.
        public Command Step(int seq,Frame hull)
        {
            left=99;var cmd=Work(seq,hull);
            if(Self.Mode!=Mode.Deck)return cmd;    // Everybody swims as fast as they can.
            // Walks the last bit. A running step is 11 cm, which overshoots the spot beside a tuna and is refused at the rail.
            if(pace>1 && cmd.Z>.95f && left>.2f)cmd.Keys|=Buttons.Sprint;
            cmd.Z=MathF.Min(cmd.Z,pace);
            return cmd;
        }
        Command Work(int seq,Frame hull)
        {
            this.seq=seq;this.hull=hull;
            var self=Self;
            var cmd=new Command{Seq=seq,Yaw=self.Yaw};
            if(wait>0)wait--;
            if(w.Ship!=null)CountNeutral(w.Ship);
            if(self.Mode==Mode.Swim){Swim(ref cmd,self);return cmd;}
            if(self.Mode!=Mode.Deck || self.Partner!=0){Doing="";return cmd;} // Fallen, carried or climbing.
            if(Repair(ref cmd) || Braces(ref cmd))return cmd;
            if(!Working){if(FreeHands(ref cmd))Doing="Standing by";return cmd;}
            Doing="Nothing to do yet";
            if(w.Ship!=null)Heron(ref cmd);
            else if(w.Crab!=null)Northbound(ref cmd);
            else Small(ref cmd);
            return cmd;
        }
        void Swim(ref Command cmd,Sailor self)
        {
            Doing="In the water";
            V to=hull.World(Deck.Ladder)-self.Pos;                      // The way to the stern ladder, in the world.
            cmd.Yaw=MathF.Atan2(to.X,to.Z)*57.29578f;cmd.Z=1;
            if(Deck.Nearby(hull.Local(self.Pos),self.Mode,w.Cargo)==Fixture.Ladder && Ready())w.Act(slot,ActionKey.Use,hull);
        }
        // A press may happen now. Starts the pause before the next one.
        bool Ready(){if(wait>0)return false;wait=Pause;return true;}
        // Walks towards a place. True once it stands there. at: deck metres, at the height of that deck. near: how close is close enough, metres.
        bool Go(ref Command cmd,V at,float near=.15f)
        {
            var self=Self;
            if(MathF.Abs(self.Pos.Y-at.Y)<.6f && Footpath.Range(self.Pos,at)<=near)return true;
            left=Footpath.Range(self.Pos,at);
            if(path.Step(ref cmd,self,at,near) is V foot)Climb(ref cmd,foot);
            return false;
        }
        // Uses the inside ladder it stands at. foot: its standing place there.
        void Climb(ref Command cmd,V foot)
        {
            if(w.Ship!=null)                                            // With R while a loose crate beside it has E.
            {
                if(Ready() && !w.ShipRequest(Id,++click,foot.Z>0?Minnow.Heron.Job.Escape:Minnow.Heron.Job.Ladder,w.Ship.Plant.Context(slot)==Minnow.Heron.Job.Pickup,hull))path.Shun(foot);
            }
            else if(w.Crab!=null && Ready())w.CrabRequest(Id,++click,CrabJob.Ladder,hull);
        }
        // Looks at a point on the deck. at: deck metres.
        void Look(ref Command cmd,V at)
        {
            var self=Self;V d=at-self.Pos-V.UnitY*(self.Height-.15f);
            cmd.Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;
            cmd.Pitch=Math.Clamp(-MathF.Atan2(d.Y,MathF.Sqrt(d.X*d.X+d.Z*d.Z))*57.29578f,-83,83);
        }
        // Puts down whatever it holds. True once both hands are free.
        bool FreeHands(ref Command cmd)
        {
            var self=Self;var fish=w.Fishing;int rail=fish.Owned(Id); // rail: the rod or fish it has, or -1.
            if(rail>=0)
            {
                var rod=fish.At(rail);
                if(rod.Phase!=RodPhase.Held)w.FishRequest(Id,FishAction.Rack,rail,rod.Revision,hull);
                else if(!RodFish.Sells(fish.Kind(rod)))w.FishRequest(Id,FishAction.Deposit,rail,rod.Revision,hull); // Over the side.
                else if(fish.Hold.Room)Deposit(ref cmd,rail,rod);      // A fish in its arms goes in the ice first.
                else w.FishRequest(Id,FishAction.DropFish,rail,rod.Revision,hull);
                return false;
            }
            if(fish.Hold.Carrier==Id){w.FishRequest(Id,FishAction.Return,-1,fish.Hold.Revision,hull);return false;}
            if(self.Hands>=HandPose.Crate){w.Act(slot,ActionKey.Drop,hull);return false;}
            return FreeGear(ref cmd);
        }

        // Pumps, patches and clears weed, before any other work. True while there is something to see to.
        bool Repair(ref Command cmd)
        {
            var water=w.Risk.Water;ref var self=ref w.Crew[slot];
            bool danger=w.Risk.Enabled!=0 && w.Risk.End==Loss.None;
            int open=water.Holes;                                       // Seams that leak, Bilge.Port and Bilge.Starboard.
            if(open==0 && self.Patch!=0)self.Patch=0;                   // Somebody else shut the last seam. The spare patch goes back.
            if(water.Total==0 && water.Pump==0)pumping=false;
            bool leak=danger && open!=0,wet=danger && water.Total>0 && water.Pump==0,dry=pumping && water.Pump!=0 && water.Total==0 && water.Holes==0;
            if(!leak && !wet && !dry && w.Readings.Blocked==0)return false;
            Doing=leak?"Mending the hull":wet || dry?"At the bilge pump":"Clearing the engine intake";
            if(!FreeHands(ref cmd))return true;
            bool bare=self.Patch==0 && ((open&Bilge.Port)!=0 && w.Readings.Plate(Bilge.Port)==0 || (open&Bilge.Starboard)!=0 && w.Readings.Plate(Bilge.Starboard)==0); // A seam still wants a patch, and it has none.
            if(!leak || water.Pump==0 || bare)
            {
                if(!Go(ref cmd,Deck.Hatch,.4f))return true;
                Look(ref cmd,Deck.Hatch);
                if(!w.HatchOpen){if(Ready())w.Act(slot,ActionKey.OpenHatch,hull);}
                else if(leak || wet || dry)
                {
                    if(!Ready())return true;
                    if(!dry && water.Pump==0)pumping=true;
                    w.Safety(Id,dry?SafetyAction.PumpOff:water.Pump==0?SafetyAction.PumpOn:SafetyAction.TakePatch,self.Revision,hull);
                }
                else
                {
                    // One strand after the other, with the hook at the angle where it gives. It lets go after each.
                    int clear=w.Readings.Clear;
                    cmd.Panel=(byte)(Weed.Hook+Weed.Give(w.Readings.Blocked,Weed.Strand(clear)));
                    if(Weed.Pull(clear)>0 || seq%8!=0)cmd.Keys=Buttons.Work;
                }
                return true;
            }
            int side=(open&Bilge.Port)!=0?Bilge.Port:Bilge.Starboard; // The seam it works at: one without a plate while it carries a patch.
            if(open==3 && (self.Patch!=0?w.Readings.Plate(side)!=0:w.Readings.Plate(side)==0))side=3-side;
            if(!Go(ref cmd,Danger.Seam(side),.5f))return true;
            Look(ref cmd,Danger.Seam(side)+V.UnitX*(side==Bilge.Port?-.5f:.5f)+V.UnitY*.5f);
            int plate=w.Readings.Plate(side);
            if(!Plate.Turns(plate,bolt))bolt=Plate.Opposite(bolt);      // The bolt across seats faster.
            for(int b=0;b<Plate.Bolts && !Plate.Turns(plate,bolt);b++)bolt=b;
            cmd.Panel=(byte)(Plate.First+bolt);
            cmd.Keys=Plate.Surging(w.Risk.Until)?Buttons.Brace:Buttons.Work; // Leans on the plate through every surge.
            return true;
        }
        int bolt;                                 // Bolt of the plate it turns now, 0 to 3.

        // Holds on in the last seconds before a squall strikes.
        bool Braces(ref Command cmd)
        {
            var r=w.Risk;
            if(!r.Alert || Danger.InCabin(Self.Pos))return false;
            float eta=r.Spatial?r.Plan(w.Fishing.TripSeed).Eta(hull):r.Until*Motor.Dt; // Seconds until it is here.
            if(eta>3)return false;
            Doing="Holding on";cmd.Keys=Buttons.Brace;return true;
        }
    }

    // Finds the way over the deck for the deckhand, up and down stairs and inside ladders. It learns where a person can stand as it goes and
    // forgets it when the deck changes.
    sealed class Footpath
    {
        const float Cell=.1f;                     // Spacing of the grid, metres.
        readonly Watch w;                         // The boat.
        readonly Dictionary<(int x,int z,int y),float> floor=new Dictionary<(int,int,int),float>(); // Height of the deck at a grid point, NaN where nobody can stand.
        (Boat,RailKit,int,int) deck;             // What the grid was learnt for: boat, rail gear, ballast side, and a full net on the Heron's deck.
        List<V> route=new List<V>();              // Points still ahead, deck metres.
        V goal=new V(99);                         // Where the route leads.
        int rest;                                 // Ticks until it looks for a way again after finding none.
        int blocked,shun;                         // Number in Ladders() of the end where a climb was refused, and ticks of walking for which it is left out.
        internal Footpath(Watch w){this.w=w;}
        // Takes another way for ten seconds of walking, enough to reach the other ladder. foot: where it stood when the climb was refused, because a
        // crate or somebody is at the other end. The ladder meant is the nearest one on that deck.
        internal void Shun(V foot)
        {
            var rungs=Ladders();shun=500;goal=new V(99);
            blocked=Enumerable.Range(0,rungs.Length).Where(i=>MathF.Abs(rungs[i].Y-foot.Y)<1.2f).OrderBy(i=>Range(rungs[i],foot)).First();
        }
        internal static float Range(V a,V b)=>MathF.Sqrt((a.X-b.X)*(a.X-b.X)+(a.Z-b.Z)*(a.Z-b.Z));

        // Turns cmd into a step towards at. Returns the ladder to use when the way goes on up or down it, else null. self: the walker now.
        // near: how close to it will do, metres.
        internal V? Step(ref Command cmd,Sailor self,V at,float near)
        {
            var now=(Deck.Boat,w.Fitted,w.Cargo,Deck.Boat==Boat.BlueHeron && HeronHull.Bagged?HeronHull.Hanging?2:1:0);
            if(now!=deck){deck=now;floor.Clear();goal=new V(99);}
            if(rest>0)rest--;
            if(shun>0)shun--;
            bool lost=route.Count==0 || Range(self.Pos,route[0])>.6f && MathF.Abs(self.Pos.Y-route[0].Y)<1; // Off the route.
            if(Range(goal,at)>.08f || MathF.Abs(goal.Y-at.Y)>.6f || lost && rest==0){goal=at;route=Find(self.Pos,at,near);rest=route.Count==0?50:10;}
            while(route.Count>1 && Range(self.Pos,route[0])<.16f && MathF.Abs(self.Pos.Y-route[0].Y)<1)route.RemoveAt(0);
            if(route.Count==0)return null;        // No way there now.
            V to=route[0]-self.Pos;
            if(MathF.Abs(to.Y)>1){cmd.Yaw=self.Yaw;return self.Pos;}
            cmd.Yaw=MathF.Atan2(to.X,to.Z)*57.29578f;cmd.Z=1;
            return null;
        }
        // Standing places at the two ends of each inside ladder of this boat, in pairs.
        static V[] Ladders()=>Deck.Boat==Boat.Northbound?NorthboundHull.Ladders:Deck.Boat==Boat.BlueHeron?heron:none;
        static readonly V[] none=new V[0],heron={new V(-1.22f,1.08f,13.31f-HeronHull.Mid),new V(-.76f,HeronHull.Low,13.37f-HeronHull.Mid),
            new V(1.57f,0,3.47f-HeronHull.Mid),new V(1.36f,HeronHull.Low,4.15f-HeronHull.Mid)};
        // The deck at grid point (x,z) for feet that come from height y, or NaN where nobody can stand.
        float Height(int x,int z,float y)
        {
            var key=(x,z,(int)MathF.Round(y*5));
            if(floor.TryGetValue(key,out float h))return h;
            var p=new V(x*Cell,y,z*Cell);
            h=float.NaN;
            if(Deck.Supported(p))
            {
                float f=Deck.Floor(p);
                if(MathF.Abs(f-y)<.4f)
                {
                    p.Y=h=f;
                    for(int k=0;k<4;k++)          // A little room all round, because it never walks exactly from point to point.
                    {
                        var q=p+new V(k%2==0?.04f:-.04f,0,k<2?.04f:-.04f);
                        if(Deck.Blocked(q,1.78f,w.Cargo) || Rigging.Blocked(w.Fitted,q,1.78f))h=float.NaN;
                    }
                }
            }
            return floor[key]=h;
        }
        // Shortest way from one place to within near metres of another, which may be inside something solid. Empty when there is none.
        List<V> Find(V from,V to,float near)
        {
            (int x,int z,int y) Key(V p)=>((int)MathF.Round(p.X/Cell),(int)MathF.Round(p.Z/Cell),(int)MathF.Round(p.Y));
            var start=Key(from);var end=Key(to);
            var came=new Dictionary<(int,int,int),((int,int,int) last,V at)>{[start]=(start,from)}; // The point before each one reached, and where it is.
            var open=new Queue<(int x,int z,int y)>();open.Enqueue(start);
            var rungs=Ladders();bool hands=w.Crew[w.Find(Deckhand.Id)].Hands<HandPose.Crate;        // hands: free to climb.
            var found=start==end;
            while(open.Count>0 && !found)
            {
                var c=open.Dequeue();var here=came[c].at;
                if(Range(here,to)<=near*.8f && MathF.Abs(here.Y-to.Y)<.6f){end=c;break;}
                void Reach((int,int,int) next,V p)
                {
                    if(came.ContainsKey(next))return;
                    came[next]=(c,p);open.Enqueue(next);
                }
                for(int n=0;n<4 && !found;n++)
                {
                    int x=c.x+(n==0?1:n==1?-1:0),z=c.z+(n==2?1:n==3?-1:0);
                    if(x==end.x && z==end.z && MathF.Abs(here.Y-to.Y)<.6f){Reach(end,to);found=true;break;}
                    float h=Height(x,z,here.Y);
                    if(!float.IsNaN(h)){var p=new V(x*Cell,h,z*Cell);Reach(Key(p),p);}
                }
                if(hands)for(int i=0;i<rungs.Length;i++)
                    if(MathF.Abs(here.Y-rungs[i].Y)<.5f && Range(here,rungs[i])<.15f && !(shun>0 && i==blocked))Reach(Key(rungs[i^1]),rungs[i^1]);
            }
            var way=new List<V>();
            if(!found && !came.ContainsKey(end))return way;
            for(var c=end;c!=start;c=came[c].last)way.Add(came[c].at);
            way.Reverse();if(way.Count==0)way.Add(to);
            return way;
        }
    }
}
