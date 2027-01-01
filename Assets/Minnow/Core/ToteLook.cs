using System;
using Q = System.Numerics.Quaternion;
using V = System.Numerics.Vector3;
using Pair = System.Numerics.Vector2;

namespace Minnow
{
    // How the tote is drawn: held clear of its carrier's head, and without jumps when it is let go, lands or changes hands.
    // The picture only. Where it is and what it hits is Tote's business. One of these for each picture, stepped once a frame.
    public sealed class ToteLook
    {
        const float Speed=2.5f, Spin=360;                        // How fast it eases to a new place, m/s, and to a new turn, degrees a second.
        const float Throw=.5f,Climb=.1f;                         // For up: how fast it goes up from the boat, m/s, and how far it already is above the hands, metres.
        const float Early=.04f;                                  // Seconds before it comes down in which it is already on its way without slip. A margin of one update, because Fall can't know what it bumps into on the way.
        const float Far=1.5f;                                    // Metres. If it is first seen in flight at an update and farther than this from where it was drawn, it does not glide there.

        public V Middle {get;private set;}                       // Its middle, world metres.
        public Q Turn {get;private set;}=Q.Identity;             // How it is turned, in the world.
        public V Palm {get;private set;}                         // From its middle to where the carrier's right palm touches it, metres to the right, up and forward.

        bool known;                                              // The fields below are from the last frame. False: nothing eases in the next one.
        ulong owner;                                             // Player who carried it, or 0.
        int revision,epoch;                                      // Tote.Revision and the voyage.
        ToteMode mode;                                           // What it did.
        bool body;                                               // Their body was in the picture.
        Pair held;                                               // From their feet to its middle, metres up and forward.
        float lift;                                              // How much higher than usual they hold it, over a rail, metres.
        V local;                                                 // Its middle, deck metres.
        V from;                                                  // Where the host, or this player for their own, last had it on the boat, and then where it was in the last frame on the way from there. Deck metres.
        V slip;                                                  // From the way it flies to where it is drawn once it is let go, world metres.
        bool up;                                                 // It counts as thrown up. Decided once, by the host's tote when it is first seen in flight: it goes up faster than Throw, or goes up at all and is more than Climb above the hands.
        float high;                                              // Height that it eased to in the last frame, metres above the boat's origin.

        // Forgets the last frame, so that the next one starts fresh.
        public void Clear()=>known=false;

        // One frame. box: as the host has it. hull: the boat as drawn. s: whoever carries it, or default. seen: their body is in the picture.
        // shoulder: how high that body's shoulders are, metres. cargo: side of the shifted weight. voyage: Snapshot.Epoch.
        // left: from Tote.Blend. dt: seconds since the last frame.
        public void Step(in Tote box,Frame hull,Sailor s,bool seen,float shoulder,int cargo,int voyage,float left,float dt)
        {
            bool fresh=!known || voyage!=epoch;
            bool carried=box.Mode==ToteMode.Held && s.Id!=0 && s.Id==box.Owner;
            if(carried)Carry(box,hull,s,seen,shoulder,cargo,fresh || owner!=box.Owner || revision!=box.Revision || body!=seen,dt);
            else Loose(box,hull,fresh || !Follows(box),left,dt);
            if(box.OnHull)from=box.Point;
            local=hull.Local(Middle);
            owner=carried ? box.Owner:0;revision=box.Revision;mode=box.Mode;epoch=voyage;body=seen;known=true;
        }

        // Whether what it does now, box, can come straight from what it did in the last frame. If not, updates were missed or it was put back home.
        bool Follows(in Tote box)
        {
            int step=box.Revision-revision;                      // Every change of mode adds 1, and Tote.Restore 3.
            if(step==0)return true;
            if(mode==ToteMode.Held)return step==(box.Mode==ToteMode.Flight ? 1:2); // Let go, or let go and already down.
            if(mode==ToteMode.Deck)return step==1 && box.Mode==ToteMode.Flight;    // It slid off an edge.
            return mode==ToteMode.Flight && step==1;             // It landed.
        }

        // In somebody's hands. fresh: they have just taken it.
        void Carry(in Tote box,Frame hull,Sailor s,bool seen,float shoulder,int cargo,bool fresh,float dt)
        {
            float raise=0;                                       // What lift eases to.
            V way=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            V from=(seen ? Tote.Rest(s,cargo,shoulder,out raise):box.Point)-s.Pos; // Their own view shows no body that it could go into.
            var to=new Pair(from.Y,V.Dot(from,way));
            float most=fresh || !seen ? float.MaxValue:Speed*dt; // Farthest it moves in this frame, metres.
            held=Toward(held,to,most);
            lift+=Math.Clamp(raise-lift,-most,most);
            Middle=hull.World(seen ? s.Pos+V.UnitY*held.X+way*held.Y:box.Point);
            Turn=hull.Rotation*Q.CreateFromAxisAngle(V.UnitY,s.Yaw*MathF.PI/180); // It turns with them, so that their hands stay on its sides.
            slip=V.Zero;
            // The palms lie farther forward on it when it is close, and lower when it is up over a rail, or the arms would not reach.
            Palm=new V(.281f,.02f-.14f*Math.Clamp(lift/.2f,0,1),Math.Clamp(.58f-held.Y,-.16f,.1f));
        }

