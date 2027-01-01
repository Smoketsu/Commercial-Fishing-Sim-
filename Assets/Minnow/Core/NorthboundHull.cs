using System;
using System.IO;
using System.IO.Compression;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where everything is aboard the Northbound when she sails in the main game.
    // Deck metres from the middle of the boat: +X starboard, +Y up from the main deck, +Z forward.
    // The R6 model and Walk.json measure forward from the transom instead, so model F = deck Z + Mid.
    public static class NorthboundHull
    {
        public const float Mid=17;                   // Distance from the transom to the deck origin.
        public const float Width=9;                  // Rail to rail.
        public const float Length=34;                // Transom to stem.
        public const float Low=-2.85f;               // Lower deck: engine room, cold hold, live wells, sorting room.
        public const float Fore=2.38f;               // Foredeck.
        public const float Bridge=3.15f;             // Bridge deck.
        public const float Rail=1.1f;                // Jump higher than this above a weather deck to go over the side.
        const float step=.35f;                       // Tallest ledge the feet follow in one tick.
        const float mount=.52f;                      // The same for whoever stands below the engine stair, see Reach.
        const float headroom=.75f;                   // How far the feet can leave an indoor deck before the head hits the next.
        // How she floats and drives. Vessel.Drive and the stability check use the same numbers.
        public const float DryKg=380000;             // Empty weight. Trial value: hull volume at her marked waterline, less fuel and stores.
        public const float Float=1.06f;              // Height of the main deck above flat water, from the R6 model.
        public const float Keel=-3.3f;               // Height of the buoyancy probes. The real keel is at -3.82.
        public const float Draft=-Keel-Float;        // Depth of those probes at rest.
        public const float Damping=3.2f;             // How quickly heave, roll and pitch die out, 1/s.
        public const float Thrust=150000;            // Full ahead, newtons. With DragScale this gives about 10 knots.
        public const float DragScale=.35f;           // Water drag per kilogram against Tin Minnow's. Heavy boats coast.
        public const float RudderForce=45000;        // Newtons at the stern for each m/s of flow past the rudder.
        public const float SternArm=16;              // Middle of the boat to the rudder, metres.
        public const float YawDamping=45;            // Resistance to turning per kilogram, m2/s.
        public static readonly V Inertia=new V(99,102,9.6f); // Resistance to pitch, yaw and roll per kilogram, m2.

        // Points below come from Stations.json and Walk.json. At turns [starboard, up, forward of the transom] into deck metres.
        static V At(float s,float u,float f)=>new V(s,u,f-Mid);
        public static readonly V Pilot=At(.95f,Bridge,8.8f);    // Beside the captain's chair, where a person can stand.
        public static readonly V Wheel=At(.105f,4.023f,9.066f); // Middle of the ring of Art/Astra/HelmWheel, measured on the model. See Deck.Wheel.
        public static readonly V RaveBox=At(2.86f,Bridge+.82f,7.1f); // Foot of the button marked DO NOT PRESS, on the wing console beside the red mug. See Rave.
        public static readonly V Ladder=At(-2,-1.01f,-.3f);     // Waterline middle of the recovery ladder.
        public static readonly V Landing=At(-2,0,.8f);
        public static readonly V Sill=At(-2,.15f,-.37f);
        public static readonly V Ring=At(-3.3f,0,1.3f);         // Feet of someone taking the life ring.
        public static readonly V Service=At(1.65f,Low,8.5f);    // Engine room: intake, bilge pump, patches, breaker.
        public static readonly V StarboardSeam=At(1.8f,Low,5); // Hull seam beside the diesel, where a person stands to mend it.
        public static readonly V PortSeam=At(-2.6f,Low,9.25f);  // The other one, forward of the engine stair. The stair shuts off the port side of the diesel.
        public static readonly V ToteHome=At(-3.4f,Tote.HalfHeight,13);
        public static readonly V Brake=At(1.53f,0,17.85f);      // Winch controls. The hand on them raises, hauls and lowers a pot.
        public static readonly V Guide=At(3.65f,0,18.1f);        // At the rail beside the pot launcher, with the hook.
        public static readonly V Clear=At(.05f,0,17.02f);       // Open deck just forward of the pot rack, with the whole rail station in view.
        public static readonly V Launcher=At(6.8f,0,19.9f);     // Where a buoy floats while its pot is worked.
        public static readonly V Sorting=At(1.25f,0,20.2f);     // Inboard side of the sorting table.
        public static readonly V Intake=At(2.07f,0,22.9f);       // Hatch that lowers a basket to the hold.
        public static readonly V Receiver=At(.9f,Low,24.15f);     // Under that hatch.
        public static readonly V Rollers=At(1.95f,-1.79f,24.15f); // Bottom of the open chute under the hatch, in its middle.
        public static readonly V Valve=At(-.75f,Low,19.55f);    // Return pipe of the live wells.
        public static V Well(int i)=>At(i<2?-.9f:.9f,Low,i%2==0?16.91f:18.83f); // Aisle beside live well i, 0-3.
        // Inside ladders as pairs of standing points, bottom first.
        public static readonly V[] Ladders={At(2.82f,Low,10.95f),At(2.82f,0,11.75f),At(-3,0,25.6f),At(-3,Fore,27.25f)};
        public static readonly Interaction[] Stations={
            // Index 1 must stay the chart. Callouts.Point reads it by number.
            new Interaction(Fixture.Lamp,At(1.7f,Bridge,6.4f),.6f),
            new Interaction(Fixture.Chart,At(.9f,Bridge,5.75f),.75f),
            new Interaction(Fixture.Helm,Pilot,1.1f),
            new Interaction(Fixture.Ring,Ring,1),
            new Interaction(Fixture.Hatch,Service,.88f),
            new Interaction(Fixture.Board,At(.6f,0,.65f),1),
            new Interaction(Fixture.Roof,At(2.4f,0,.65f),.8f)
        };
        public static readonly Block[] Blocks=Build();
        // name, then port, starboard, aft and forward edges in model metres, then bottom and top.
        static Block Slab(string name,float l,float r,float a,float b,float low,float high)=>
            new Block(name,(l+r)/2,(low+high)/2,(a+b)/2-Mid,r-l,high-low,b-a);
        // Only thrown things and people in the air meet these. Walking uses the map.
        static Block[] Build()=>new[]{
            Slab("Deck plate",-4.5f,4.5f,.05f,26.4f,-.3f,-.03f),  // Nobody reaches through the deck into the hold. Under the foredeck the forecastle blocks go as deep.
            Slab("Port rail",-4.7f,-4.45f,0,26,0,Rail),
            Slab("Starboard rail aft",4.45f,4.7f,0,18.6f,0,Rail),
            Slab("Starboard rail forward",4.45f,4.7f,21.4f,26,0,Rail),
            Slab("Pot launcher",1.92f,4.7f,18.8f,21.2f,0,.9f),
            Slab("Bait bench",BaitBench.Port,BaitBench.Starboard,BaitBench.Aft,BaitBench.Fore,0,BaitBench.Top),
            Slab("Transom port",-4.5f,-2.6f,-.06f,.06f,0,Rail),
            Slab("Transom starboard",-1.4f,4.5f,-.06f,.06f,0,Rail),
            Slab("House port",-2.75f,-2.6f,1.2f,10.3f,0,6),
            Slab("House starboard",3.35f,3.5f,1.2f,10.3f,0,6),
            Slab("House aft port",-2.75f,-.6f,1.2f,1.35f,0,6),
            Slab("House aft starboard",.6f,3.5f,1.2f,1.35f,0,6),
            Slab("House front port",-2.75f,-.5f,10.1f,10.35f,0,6),
            Slab("House front starboard",.5f,3.5f,10.1f,10.35f,0,6),
            Slab("Bridge aft wall",-.6f,.6f,1.2f,1.35f,2.8f,6),    // Above the doors.
            Slab("Bridge front wall",-.5f,.5f,10.1f,10.35f,2.8f,6),
            Slab("House roof",-2.75f,3.5f,1.2f,10.35f,6,9),
            Slab("Bridge deck",-1.05f,3.5f,1.2f,10.35f,2.8f,3.1f),
            Slab("Pot rack",-2.2f,2.2f,11.6f,16,0,2.2f),
            Slab("Crane post",-2.3f,-1.3f,17.9f,19.1f,0,5),
            Slab("Winch controls",1.27f,1.81f,18.19f,18.43f,0,1.23f),
            Slab("Hauler mast",4.16f,4.36f,18.08f,18.28f,0,3.3f),
            Slab("Davit",4.1f,5.1f,18.5f,19.7f,0,3.3f),
            Slab("Intake hatch",1.36f,3.8f,23.5f,24.8f,0,.98f),   // Its rim, and the basket stand beside it.
            Slab("Intake panel",1.38f,2.52f,24.65f,24.77f,.98f,1.99f),
            Slab("Forecastle aft",-4.4f,4.4f,26.4f,30,-.3f,Fore),
            Slab("Forecastle middle",-3.4f,3.4f,30,32,-.3f,Fore),
            Slab("Forecastle stem",-1.8f,1.8f,32,33.4f,-.3f,Fore),
            // On the foredeck, in the sizes of NorthboundForedeck. Fittings below keeps walkers off the same things.
            Slab("Life raft port",-3.6f,-2.73f,27.7f,28.91f,Fore,3.28f),
            Slab("Life raft starboard",2.73f,3.6f,27.7f,28.91f,Fore,3.28f),
            Slab("Foredeck locker",-3.73f,-2.37f,29.34f,30.09f,Fore,3.18f),
            Slab("Foredeck hatch",-.71f,.63f,31.46f,32.67f,Fore,2.7f),
            Slab("Windlass",0,2,27.45f,28.85f,Fore,3.35f),
            Slab("Chain stopper port",-.02f,.43f,28.9f,30.05f,Fore,3.05f),
            Slab("Chain stopper starboard",1.63f,2.08f,28.9f,30.05f,Fore,3.05f),
            Slab("Bitts port aft",-1.61f,-1.19f,30.22f,30.68f,Fore,2.92f),
            Slab("Bitts starboard aft",1.19f,1.61f,30.22f,30.68f,Fore,2.92f),
            Slab("Bitts port forward",-1.61f,-1.19f,32.08f,32.54f,Fore,2.92f),
            Slab("Bitts starboard forward",1.19f,1.61f,32.08f,32.54f,Fore,2.92f),
            Slab("Foredeck rail port",-4.4f,-3.54f,26.47f,26.55f,Fore,3.31f), // Across the back edge, on both sides of the ladder. As deep as the posts' feet, or a tote finds rest behind it.
            Slab("Foredeck rail starboard",-2.44f,4.4f,26.47f,26.55f,Fore,3.31f)
        };
        public static V Spawn(int slot)=>At(slot%2==0?-.7f:.7f,0,10.65f)+V.UnitX*((slot/2-1)*.62f*(slot%2==0?1:-1));

        // Heights a person can stand at, for every 5 cm of the ship. See NorthboundMap.
        static readonly byte[] map=Unpack();
        static byte[] Unpack()
        {
            var data=new byte[NorthboundMap.Layers*NorthboundMap.Long*NorthboundMap.Wide];
            using var source=new DeflateStream(new MemoryStream(Convert.FromBase64String(NorthboundMap.Data)),CompressionMode.Decompress);
            for(int n=0;n<data.Length;)
            {
                int got=source.Read(data,n,data.Length-n);
                if(got==0)throw new InvalidDataException("Northbound deck map");
                n+=got;
            }
            return data;
        }
        // Tallest ledge the feet follow at p. The engine stair closes the port passage at its foot, and its lowest tread is .48 up from there.
        // Without this, someone who ran off the side of the stair could never leave that passage.
        static float Reach(V p)=>p.Y<Low+.05f && p.X>-2 && p.X<-1.2f && p.Z+Mid>8.4f && p.Z+Mid<8.56f?mount:step;
        // What stands on the foredeck in NorthboundForedeck and NorthboundMast but not in the R6 model, and so not in the map: port and
        // starboard edge, after and forward edge, model metres, each about .2 wider for a body.
        static readonly float[,] Fittings={
            {-3.8f,-2.5f,27.5f,29.1f},{2.5f,3.8f,27.5f,29.1f},   // Life rafts.
            {-3.8f,-1.9f,29.1f,30.25f},                          // Locker.
            {-.9f,.85f,31.25f,32.9f},                            // Hatch.
            {-.15f,.95f,28.9f,30.05f},{1.05f,2.25f,28.9f,30.05f}, // Chain stoppers.
            {-1.6f,-1.05f,26.65f,27.4f},{-1.6f,-1.05f,28.6f,29.35f}, // Feet of the mast's braces.
            {-4.6f,-3.29f,26.2f,26.77f},{-2.69f,4.6f,26.2f,26.77f} // Rail across the back edge. The ladder stays open.
        };
        // The deck at or below the feet, or NaN where nobody can stand. Someone falling past the edge of a hatch does
        // not see the deck underneath: they must come within a step of it first.
        static float Footing(V p)
        {
            // The hauler's mast stands just aft of its drum, see NorthboundFit. In the R6 model, and so in the map, it is inside the drum.
            if(p.Y>-.5f && p.X>3.95f && p.Z+Mid>17.85f && p.Z+Mid<18.35f)return float.NaN;
            // The starter and the wire guard of ShipEngineEnd reach farther aft than the engine in the R6 model.
            if(p.Y<-2 && MathF.Abs(p.X)<1 && p.Z+Mid>7.3f && p.Z+Mid<8.03f)return float.NaN;
            // EngineBoard on the engine room's forward bulkhead, z 9.69, less .3 for a body.
            if(p.Y<-2 && p.X>.8f && p.X<2.3f && p.Z+Mid>9.4f && p.Z+Mid<10.1f)return float.NaN;
            // BaitBench at the port rail, less .28 for a body.
            if(MathF.Abs(p.Y)<.5f && p.X<BaitBench.Starboard+.28f && p.Z+Mid>BaitBench.Aft-.28f && p.Z+Mid<BaitBench.Fore+.28f)return float.NaN;
            // BilgePump in the engine room's after port corner, less .3 for a body.
            if(p.Y<-2 && p.X<-1.9f && p.Z+Mid<2.05f)return float.NaN;
            // The wing console along the bridge's starboard wall, BridgeConsole, less .3 for a body. The map does not have it.
            if(p.Y>2.8f && p.X>2.42f && p.Z+Mid>6.4f && p.Z+Mid<9.7f)return float.NaN;
            if(p.Y>Fore-.5f && p.Z+Mid>26.2f)for(int k=0;k<Fittings.GetLength(0);k++)
                if(p.X>Fittings[k,0] && p.X<Fittings[k,1] && p.Z+Mid>Fittings[k,2] && p.Z+Mid<Fittings[k,3])return float.NaN;
            int i=(int)MathF.Floor((p.Z+Mid)/NorthboundMap.Cell),j=(int)MathF.Floor((p.X-NorthboundMap.Side)/NorthboundMap.Cell);
            if(i<0 || i>=NorthboundMap.Long || j<0 || j>=NorthboundMap.Wide)return float.NaN;
            for(int n=0;n<NorthboundMap.Layers;n++) // Highest first.
            {
                int b=map[(n*NorthboundMap.Long+i)*NorthboundMap.Wide+j];
                if(b==0)break;
                float h=NorthboundMap.Low+b*NorthboundMap.Cell,least=MathF.Min(p.Y-step,Storey(p));
                if(b==(int)MathF.Round((Fore-NorthboundMap.Low)/NorthboundMap.Cell))h=Fore; // 2.38 is not a whole cell.
                if(b>=NorthboundMap.Ramp)
                {
                    b-=NorthboundMap.Ramp;var r=NorthboundMap.Ramps;
                    h=r[b,1]+(r[b,3]-r[b,1])*Math.Clamp((p.Z+Mid-r[b,0])/(r[b,2]-r[b,0]),0,1);
                    if(Storey(p)<=r[b,3])least=Low; // An open stairwell, unless it belongs to a storey below.
                }
                if(h<=p.Y+Reach(p))return h>=least?h:float.NaN;
            }
            return float.NaN;
        }
        static bool House(V p)=>p.X>-2.75f && p.X<3.5f && p.Z>1.2f-Mid && p.Z<10.35f-Mid;
        static bool Bow(V p)=>p.Z>26.2f-Mid && Supported(p);
        // Deck of the storey that holds the feet.
        static float Storey(V p)=>p.Y<-.5f?Low:House(p) && p.Y>2.8f?Bridge:Bow(p) && p.Y>2?Fore:0;
        public static float Floor(V p)
        {
            float h=Footing(p);
            return float.IsNaN(h)?Storey(p):h;
        }
        // The height of a stair at p for someone at feet who is on it or within a metre of its end. The map only has the lane where the middle of a body can be.
        // A boot can be beside that lane, so its height comes from the stair's own slope. False: they are at no stair.
        public static bool Stair(V feet,V p,out float height)
        {
            var r=NorthboundMap.Ramps;
            for(int k=0;k<r.GetLength(0);k++)
            {
                float aft=MathF.Min(r[k,0],r[k,2])-Mid,fore=MathF.Max(r[k,0],r[k,2])-Mid; // Where it ends, metres on deck.
                float Slope(float z)=>r[k,1]+(r[k,3]-r[k,1])*Math.Clamp((z+Mid-r[k,0])/(r[k,2]-r[k,0]),0,1);
                float near=Math.Clamp(feet.Z,aft+.1f,fore-.1f); // The place on the stair nearest to them.
                if(MathF.Abs(near-feet.Z)>1.1f || MathF.Abs(Slope(feet.Z)-feet.Y)>.36f || !Ramp(k,feet.X,near))continue;
                height=Slope(p.Z);
                if(p.Z>aft && p.Z<fore)return true;
                float beyond=Beside(feet,new V(p.X,height,p.Z)); // Past the end there can be a sill.
                if(MathF.Abs(beyond-height)<step)height=beyond;
                return true;
            }
            height=0;return false;
        }
        // The deck under a boot at p. Where only a boot fits, beside a door for one, it is the deck in line with the body, at feet. NaN if nobody can stand there either.
        public static float Beside(V feet,V p)
        {
            float h=Footing(p);
            return float.IsNaN(h) ? Footing(new V(feet.X,p.Y,p.Z)):h;
        }
        // Can the middle of a body be on stair k at x, z?
        static bool Ramp(int k,float x,float z)
        {
            int i=(int)MathF.Floor((z+Mid)/NorthboundMap.Cell),j=(int)MathF.Floor((x-NorthboundMap.Side)/NorthboundMap.Cell);
            if(i<0 || i>=NorthboundMap.Long || j<0 || j>=NorthboundMap.Wide)return false;
            for(int n=0;n<NorthboundMap.Layers;n++)if(map[(n*NorthboundMap.Long+i)*NorthboundMap.Wide+j]==NorthboundMap.Ramp+k)return true;
            return false;
        }
        public static bool Supported(V p)=>MathF.Abs(p.X)<=MathF.Min(p.Y<2?Side(p.Z):Width/2,HalfBeam(p.Z)-.3f) && p.Z>=-Mid && p.Z<=33.4f-Mid;
        // Half width of the main deck and what is under it, to the outside of the three forecastle blocks. The foredeck reaches farther out, over the sea.
        static float Side(float z)=>z<26.4f-Mid?Width/2:z<30-Mid?4.4f:z<32-Mid?3.4f:1.8f;
        // Are the feet, p, in the open chute of the intake hatch, or over it and no higher than a jump? The opening is 1 m wide and 1.08 m long.
        // A jump goes 1.3 m up, and higher above a deck that drops away on a wave.
        public static bool Chute(V p)=>MathF.Abs(p.X-Rollers.X)<.5f && MathF.Abs(p.Z-Rollers.Z)<.54f && p.Y>Rollers.Y && p.Y<1.7f;
        const float rim=.98f;                        // Top of that opening.
        // Moves someone who jumps or falls into the chute one step along it. Its sides bring them to its middle, and the rollers at the bottom set them on
        // the floor of the sorting room, at Receiver. p: their feet. drop: this step's change of height. pull: the most they go sideways in it.
        // Metres. A jump over the opening always ends in it, even on a deck that rolls. thrown: a crewmate threw them, and on the way up they fly on over it.
        // False when it does not hold them.
        public static bool Slide(ref V p,float drop,float pull,bool thrown)
        {
            if(Deck.Boat!=Boat.Northbound || !Chute(p) || thrown && drop>=0 && p.Y>=rim)return false;
            p+=new V(Math.Clamp(Rollers.X-p.X,-pull,pull),drop,Math.Clamp(Rollers.Z-p.Z,-pull,pull));
            if(p.Y<=Rollers.Y)p=Receiver;
            return true;
        }
        public static bool InHold(V p)=>p.Y<-.2f && MathF.Abs(p.X)<3.6f && p.Z>1-Mid && p.Z<31-Mid;
        public static bool Indoors(V p)=>InHold(p) || House(p) || Bow(p) && p.Y<1.9f;
        // Is an eye at p inside a closed room above the main deck: the house, her bridge or the forecastle?
        // Each limit lies between the room's inner face and SeaWalls, so that the eye is always inside those walls.
        public static bool Room(V p)=>
            p.X>-2.7f && p.X<3.45f && p.Z>1.3f-Mid && p.Z<10.05f-Mid && p.Y>-.2f && p.Y<5.9f ||
            p.Z>26.5f-Mid && p.Y>-.2f && p.Y<2.3f && Supported(p);
        // Walls just outside those rooms, model metres: port, starboard, aft, forward, bottom and top of each.
        // They pass outside every wall, window and porthole, and the bottom is just under the main deck.
        public static readonly float[,] SeaWalls={{-2.95f,3.7f,.95f,10.4f,-.05f,6.2f},{-4.95f,4.95f,26,34.2f,-.05f,2.5f}};
        // Can a person not stand or fly with their feet at p?
        public static bool Stops(V p)
        {
            float deck=Storey(p);bool inside=Indoors(p);
            // Round the crab chute the rim is the only thing to clear, so a jump off a rising deck gets over it too.
            float over=MathF.Abs(p.X-Rollers.X)<.9f && MathF.Abs(p.Z-Rollers.Z)<.95f?rim:Rail; // How high the feet must be to pass, above the deck.
            if(inside || p.Y<deck+over && Supported(p))
            {
                float h=Footing(p);
                return float.IsNaN(h) || p.Y<h-Reach(p) || inside && p.Y>h+headroom;
            }
            foreach(var block in Blocks)if(block.Contains(p,.25f,1.78f))return true;
            return false;
        }
        // Half width of the hull at the waterline plus room for a swimmer. z: deck metres.
        public static float HalfBeam(float z)
        {
            float q=Math.Clamp((z-9.5f)/7.6f,0,1); // 0 at the shoulder, 1 at the stem.
            return .32f+4.6f*(1-MathF.Pow(q,3.2f));
        }
    }
}
