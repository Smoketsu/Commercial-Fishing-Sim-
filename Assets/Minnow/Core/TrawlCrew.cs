using System;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // A scripted deckhand for the trawl, with ordinary movement input and key presses. The lead fits the trawl, shoots,
    // hauls and unties. Then both push the fish into the hatch, and throw in by hand what no blade can get behind.
    // The portable checks and the two-window drill use it. It is never part of normal play.
    public sealed class TrawlCrew
    {
        readonly bool lead;               // Works the winch and the cod end.
        readonly bool pushes;             // Uses a pusher. False throws every fish by hand, to compare.
        readonly DeckWalk legs=new DeckWalk(); // Finds the way between two places.
        const int few=14;                 // With no more fish than this on deck, throwing is quicker than pushing.
        V stance,aim;                     // Where to start a push, and the way to walk, deck metres.
        const float split=4,side=2;       // The lead prefers fish aft of split, model metres, and the mate those forward of it. side: worth this many metres of walking.
        bool set,pushing;                 // A push is planned, and it has begun.
        int pushed,wait;                  // Ticks of this push, and ticks until the next key press.
        int bags;                         // Cod ends untied so far.
        // The skipper sets this when enough water has been towed.
        public bool HaulNow;
        public bool Done {get;private set;} // One bag is untied and no fish lies on deck.
        public TrawlCrew(bool lead,bool pushes=true){this.lead=lead;this.pushes=pushes;}

        static V Spot(float x,float z)=>new V(x,0,z-HeronHull.Mid); // From model metres.
        static readonly V hatch=Spot(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2);

        // One tick. The arguments are those of HeronCrew.Step.
        public Command Step(int seq,Sailor self,ShipPacket seen,int seat,out Chore job,out bool alt)
        {
            job=Chore.None;alt=false;
            var still=new Command{Seq=seq,Yaw=self.Yaw};
            var w=seen.Plant;
            if(w==null || self.Mode!=Mode.Deck)return still;
            var t=w.Trawl;
            if(wait>0)wait--;
            var hand=w.Crew[seat];
            hand.Pos=self.Pos+V.UnitZ*HeronHull.Mid;hand.Active=true;
            if(t.Open)bags=1;
            int lying=0; // Fish on deck that are not falling yet.
            foreach(var f in t.Loose)if(f.Fall==0)lying++;
            Done=bags>0 && !t.Landed && t.Loose.Count==0 && !t.Holds(seat);
            Chore want;V at;
            if(lead && !t.Landed && bags==0)
            {
                at=w.NetPhase==3?Spot(2.6f,3.2f):Spot(.3f,1.45f); // Clear of the stern while the cod end comes in.
                alt=!t.On;
                want=!t.On?Chore.FitTrawl:w.NetPhase==0 || w.NetPhase==2 && HaulNow?Chore.Net:Chore.None;
            }
            else if(lead && t.Landed && !t.Open && (t.Holds(seat) || !pushes)){at=Spot(HeronTrawl.Knot.X,HeronTrawl.Knot.Y);want=Chore.Untie;}
            else
            {
                alt=!t.Holds(seat) && lying>0;
                bool stay=bags==0 || t.Landed || lying>few; // Keep the pusher, or go and get one.
                if(t.Holds(seat) && stay && lying>0)
                {
                    if(!set)Plan(t,self);
                    if(set)return Push(seq,self);
                    stay=false; // Nothing left that a blade can reach.
                }
                bool rack=pushes && t.Pushers[0].Seat!=-1 && t.Pushers[1].Seat!=-1; // Both are taken.
                if(t.Holds(seat)?!stay:pushes && !rack && bags==0){at=Spot(HeronTrawl.Rack.X,HeronTrawl.Rack.Y);want=t.Holds(seat)?Chore.HangUp:Chore.TakePusher;}
                else if(!t.Holds(seat) && lying>0 && Closest(t,self,lead,out at))want=Chore.Toss;
                else {at=lead?Spot(-.3f,6.2f):Spot(2.6f,5);want=Chore.None;}
            }
            if(DeckWalk.Range(self.Pos,at)>.2f && !(want==Chore.Toss && t.Nearest(hand.Pos,.05f)>=0))return legs.Step(seq,self,at);
            if(want!=Chore.None && wait==0 && w.Context(seat,alt)==want){job=want;wait=want==Chore.Toss?76:25;}
            return still;
        }
        // A place to stand within reach of the nearest loose fish. aft: prefer the fish aft of split, or with false those forward of it. Null for no preference.
        internal static bool Closest(HeronTrawl t,Sailor self,bool? aft,out V at)
        {
            at=self.Pos;float near=99;
            foreach(var f in t.Loose)
            {
                if(f.Fall!=0)continue;
                for(int k=0;k<8;k++) // Eight places round the fish.
                {
                    V spot=Spot(f.At.X+.55f*MathF.Cos(k*.785f),f.At.Y+.55f*MathF.Sin(k*.785f));
                    float d=DeckWalk.Range(self.Pos,spot)+(aft==f.At.Y>split?side:0);
                    if(d<near && Deck.Supported(spot) && !Deck.Blocked(spot,1.78f,0)){near=d;at=spot;}
                }
            }
            return near<99;
        }
        // Picks a fish and a place behind it from which a straight walk sweeps it towards the hatch.
        void Plan(HeronTrawl t,Sailor self)
        {
            float best=99;
            foreach(var f in t.Loose)
            {
                if(f.Fall!=0)continue;
                V fish=Spot(f.At.X,f.At.Y),way=V.Normalize(hatch-fish);
                foreach(float turn in new[]{0,.6f,-.6f,1.2f,-1.2f}) // Radians off the straight way, when a fitting is behind the fish.
                {
                    var go=V.Transform(way,System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,turn));
                    V start=fish-go*(HeronTrawl.Arm+.3f);
                    if(!Deck.Supported(start) || Deck.Blocked(start,1.78f,0))continue;
                    float cost=DeckWalk.Range(self.Pos,start)+3*MathF.Abs(turn)+(lead==f.At.Y>split?side:0);
                    if(cost<best){best=cost;stance=start;aim=go;set=true;pushing=false;}
                    break;
                }
            }
            pushed=0;
        }
        Command Push(int seq,Sailor self)
        {
            pushed++;
            if(!pushing)
            {
                if(DeckWalk.Range(self.Pos,stance)>.15f)
                {
                    if(pushed>400)set=false; // Somebody stands there.
                    return legs.Step(seq,self,stance);
                }
                pushing=true;pushed=0;
            }
            float yaw=MathF.Atan2(aim.X,aim.Z)*57.29578f;
            V blade=self.Pos+aim*HeronTrawl.Arm;
            if(pushed>190 || V.Dot(hatch-blade,aim)<.1f)set=false; // At the hatch, or stopped by something.
            // Turn first, so that the blade does not sweep sideways.
            return new Command{Seq=seq,Yaw=yaw,Z=pushed>25?1:0,Keys=pushed>25?Buttons.Reel:0};
        }
    }
}
