using System;
using Minnow.Heron;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where everything is aboard the Blue Heron when she sails in the main game.
    // Deck metres from the middle of the boat: +X starboard, +Y up from the main deck, +Z forward.
    // The B3 model and HeronDeck measure Z from the transom instead, so model Z = deck Z + Mid.
    public static class HeronHull
    {
        public const float Mid=9;                    // Distance from the transom to the deck origin.
        public const float Width=6.7f;               // Inside of one bulwark to the other.
        public const float Length=18;                // Transom to the front of the waterline.
        public const float Bulwark=.94f;             // Top of the side bulwarks. Jump higher than this to go over.
        public const float Low=HeronDeck.Floor;      // Hold floor, 2.33 below the main deck.
        const float headroom=Low+.78f;               // Highest a person's feet can go in the hold before the head hits the deck.
        // How she floats and drives. Vessel.Drive and the stability check use the same numbers.
        public const float DryKg=141506;             // Empty weight, from the practice scene.
        public const float Float=1.3f;               // Height of the main deck above flat water.
        public const float Draft=-Hydro.HeronKeel-Float; // Depth of the buoyancy probes at rest.
        public const float Damping=3.2f;             // How quickly heave, roll and pitch die out, 1/s.
        public const float Thrust=86000;             // Full ahead, newtons. With DragScale this gives about 10 knots.
        public const float DragScale=.5f;            // Water drag per kilogram against Tin Minnow's. Heavy boats coast.
        public const float RudderForce=20000;        // Newtons at the stern for each m/s of flow past the rudder.
        public const float SternArm=8;               // Middle of the boat to the rudder, metres.
        public const float YawDamping=16;            // Resistance to turning per kilogram, m2/s.
        public const float NetDrag=.13f;             // Extra drag per kilogram with the net out, 1/m. Holds her under 4 knots.
        public static readonly V Inertia=new V(29.3f,32.5f,5.3f); // Resistance to pitch, yaw and roll per kilogram, m2.
        public static readonly V Pilot=new V(-.82f,1.08f,5.49f);
        public static readonly V Wheel=new V(-.82f,2.15f,5.91f); // As in HeronHelm.py. See Deck.Wheel.
        // The model's own boarding ladder, port of the starboard corner. Ladder is its middle at the waterline.
        public static readonly V Ladder=new V(2.63f,-1.25f,-9.3f);
        public static readonly V Landing=new V(2.63f,0,-8.2f);
        public static readonly V Sill=new V(2.63f,1.1f,-9.37f);
        public static readonly V Rack=new V(1.71f,1.08f,-8.84f);      // Life ring on its stern post.
        public static readonly V Service=new V(0,Low,-3.3f);          // In front of the diesel: intake, bilge pump, patches.
        public static readonly V PortSeam=new V(-1.45f,Low,-4.5f);    // Hull seams either side of the diesel.
        public static readonly V StarboardSeam=new V(1.9f,Low,-4.75f);
        public static readonly V ToteHome=new V(2.5f,Tote.HalfHeight,-3.4f);
        public static readonly Interaction[] Stations={
            // Index 1 must stay the chart. Callouts.Point reads it by number.
            new Interaction(Fixture.Lamp,new V(1.45f,1.08f,4.2f),.6f),
            new Interaction(Fixture.Chart,new V(.931f,1.08f,5.81f),1.06f),
            new Interaction(Fixture.Helm,new V(-.835f,1.08f,5.81f),1.15f),
            new Interaction(Fixture.Ring,new V(1.9f,0,-8.6f),1.3f),
            new Interaction(Fixture.Hatch,Service,.88f),
            new Interaction(Fixture.Board,new V(2.8f,0,-6.6f),.75f),
            new Interaction(Fixture.Roof,new V(-1.4f,0,1.1f),.7f)
        };
        public static readonly Block[] Blocks=Build();
        // The full cod end of the trawl, lying on the stern deck until it is empty. Solid while Bagged is true.
        public static readonly Block CodEnd=Slab("Cod end",.6f,2.3f,.5f,2.4f,0,.9f);
        // The host sets this from its trawl and guests from each deck packet, so both walk round the same bag.
        public static bool Bagged;
        // The same bag while it hangs over the deck on its ropes. The dredge lies, every other net hangs. Hanging says which of the two Bagged means.
        public static readonly Block Hung=Slab("Hanging cod end",.95f,1.95f,1.5f,2.4f,0,2.9f);
        public static bool Hanging;
        // name, then left, right, aft and forward edges in model metres, then bottom and top.
        static Block Slab(string name,float l,float r,float a,float b,float low,float high)=>
            new Block(name,(l+r)/2,(low+high)/2,(a+b)/2-Mid,r-l,high-low,b-a);
        static Block[] Build()=>new[]{
            Slab("Deck plate",-3.4f,3.4f,.05f,16.2f,-.3f,-.03f), // Nobody reaches through the deck into the hold.
            Slab("Port bulwark",-3.5f,-3.26f,0,14.9f,0,Bulwark),
            Slab("Starboard bulwark",3.26f,3.5f,0,14.9f,0,Bulwark),
            Slab("Transom",-3.5f,3.5f,-.02f,.11f,0,.82f),
            Slab("Foredeck",-3.3f,3.3f,14.92f,18.5f,0,1.43f),
            Slab("Net drum",-3.46f,-.91f,.11f,2.35f,0,2),
            Slab("Winch controls",-.88f,-.07f,.56f,1.73f,0,1.4f),
            Slab("Port locker",-1.87f,-1.03f,3.14f,3.97f,0,1),
            Slab("Canopy post",-.91f,-.735f,4.23f,4.4f,0,2.3f),
            Slab("Processing line",-3.41f,-1.72f,4.41f,8.9f,0,1),
            Slab("Chute guard",1.13f,2,5.6f,8,0,1),
            Slab("Chute head",1.13f,2,8,9.26f,0,1.5f),
            Slab("Deck pump",-3.31f,-2.445f,9.195f,10.065f,0,1.2f),
            Slab("Stern post",3.07f,3.43f,.98f,1.34f,0,3.7f),
            Slab("House port",-2.2f,-1.98f,12.5f,16.2f,0,3.3f),
            Slab("House starboard",1.98f,2.2f,12.5f,16.2f,0,3.3f),
            Slab("House aft port",-2.2f,-.53f,12.5f,12.66f,0,3.3f),
            Slab("House aft middle",.53f,.85f,12.5f,12.66f,0,3.3f),
            Slab("House aft starboard",1.9f,2.2f,12.5f,12.66f,0,3.3f),
            Slab("Consoles",-2.2f,2.2f,14.92f,16.2f,1.43f,3.3f),
            Slab("House roof",-2.35f,2.35f,12.32f,16.3f,3.3f,3.63f)
        };
        public static V Spawn(int slot)
        {
            var p=HeronDeck.Spawn(slot)-V.UnitZ*Mid;
            if(Stops(p))p.Z=2.75f-Mid; // One of the places lies under the cod end. Stand just forward of it.
            return p;
        }
        public static bool Supported(V p)=>MathF.Abs(p.X)<=Width/2 && p.Z>=-8.95f && p.Z<=5.66f;
        public static bool InHold(V p)=>p.Y<-1 && MathF.Abs(p.X)<2.6f && p.Z>-6.9f && p.Z<5.66f;
        public static bool Indoors(V p)=>InHold(p) || p.Z>1.6f; // The steps to the wheelhouse start at 1.8.
        public static float Floor(V p)=>HeronDeck.Height(p.X,p.Z+Mid,InHold(p));
        // Can a person not stand with their feet at p? HeronDeck.Clear already knows every walkway for this
        // body width. Above the bulwark only tall fittings count, so a jump clears the side.
        public static bool Stops(V p)
        {
            if(InHold(p))return p.Y>headroom || !HeronDeck.Clear(p.X,p.Z+Mid,true);
            if(Bagged && (Hanging?Hung:CodEnd).Contains(p,Deck.Radius,1.78f))return true;
            float side=MathF.Abs(p.X)-Width/2; // Metres outside the bulwark's inner face.
            if(p.Y<Bulwark || p.Z>1.5f && p.Z<5.66f && p.Y<3.3f) // Beside the wheelhouse too: a jumper who came down there could not move again.
                return side<.4f && p.Z>-9.33f && p.Z<Beam(9.3f,p) && !HeronDeck.Clear(p.X,p.Z+Mid,false);
            foreach(var block in Blocks)if(block.Contains(p,Deck.Radius,1.78f))return true;
            return false;
        }
        // Beside the wheelhouse and its steps, where nobody can stand to pick up a tote. Solid for a tote, so that none comes to rest there. p: its middle, deck metres.
        // It starts at 1.7 instead of the wall's outer side, or one could still lie out of reach at the corner aft of the wall.
        public static bool Beside(V p)=>p.Z>1.5f && p.Z<5.66f && p.Y<3.3f && MathF.Abs(p.X)>1.7f && MathF.Abs(p.X)<3.75f;
        // The foredeck narrows to the stem. end: how far forward it reaches on the centre line.
        static float Beam(float end,V p)=>end-MathF.Max(0,MathF.Abs(p.X)-1)*1.1f;
        // Half width of the hull at the waterline plus room for a swimmer. z: deck metres.
        public static float HalfBeam(float z)
        {
            float q=Math.Clamp((z-5.5f)/3.8f,0,1); // 0 at the shoulder, 1 at the stem.
            return .32f+3.36f*(1-MathF.Pow(q,2.4f));
        }
    }
}