        // Anywhere else. fresh: it has nothing to ease from.
        void Loose(in Tote box,Frame hull,bool fresh,float left,float dt)
        {
            V at=box.World(hull);
            float rise=box.Velocity.Y-hull.At(at).Y;             // How fast it goes up from the boat, m/s.
            // Let go between two updates: straight to where the later one has it on deck, and there in time for it. When it was let go and what it hit on the way isn't known.
            V hands=at;                                          // Where the line starts in this frame.
            bool climbed=false;                                  // It is already well above the hands that let it go.
            float soon=left+Math.Max(0,Fall(hull.Local(at),local,rise)-Early); // Seconds in which slip has to be gone.
            if(left>0)
            {
                V goal=hull.Local(at);
                if(fresh)from=goal;                              // It came from no hands on this screen.
                else if(owner!=0)
                {
                    // Just let go. The line starts where it can have been on its flight in this time, as near to the hands as that comes.
                    // The rest is slip: they turned or walked on, and the host let it go elsewhere.
                    climbed=goal.Y-from.Y>Climb;
                    V fly=Fishery.Flat(box.Velocity-hull.At(at)); // How fast it flies over the deck, level, m/s.
                    V start=goal;                                // The nearest place so far, deck metres.
                    for(int k=1;k<=64;k++)
                    {
                        float ago=(left+dt)*k/64;                // Seconds before goal.
                        // One that wasn't thrown up didn't rise either: before its fall somebody carried it at that height.
                        float fall=climbed || rise>Throw ? ago:Math.Clamp(-rise/9.81f,0,ago); // Seconds of it in which it flew.
                        V place=hull.Local(at-fly*ago-V.UnitY*(rise*fall+4.905f*fall*fall)); // Where it was then.
                        if(V.DistanceSquared(place,from)<V.DistanceSquared(start,from))start=place;
                    }
                    from=start;
                }
                hands=hull.World(from);
                at=hull.World(from=V.Lerp(from,hull.Local(at),dt/(left+dt))); // The frame's share of the time that was left before it.
            }
            float height=at.Y-hull.Origin.Y;                     // As high.
            var ahead=V.Transform(V.UnitZ,Turn);                 // The way it points now.
            // It turns to lie along the boat, in the air too. In the water it floats level and keeps its heading.
            var lies=box.Mode!=ToteMode.Floating ? hull.Rotation:fresh ? Q.Identity:Q.CreateFromAxisAngle(V.UnitY,MathF.Atan2(ahead.X,ahead.Z));
            if(!fresh && owner!=0)                               // Just let go. It eases from where the drawn hands had it.
            {
                slip=hull.World(local)-hands;up=rise>Throw || climbed && rise>0;
                if(left==0 && slip.Length()>Far)slip=V.Zero;
            }
            if(fresh || box.Mode!=ToteMode.Flight)slip=V.Zero;   // Once it is down, it is drawn where it is.
            V less=slip*Math.Min(1,Math.Max(Speed*dt/Math.Max(slip.Length(),.0001f),dt/Math.Max(soon+dt/2,dt))); // How much of it goes in this frame. The last of it before the tote comes down, which is on average half a frame before the frame that shows it.
            // Held low and dropped, it doesn't close the gap upward but waits for the falling one. If that one hops at a wall, it still moves up with it. Only one that was thrown up closes the gap on the way up.
            if(box.Mode==ToteMode.Flight && slip.Y<0 && !(up && rise>0))less.Y=Math.Max(less.Y,mode==ToteMode.Flight ? Math.Min(0,height-high):0);
            slip-=less;high=height;
            Middle=at+slip;
            // Neither slip nor the straight line from the hands draws it down into the deck or a stair.
            V low=hull.Local(Middle);
            float least=Math.Min(hull.Local(box.World(hull)).Y,Rest(low)); // As low as it may be drawn there, deck metres.
            if(low.Y<least && Deck.Supported(low))
            {
                low.Y=least;
                Middle=hull.World(low);slip=Middle-at;
            }
            float angle=2*MathF.Acos(Math.Min(1,MathF.Abs(Q.Dot(Turn,lies))))*180/MathF.PI; // Between the two, degrees.
            Turn=fresh || angle<=Spin*dt ? lies:Q.Normalize(Q.Slerp(Turn,lies,Spin*dt/angle));
        }

        // Seconds until the tote at p, deck metres, which rises at rise, m/s, is as low as it lies on the deck there or where it is drawn, whichever is higher.
        static float Fall(V p,V drawn,float rise)
        {
            float low=Rest(p),there=Rest(drawn);
            if(there<p.Y)low=Math.Max(low,there);
            return (rise+MathF.Sqrt(rise*rise+19.62f*Math.Max(0,p.Y-low)))/9.81f;
        }
        // How high its middle is when it lies on the deck below p, deck metres. Over the side it counts as the main deck, so that it is drawn clear of the boat before it falls past it.
        static float Rest(V p)=>(Deck.Supported(p) ? Deck.Floor(p):0)+Tote.HalfHeight;

        // From a to b, but no farther than most, metres.
        static Pair Toward(Pair a,Pair b,float most)
        {
            float gap=Pair.Distance(a,b);
            return gap<=most ? b:a+(b-a)*(most/gap);
        }
    }
}
