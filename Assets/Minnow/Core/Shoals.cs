using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Shallow water: how the bottom rises to a shore, what it does to a hull, and how it calms the sea.
    // Every player works out the same depths from the chart, so none of this is sent over the network.
    // Only the host pushes the boat.
    public static class Shoals
    {
        const float Rise=.0393f;            // Depth is Rise times the squared metres from shore. Meets the old charted slope 15 m out.
        const float Dredged=60;             // Metres round the buyer's berth that are kept deep for boats. The shore rule returns over the next 15.
        public const float Wake=10;         // Seconds ahead that the depth sounder looks along the boat's course.
        public const float Shallow=3;       // Metres of water under the keel at which the sounder comes on.
        public const float Shoaling=1;      // Metres under the keel at which it turns red.
        public const float Hard=3;          // Speed in m/s, about 6 knots, at which striking the bottom opens a seam.
        const float Stiff=150,Damp=12;      // Bottom's push back per kilogram: 1/s2 for each metre sunk in, and 1/s against sinking faster.
        const float Friction=.25f;          // Share of the weight on the bottom that resists sliding.
        const float Sunk=.8f,Most=60;       // Limits that keep one bad step gentle: metres sunk in, and push in m/s2.

        // Greatest depth allowed gap metres from a natural shore. p: the point, for the dredged harbor.
        public static float Shelve(V p,float gap)=>Rise*gap*gap+Max(0,.5f*(Dredged+15-Inlet.Range(p,Harbor.Berth)));
        // Metres of hull below flat water at rest. The keel is the height of the buoyancy probes.
        public static float Draft=>Deck.Pick(.68f,HeronHull.Draft,NorthboundHull.Draft);

        public static float Beached=>Draft*.7f; // Depth under the bow where the test menu sets her aground.

        // Water under the keel in metres on a flat sea, now and at the shallowest spot in the next Wake seconds. Never below zero.
        // depth: the bottom of the water being sailed.
        public static float Under(Frame f,Func<V,float> depth,out float ahead)
        {
            float now=float.MaxValue;
            for(int i=0;i<Hydro.Points;i++)now=Min(now,depth(f.World(Hydro.Sample(i))));
            V way=Fishery.Flat(f.Velocity)*Wake;                  // Course over the ground for that time.
            int steps=(int)Ceiling(way.Length()/2);              // One look every two metres.
            V lead=way.LengthSquared()<.01f?V.Zero:V.Normalize(way)*Hydro.Sample(9).Z; // From the middle to the leading end.
            ahead=now;
            for(int i=1;i<=steps;i++)ahead=Min(ahead,depth(Fishery.Flat(f.Origin)+lead+way*((float)i/steps)));
            ahead=Max(0,ahead-Draft);
            return Max(0,now-Draft);
        }

        // Is any part of the keel on the bottom? where: sum of the deck places that touch. X is negative for port, Z for the stern.
        public static bool Touches(Frame f,Func<V,float> depth,out V where)
        {
            bool touch=false;where=V.Zero;
            for(int i=0;i<Hydro.Points;i++)
            {
                V p=f.World(Hydro.Sample(i));
                float water=depth(p); // Zero is dry land or a wall, not bottom.
                if(water>0 && water<-p.Y){touch=true;where+=Hydro.Sample(i);}
            }
            return touch;
        }

        // Words for the crew of a boat on the bottom, null when she is afloat. held: only a tow frees her, even while a swell lifts her.
        // touch: the keel is on the bottom. end: Z of where it touches, negative for the stern.
        // call: the launch would come if called. leaving: the last launch is not gone yet.
        public static string Advice(bool held,bool touch,float end,bool call,bool leaving)
        {
            if(held)return "Hard aground"+(call?" · O  Call a tow":leaving?" · Wait for the launch to clear":"");
            return touch?"Aground · Go "+(end<0?"ahead":"astern")+(call?", or O  Call a tow":""):null;
        }

        // What the bottom does to one buoyancy probe, as acceleration of that probe's share of the boat (m/s2). Zero when afloat.
        // p, v: the probe's world place and velocity.
        public static V Push(V p,V v,Func<V,float> depth)
        {
            float water=depth(p),sunk=-water-p.Y; // Metres the probe is below the bottom.
            if(water<=0 || sunk<=0)return V.Zero; // Depth zero is a wall or dry land, which the shore colliders stop.
            const float step=.5f;                 // Metres between the two depths that give the slope.
            V n=V.Normalize(new V(depth(p+V.UnitX*step)-water,step,depth(p+V.UnitZ*step)-water)); // Straight out of the bottom.
            float push=Math.Clamp(Stiff*Min(sunk,Sunk)*n.Y-Damp*V.Dot(v,n),0,Most);
            V slide=v-n*V.Dot(v,n);               // Velocity along the bottom.
            float speed=slide.Length();
            // Never more than stops the slide within this step, so she comes to rest instead of shaking.
            return speed<1e-4f?n*push:n*push-slide/speed*Min(Friction*push,.8f*speed/Motor.Dt);
        }

        // Wave height at p against open water, 0.5 to 1. Swell dies over a shelving shore and inside the harbor.
        public static float Calm(V p,Func<V,float> depth)=>
            .5f+.5f*Min(Inlet.Ease(3,12,depth(p)),Inlet.Ease(30,110,Inlet.Range(p,Harbor.Berth)));
    }

    public sealed partial class Watch
    {
        public bool Aground {get;private set;}  // Part of the keel is on the bottom this tick.
        public int Stuck {get;private set;}     // Ticks she has been aground and all but stopped.
        public Func<V,float> Bed;                // Made-up water for tests. Null in the game.
        // Bottom of the water this trip sails in, metres down at a world point.
        public float Bottom(V p)=>Bed!=null?Bed(p):Mate?.Water?.Depth(p)??Soundings.Depth(p);

        void ResetGround(){Aground=false;Blows.Clear();Stuck=0;ResetTow();}
        // Host, once a tick. f: the hull. Hitting the bottom at speed opens the seam on the side that struck.
        void StepGround(Frame f)
        {
            bool touch=Shoals.Touches(f,Bottom,out V where);
            float speed=Fishery.Flat(f.Velocity).Length();
            // Bouncing on a swell lifts her for a moment. She only counts as afloat again once Stuck has run down.
            bool hit=touch && !Aground && Stuck==0 && speed>Shoals.Hard;
            if(hit && Risk.Enabled!=0 && Risk.End==Loss.None)
                Risk.Water.Holes|=(byte)(where.X<0?Bilge.Port:Bilge.Starboard);
            if(hit)StrikeBottom(f,where);
            Aground=touch;
            // The cap lets her count as afloat a second after she floats free, however long she lay there.
            Stuck=touch?speed<.5f?Math.Min(Stuck+1,250):Math.Max(Stuck,1):Math.Max(0,Stuck-5);
            StepTow(f,hit);
        }
    }
}
