using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Places on the quay where E opens part of the company desk. Desk is the whole desk. From Bar on they are on Lantern Row,
    // where E opens that counter's own menu.
    public enum Stop : byte { None, Desk, Outfitter, Gear, Boats, Bar, Slots, Wheel, Pearl }

    // Walking around Gull Inlet between trips. Nothing here runs at sea or touches the company books.
    // The crewed boat lies alongside with her stern at the gangway, level and still, so feet are plain world metres.
    // A person ashore, or aboard while in port, is in Mode.Ashore. Velocity.Y is zero while they stand on something.
    public static class Quayside
    {
        public const float Top=.702f;                     // Quay planks above flat water, metres.
        public const float Landing=.75f;                  // Gangway planks above flat water.
        const float step=.45f;                            // Highest step a person walks up.
        const float slope=.1f;                            // Metres. Falling feet this far under a floor land on it. The Blue Heron's steps rise .07 under a sprint in one tick. The Northbound's stairs rise up to .14, and there step lifts them.
        const float hips=.32f;                            // Feet this far under the sea start to swim, as in Motor.
        // The gangway, measured from Harbor.Berth. Seaward end depends on the boat, see GangwayEnd.
        public const float GangwayAft=-10.4f,GangwayFore=-7.7f,QuayEdge=-11.4f;
        public static float GangwayEnd(Boat boat)=>boat==Boat.Northbound?-7.4f:boat==Boat.BlueHeron?-4.5f:-8.2f;
        // Where that boat's deck origin lies while she is in port.
        public static V Moored(Boat boat)=>Harbor.Berth+(boat==Boat.Northbound?new V(-6.3f,0,GangwayFore+NorthboundHull.Mid):
            boat==Boat.BlueHeron?new V(-7.75f,0,GangwayFore+9.1f):new V(-8.85f,0,GangwayFore+5.5f));

        // Steps over the Blue Heron's stern, in her deck metres: aft edge, forward edge, height.
        public const float StileX=2.63f,StileHalf=.5f;    // Middle and half width, over her own boarding ladder.
        public static readonly (float aft,float fore,float top)[] Stile={
            (-11,-10.7f,-.31f),(-10.7f,-10.4f,-.07f),(-10.4f,-10.1f,.17f),(-10.1f,-9.8f,.41f),(-9.8f,-9.5f,.65f),
            (-9.5f,-8.75f,.87f),(-8.75f,-8.5f,.58f),(-8.5f,-8.25f,.29f)};

        // The Blue Heron lies stern to the south end of the quay for any company that could still buy her. She is only
        // there in port, where nobody drives, so she never blocks a boat. ShowGang is the platform to her stern.
        public static bool OnShow(Company b)=>b?.Trade!=null && !b.Trade.Owns(Installation.Heron);
        public static readonly Frame Display=Level(Harbor.Berth+new V(-11.37f,HeronHull.Float,-28.95f),Quaternion.CreateFromAxisAngle(V.UnitY,MathF.PI));
        static Frame Level(V origin,Quaternion turn)=>new Frame(origin,turn,V.Zero,V.Zero,origin);
        public const float ShowLeft=-15.6f,ShowRight=-12.4f,ShowAft=-19.9f,ShowFore=-16.95f; // Edges from Harbor.Berth.

        // Both inside ladders of the Blue Heron, in her deck metres: landing on deck, then landing in the hold.
        // The same places as HeronWatch, which measures from the transom.
        static readonly (V deck,V hold)[] ladders={
            (new V(1.57f,0,3.47f-HeronHull.Mid),new V(1.36f,HeronHull.Low,4.15f-HeronHull.Mid)),
            (new V(-1.22f,1.08f,13.31f-HeronHull.Mid),new V(-.76f,HeronHull.Low,13.37f-HeronHull.Mid))};
        // Is this person below deck on any boat in port? show: the Blue Heron is on display.
        public static bool Below(V feet,Frame hull,bool show)=>
            Deck.InHold(hull.Local(feet)) || show && HeronHull.InHold(Display.Local(feet));
        const float reach=.8f; // Metres from the feet to an end of a Northbound ladder, as at sea.
        // Other end of the inside ladder within reach, world metres. False when there is none.
        public static bool Ladder(V feet,Frame hull,bool show,out V other)
        {
            other=default;
            if(Deck.Boat==Boat.Northbound)
            {
                var ends=NorthboundHull.Ladders;V own=hull.Local(feet); // Pairs of ends, bottom first, and the feet, in her deck metres.
                for(int i=0;i<ends.Length;i++)
                    if(V.Distance(own,ends[i])<=reach){other=hull.World(ends[i^1]);return true;}
            }
            if(Deck.Boat!=Boat.BlueHeron && !show)return false;
            var ship=Deck.Boat==Boat.BlueHeron?hull:Display;               // Only one Blue Heron is ever in port.
            V p=ship.Local(feet);bool below=HeronHull.InHold(p);
            foreach(var (deck,hold) in ladders)
            {
                if(V.Distance(p,below?hold:deck)>1.1f)continue;
                other=ship.World(below?deck:hold);return true;
            }
            return false;
        }

        // Rescue ladder on the quay face. A swimmer who reaches Foot climbs out at Head.
        public static readonly V Foot=Harbor.Berth+new V(-11,0,-13.2f),Head=Harbor.Berth+new V(-12.4f,Top,-13.2f);

        // Where to stand, and how near, to use each stop.
        public static readonly (Stop kind,string name,V point)[] Stops={
            (Stop.Desk,"Buyer and crew desk",Harbor.Berth+new V(-15,Top,-3.4f)),
            (Stop.Outfitter,"Outfitter",Harbor.Berth+new V(-15,Top,12.6f)),
            (Stop.Gear,"Boat gear",Harbor.Berth+new V(-13.9f,Top,14.6f)),
            (Stop.Boats,"Boats for sale",Harbor.Berth+new V(-14.9f,Top,-13.6f))};
        public static bool OnRow(Stop stop)=>stop>=Stop.Bar;
        public const float Reach=1.3f;
        public static Stop Near(V feet)
        {
            var found=Stop.None;float best=Reach*Reach; // Nearest stop so far and its squared distance.
            foreach(var stop in Stops)
            {
                float d=V.DistanceSquared(feet,stop.point);
                if(d<best){best=d;found=stop.kind;}
            }
            foreach(var stop in LanternRow.Stops)
            {
                float d=V.DistanceSquared(feet,Harbor.Berth+stop.point);
                if(d<best){best=d;found=stop.kind;}
            }
            return found;
        }

        // Solid things on the quay, measured from Harbor.Berth. InletArt draws them.
        public static readonly Block[] Props=Build();
        static Block[] Build()
        {
            var list=new System.Collections.Generic.List<Block>{
                new Block("Pack house",-17.45f,3,0,2,6,34),
                new Block("Crane",-14.1f,1.45f,8,1.38f,1.5f,1.6f),
                new Block("Scale",-13.8f,.95f,2.01f,1.75f,.6f,1),
                new Block("Scale readout",-15,1.45f,2.7f,.3f,1.5f,.6f),
                new Block("Ice chute",-16.2f,2.3f,3.75f,1.6f,1.8f,.63f),
                new Block("Full totes",-14.97f,1.5f,-5.6f,1.9f,1.7f,.95f),
                new Block("Empty totes",-13.55f,1.35f,-6.5f,.65f,1.3f,2.8f),
                new Block("Pots",-13.62f,1.3f,-10.23f,1.25f,1.2f,2.8f),
                new Block("Pot floats",-16.42f,1.5f,5.78f,.3f,1.6f,1.8f),
                new Block("Sol",-13.8f,1.6f,1.3f,.5f,1.8f,.4f),
                new Block("Mac",-13,1.6f,10.85f,.5f,1.8f,.5f),
                new Block("Crew desk",-15.95f,1.22f,-3.4f,.7f,1.04f,1.7f),
                new Block("Outfitter counter",-15.95f,1.22f,12.6f,.7f,1.04f,2.2f),
                new Block("Gear stand",-13.9f,1.3f,15.95f,2.6f,1.2f,1.1f),
                new Block("Boat board",-15.95f,1.7f,-13.6f,.3f,2,2.4f)
            };
            for(int i=-6;i<=6;i++)list.Add(new Block("Edge post",-11.76f,1.05f,i*2.51f,.4f,.7f,.4f));
            list.AddRange(LanternRow.Solids);
            return list.ToArray();
        }

        // Height of the highest thing to stand on under p that is no higher than limit, or minus infinity over water.
        // p, limit: world metres. hull: the crewed boat. show: the Blue Heron is on display.
        static float Floor(V p,float limit,Frame hull,bool show)
        {
            float best=float.NegativeInfinity;
            void Try(float y){if(y<=limit && y>best)best=y;}
            V q=p-Harbor.Berth;                           // From the berth.
            if(q.X>=-16.5f && q.X<=QuayEdge && MathF.Abs(q.Z)<=17)Try(Top);
            Try(LanternRow.Floor(q,limit));
            if(q.X>=-11.55f && q.X<=GangwayEnd(Deck.Boat) && q.Z>=GangwayAft && q.Z<=GangwayFore)Try(Landing);
            if(show && q.X>=ShowLeft && q.X<=ShowRight && q.Z>=ShowAft && q.Z<=ShowFore)Try(Landing);
            Aboard(hull,Deck.Boat);
            if(show)Aboard(Display,Boat.BlueHeron);
            return best;
            void Aboard(Frame ship,Boat boat)
            {
                V deck=ship.Local(p);                     // In her deck metres. The height picks the storey.
                bool heron=boat==Boat.BlueHeron;          // The crew's own, or the one on display.
                if(heron?HeronHull.Supported(deck):Deck.Supported(deck))Try(ship.Origin.Y+(heron?HeronHull.Floor(deck):Deck.Floor(deck)));
                if(!heron || MathF.Abs(deck.X-StileX)>StileHalf)return;
                foreach(var tread in Stile)
                    if(deck.Z>=tread.aft && deck.Z<=tread.fore)Try(ship.Origin.Y+tread.top);
            }
        }
        // Way through the boat's own stern: Tin Minnow's gap in the rail, the steps over the Heron's transom,
        // or the Northbound's transom gap, which is one step up from the gangway. It is as wide as the steps are: whoever
        // comes down on an edge that is outside it can't move.
        static bool Doorway(V deck,Boat boat)=>boat==Boat.Northbound ?
            MathF.Abs(deck.X-NorthboundHull.Landing.X)<.35f && deck.Z>-17.4f && deck.Z<-16.4f :
            boat==Boat.BlueHeron ?
            MathF.Abs(deck.X-StileX)<=StileHalf && deck.Z>-11.2f && deck.Z<-8.2f :
            MathF.Abs(deck.X)<.5f && deck.Z>-6.2f && deck.Z<-5;
        // height: standing or crouched, metres. A kit on the rail is not drawn in port, so it is not solid here.
        static bool Blocked(V p,float height,Frame hull,bool show)
        {
            foreach(var prop in Props)
                if(prop.Contains(p-Harbor.Berth,Deck.Radius,height))return true;
            V deck=hull.Local(p);
            if(!Doorway(deck,Deck.Boat) && Deck.Blocked(deck,height,0))return true;
            if(!show)return false;
            deck=Display.Local(p);
            return !Doorway(deck,Boat.BlueHeron) && HeronHull.Stops(deck);
        }

        // As Motor.Wedged: no room for a step to any side, even crouched. p: world metres.
        public static bool Wedged(V p,Frame hull,bool show)
        {
            for(int k=1;k<=4;k++)
            {
                V next=p+Motor.Out[k]*Motor.Nudge;
                next.Y=MathF.Max(next.Y,Floor(next,p.Y+step,hull,show)); // Up a step, as Step goes.
                if(!Blocked(next,1.16f,hull,show))return false;
            }
            return true;
        }

        // Puts sailor s in port on foot. point: world metres.
        public static void Place(ref Sailor s,V point)
        {
            s.Board(point);s.Mode=Mode.Ashore;
        }
        public static bool Ashore(V p)=>p.X<=Harbor.Berth.X+QuayEdge && p.Z>=Harbor.Berth.Z-17 || LanternRow.On(p-Harbor.Berth); // On the quay or Lantern Row rather than the gangway or the boat.
        // Clear place on the quay for crew slot 0-5, used when the boat under them is replaced.
        public static V Spot(int slot)=>Harbor.Berth+new V(-12.6f-slot%2,Top,-1.6f+slot/2);

        // One fixed tick on foot in port. The host and a predicting guest run the same code.
        public static void Step(ref Sailor s,Command input,Frame hull,ISea sea,bool show)
        {
            if(s.Mode==Mode.Swim)
            {
                Motor.Step(ref s,input,hull,hull,sea,0);
                s.Pos=InletShore.Swimmer(s.Pos,hull,true);
                if(show)s.Pos=Around(s.Pos);
                if(Fishery.Flat(s.Pos-Foot).Length()<1)Place(ref s,Head);
                return;
            }
            if(s.Mode!=Mode.Ashore)return;
            s.Yaw=input.Yaw;s.Pitch=input.Pitch;
            V own=hull.Local(s.Pos);                      // Their feet in the crewed boat's deck metres, for the Northbound's crab chute.
            float speed=s.Velocity.Y-9.81f*Motor.Dt;      // Up, m/s, after this tick's pull of gravity.
            if(NorthboundHull.Slide(ref own,speed*Motor.Dt,Motor.ChutePull*Motor.Dt,s.Thrown!=0))
            {
                bool down=own==NorthboundHull.Receiver;   // They reached the bottom.
                s.Pos=hull.World(own);s.Velocity=down?V.Zero:V.UnitY*speed;
                if(down)s.Thrown=0;
                return;
            }
            s.Duck=(byte)(input.Has(Buttons.Duck) || Blocked(s.Pos,1.78f,hull,show)?1:0);
            V from=s.Pos;                                 // Where this tick started.
            // This tick's move. Slapped into the air, a person flies on and cannot steer until they come down.
            V wish=s.Thrown!=0?Fishery.Flat(s.Velocity)*Motor.Dt:
                Motor.Wish(input)*((s.Duck==1?1.95f:input.Has(Buttons.Sprint)?5.6f:3.35f)*Motor.Dt);
            for(int axis=0;axis<2;axis++)                 // East-west, then north-south, so people slide along walls.
            {
                V next=s.Pos+(axis==0?V.UnitX*wish.X:V.UnitZ*wish.Z);
                float rise=Floor(next,s.Pos.Y+step,hull,show); // Climb a step only from the ground, never while falling. Down onto stairs or a ramp, though, or their feet sink through it.
                if(rise>next.Y && (s.Velocity.Y==0 || s.Velocity.Y<0 && rise<next.Y+slope))next.Y=rise;
                if(!Blocked(next,s.Height,hull,show))s.Pos=next;
            }
            s.Velocity.X=(s.Pos.X-from.X)/Motor.Dt;s.Velocity.Z=(s.Pos.Z-from.Z)/Motor.Dt; // For the walking animation.
            float floor=Floor(s.Pos,s.Pos.Y+.02f,hull,show);
            // Walking down a step follows it. Anything deeper is a fall.
            if(s.Velocity.Y==0 && s.Pos.Y-floor<=step)s.Pos.Y=floor;
            if(s.Velocity.Y==0 && s.Pos.Y<=floor && input.Has(Buttons.Jump) && s.Duck==0)s.Velocity.Y=5.15f;
            else if(s.Pos.Y<=floor && s.Velocity.Y<=0){s.Velocity.Y=0;s.Thrown=0;return;} // Down again, even straight off a low ceiling.
            s.Velocity.Y-=9.81f*Motor.Dt;
            V fall=s.Pos+V.UnitY*(s.Velocity.Y*Motor.Dt);
            if(s.Velocity.Y<=0 && fall.Y<=floor){fall.Y=floor;s.Velocity.Y=0;s.Thrown=0;}
            else if(Blocked(fall,s.Height,hull,show))
            {
                if(s.Velocity.Y<=0)s.Thrown=0;
                s.Velocity.Y=0;return; // A roof overhead, or standing on a rail or a crate.
            }
            s.Pos=fall;
            if(s.Pos.Y<=sea.Height(s.Pos)-hips && !Below(s.Pos,hull,show)) // The lower decks are under the waterline.
            {
                s.Mode=Mode.Swim;s.Duck=s.Thrown=0;
                s.Pos=InletShore.Swimmer(Motor.OutsideHull(s.Pos,hull),hull,true);
                if(show)s.Pos=Around(s.Pos);
            }
        }
        // Keeps a swimmer out of the boat on display. p: world metres.
        static V Around(V p)
        {
            V q=Display.Local(p);
            float side=HeronHull.HalfBeam(q.Z)-MathF.Abs(q.X),end=(q.Z>0?9.6f:9.34f)-MathF.Abs(q.Z); // Metres inside her side and her end.
            if(side<=0 || end<=0)return p;
            // Her stern is close to the quay, so a swimmer goes round her sides or her bow, never into that gap.
            if(side<end || q.Z<0)q.X+=q.X<0?-side:side;else q.Z+=end;
            return InletShore.Water(Display.World(q),true);
        }
    }
}
