using System;
using System.Collections.Generic;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // A scripted worker for the Blue Heron. It walks with ordinary movement input and presses E or R at the
    // stations, so one catch goes from the sea to a latched rack. The portable checks and the two-window drill
    // both use it. It is never part of normal play.
    public sealed class HeronCrew
    {
        readonly int bay;                 // Rack that takes every box. 1 is the port side, second from aft. A rack takes eight.
        readonly bool stower;             // True works the hold. False works the net, the benches and the chute.
        readonly int catchFish;           // Shoot and haul only with this many fish in the ring.
        readonly DeckWalk walk=new DeckWalk();
        readonly BenchHand bench=new BenchHand(); // Plays the games at the three benches.
        int wait;                         // Ticks until the next press, so that the answer can arrive first.
        int set;                          // Ticks the net has lain in the water.
        int hauls;                        // Nets hauled so far.
        // Deckhand: ready to shoot, or the net is out and ready to haul. The skipper may move the boat now.
        public bool AtNet {get;private set;}
        // Deckhand: at the port rail, looking at the net. The net drum hides the ring from the winch controls.
        public bool Watching {get;private set;}
        // Stower: every box is racked and the gate is shut.
        public bool Done {get;private set;}
        public HeronCrew(bool stower,int catchFish=4,int bay=1){this.stower=stower;this.catchFish=catchFish;this.bay=bay;}

        // One tick of input. seq: input number. self: this player as the screen sees them. seat: crew slot, 0 to 5.
        // job and alt: the press to send now, or Job.None. alt is true for R and false for E.
        public Command Step(int seq,Sailor self,ShipPacket seen,int seat,out Chore job,out bool alt)
        {
            job=Chore.None;alt=false;AtNet=Watching=false;
            var still=new Command{Seq=seq,Yaw=self.Yaw};
            var w=seen.Plant;
            if(w==null || self.Mode!=Mode.Deck)return still;
            if(wait>0)wait--;
            set=w.NetPhase==2?set+1:0;
            var want=Plan(w,seen,self,out V at,out alt);
            var hand=w.Crew[seat];
            hand.Pos=self.Pos+V.UnitZ*HeronHull.Mid;hand.Active=true;
            if(Range(self.Pos,at)>.15f)return walk.Step(seq,self,at);
            if(want is Chore.Sort or Chore.Cut or Chore.Pack && bench.Step(ref still,w.Trawl,want==Chore.Sort?0:want==Chore.Cut?1:2,seat,hand.Pos))return still;
            if(want!=Chore.None && wait==0 && w.Context(seat,alt)==want){job=want;wait=want==Chore.Toss?76:25;if(want==Chore.Net && w.NetPhase==2)hauls++;}
            return still;
        }
        static float Range(V a,V b)=>DeckWalk.Range(a,b);
        // The next press and where to stand for it. at: deck metres.
        Chore Plan(HeronWatch w,ShipPacket seen,Sailor self,out V at,out bool alt)
        {
            alt=false;
            bool crate=self.Hands==HandPose.Crate;
            V Spot(float x,float z)=>new V(x,0,z-HeronHull.Mid); // Model metres, as in HeronDeck.
            if(!stower)
            {
                if(crate){at=Spot(.6f,8.67f);return w.Waiting==0 && w.Drop<=0?Chore.Load:Chore.None;}
                if(w.Trawl.Loose.Exists(f=>f.Fall==0)) // The net has dropped its fish. Each one goes into the hatch by hand.
                {
                    alt=true;at=self.Pos;
                    return w.Trawl.Nearest(self.Pos+V.UnitZ*HeronHull.Mid,.05f)>=0 || TrawlCrew.Closest(w.Trawl,self,null,out at)?Chore.Toss:Chore.None;
                }
                if(w.Cut>0){at=Spot(-1.3f,8.17f);return Chore.Pack;}
                if(w.Sorted>0){at=Spot(-1.3f,6.67f);return Chore.Cut;}
                if(w.Raw>0){at=Spot(-1.3f,5.17f);return Chore.Sort;}
                if(w.NetPhase==1 || w.NetPhase==2 && set<150) // Three seconds at the rail with the net fully out.
                {
                    at=Spot(-2.9f,3.2f);Watching=Range(self.Pos,at)<=.15f;
                    return Chore.None;
                }
                at=Spot(.3f,1.45f);
                if(hauls>0 && w.NetPhase!=2 || w.NetPhase==3)return Chore.None;
                AtNet=Range(self.Pos,at)<=.15f;
                return seen.InRing>=catchFish?Chore.Net:Chore.None;
            }
            if(self.Pos.Y>-1){at=Spot(-1.2f,13.31f);return Chore.Escape;} // Down the ladder in the wheelhouse.
            bool finished=w.Count[bay]>0 && w.Raw+w.Sorted+w.Cut+w.Waiting+w.Trawl.BoxCount()==0 && !crate && !Array.Exists(w.Crew,h=>h.Active && h.Box);
            Done=finished && w.Shut[bay] && w.Gate[bay]<=.01f;
            if(crate || finished)
            {
                at=Spot(-.45f,HeronDeck.BayZ[bay]);
                if(Done)return Chore.None;
                alt=finished || w.Shut[bay];
                return finished?w.Shut[bay]?Chore.None:Chore.Release:w.Shut[bay]?Chore.Gate:w.Gate[bay]>=.97f?Chore.Stow:Chore.None;
            }
            at=Spot(.4f,8.67f);
            return w.Waiting>0 && w.Drop<=0?Chore.Take:Chore.None;
        }
    }

    // Walks a scripted worker round the deck of the boat being sailed, with ordinary movement input.
    sealed class DeckWalk
    {
        const float cell=.1f;             // Spacing of the route grid, metres.
        List<V> route=new List<V>();      // Grid points still ahead, deck metres.
        V goal=new V(99);                 // Where the route leads.
        internal static float Range(V a,V b)=>MathF.Sqrt((a.X-b.X)*(a.X-b.X)+(a.Z-b.Z)*(a.Z-b.Z));
        // One tick of input towards at. seq: input number. self: the walker now.
        // around: a post where a crewmate stands, to walk clear of. Null for none.
        public Command Step(int seq,Sailor self,V at,V? around=null)
        {
            if(Range(goal,at)>.01f || route.Count==0 || Range(self.Pos,route[0])>.6f){goal=at;route=Route(self.Pos,at,around);}
            while(route.Count>1 && Range(self.Pos,route[0])<.16f)route.RemoveAt(0);
            V to=(route.Count>0?route[0]:at)-self.Pos;
            // Sprint is off, so the walk is the pace a new player would keep.
            return new Command{Seq=seq,Yaw=MathF.Atan2(to.X,to.Z)*57.29578f,Z=1};
        }
        // Shortest way over the grid of places where a person can stand. Empty when there is none.
        static List<V> Route(V from,V to,V? around)
        {
            (int,int) Cell(V p)=>((int)MathF.Round(p.X/cell),(int)MathF.Round(p.Z/cell));
            V Point((int x,int z) c){var p=new V(c.x*cell,from.Y,c.z*cell);p.Y=Deck.Floor(p);return p;}
            var start=Cell(from);var end=Cell(to);
            var came=new Dictionary<(int,int),(int,int)>{[end]=end};var open=new Queue<(int,int)>();open.Enqueue(end);
            // Searched from the end, so that following "came" from the start gives the route in order.
            while(open.Count>0 && !came.ContainsKey(start))
            {
                var c=open.Dequeue();
                foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)})
                {
                    var next=(c.Item1+dx,c.Item2+dz);var p=Point(next);
                    if(came.ContainsKey(next) || next!=start && (around is V post && Range(p,post)<.75f || !Deck.Supported(p) || Deck.Blocked(p,1.78f,0)))continue;
                    came[next]=c;open.Enqueue(next);
                }
            }
            var route=new List<V>();
            if(!came.ContainsKey(start))return route;
            for(var c=start;c!=end;c=came[c])route.Add(Point(c));
            route.Add(to);
            return route;
        }
    }
}
