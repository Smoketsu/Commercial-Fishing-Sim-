using System;
using System.Collections.Generic;
using System.Numerics;
using V = System.Numerics.Vector3;

namespace Minnow
{
    // Metres. Origin is the centre of the deck, +Z forward, +X starboard.
    public readonly struct Frame
    {
        public readonly V Origin, Velocity, Angular, Centre;
        public readonly Quaternion Rotation;
        public Frame(V origin, Quaternion rotation, V velocity, V angular, V centre)
        {
            Origin = origin; Rotation = rotation; Velocity = velocity; Angular = angular; Centre = centre;
        }
        public V World(V local) => Origin + Direction(local);
        public V Direction(V local) => V.Transform(local, Rotation);
        public V Local(V world) => V.Transform(world - Origin, Quaternion.Conjugate(Rotation));
        // Short prediction horizon only. Rotation is integrated in world axes about the centre of mass.
        public Frame Advance(float dt)
        {
            float rate=Angular.Length();
            var turn=rate>.0001f ? Quaternion.CreateFromAxisAngle(Angular/rate,rate*dt) : Quaternion.Identity;
            var c=Centre+Velocity*dt;
            return new Frame(c+V.Transform(Origin-Centre,turn),Quaternion.Normalize(turn*Rotation),Velocity,Angular,c);
        }
        public V At(V world) => Velocity + V.Cross(Angular, world - Centre);
        public float Heading
        {
            get { V f = Direction(V.UnitZ); return MathF.Atan2(f.X, f.Z) * 57.29578f; }
        }
    }

    public readonly struct Block
    {
        public readonly string Name;
        public readonly V Centre, Size;
        public Block(string name, float x, float y, float z, float w, float h, float d)
        {
            Name = name; Centre = new V(x,y,z); Size = new V(w,h,d);
        }
        public bool Contains(V p, float radius, float height)
        {
            V offset = V.Abs(p - Centre);
            return offset.X < Size.X/2 + radius && offset.Z < Size.Z/2 + radius
                && p.Y < Centre.Y + Size.Y/2 && p.Y + height > Centre.Y - Size.Y/2;
        }
    }

    public enum Fixture { None, Helm, Ballast, Ring, Ladder, Lamp, Ice, Hatch, Chart, Board, Roof }
    public readonly struct Interaction
    {
        public readonly Fixture Kind;
        public readonly V Point;
        public readonly float Reach;
        public Interaction(Fixture kind, V point, float reach)
        { Kind = kind; Point = point; Reach = reach; }
        public bool InRange(V feet) => V.DistanceSquared(feet,Point)<=Reach*Reach;
    }

    public enum Boat : byte { TinMinnow, BlueHeron, Northbound }

    // The deck the crew is standing on. Everything below answers for Boat, so the motor, the prompts and
    // the host all agree on one layout. HeronHull and NorthboundHull hold the numbers of the bigger boats.
    public static class Deck
    {
        // Boat: the boat this process is sailing. There is one crewed boat per game, so one value is enough.
        // The host and every guest set it before the first tick of a trip. Tools and tests start on Tin Minnow.
        public static Boat Boat {get;private set;}
        public static void Use(Boat boat){Boat=boat;HeronHull.Bagged=false;}
        // Big: true aboard the Blue Heron and the Northbound, which have a hold, a raised wheelhouse and no rod sockets.
        public static bool Big=>Boat!=Boat.TinMinnow;
        // The value for the boat being sailed.
        public static T Pick<T>(T tin,T heron,T northbound)=>Boat==Boat.TinMinnow?tin:Boat==Boat.BlueHeron?heron:northbound;
        public const float Radius = .28f;                                // Half width of a standing person, metres.
        public static float Width=>Pick(4.6f,HeronHull.Width,NorthboundHull.Width); // Rail to rail, metres.
        public static float Length=>Pick(11,HeronHull.Length,NorthboundHull.Length); // Walkable length, metres.
        public const float DoorHalf=.61f, AftSide=(1.41f+DoorHalf)/2, AftPanel=1.41f-DoorHalf;
        public static V Pilot=>Pick(new V(0,0,2.57f),HeronHull.Pilot,NorthboundHull.Pilot); // Where the helmsman stands.
        public static V Wheel=>Pick(new V(0,.947f,3.18f),HeronHull.Wheel,NorthboundHull.Wheel); // Middle of the ring that hands hold on the steering wheel.
        public static float WheelRim=>Pick(.189f,.24f,.262f);            // Radius of that ring, metres.
        // The boarding animation is drawn for these two Tin Minnow points. SeaMotion shifts it to the other boat.
        public static readonly V SmallLadder = new V(0,-.75f,-5.78f), SmallLanding = new V(0,0,-4.68f);
        public static V Ladder=>Pick(SmallLadder,HeronHull.Ladder,NorthboundHull.Ladder); // Waterline middle of the stern ladder.
        public static V Landing=>Pick(SmallLanding,HeronHull.Landing,NorthboundHull.Landing); // First step inside the stern.
        public static V Sill=>Pick(new V(0,.15f,-5.85f),HeronHull.Sill,NorthboundHull.Sill); // Highest point of the climb.
        public static V Rack=>Pick(new V(1.64f,1.08f,-5.31f),HeronHull.Rack,NorthboundHull.Ring+V.UnitY*1.08f); // Life ring on its bracket.
        public static V Hatch=>Pick(new V(0,0,-3.33f),HeronHull.Service,NorthboundHull.Service); // Engine, pump and patch locker.
        // The middle socket clears the full 750 kg test load on either side.
        public static V Socket(int n) => new V(n<3 ? -2.14f : 2.14f,1,n%3==0 ? -1.5f : n%3==1 ? -3.43f : -4.54f);
        public static V Pad(int n) => new V(n<3 ? -.83f : .83f,0,-1.31f-n%3*1.11f);
        public static V Casting(int n) => new V(n<3 ? -1.65f : 1.65f,0,Socket(n).Z);
        // Visual trials only. Every preset uses the same motor and interaction envelope.
        public static float Eye(int preset) => preset==0 ? 1.47f : preset==2 ? 1.81f : 1.63f;
        public static V Spawn(int slot) => Pick(new V(slot%2==0 ? -.7f : .7f,0,-.55f-slot/2*1.34f),HeronHull.Spawn(slot),NorthboundHull.Spawn(slot));
        public static V Cargo(int side) => new V(1.65f * side,.4f,-2.5f);
        static readonly Block[] smallBlocks = Build();
        public static Block[] Blocks=>Pick(smallBlocks,HeronHull.Blocks,NorthboundHull.Blocks); // Solid fittings of this boat.
        public static Interaction[] Stations=>Pick(smallStations,HeronHull.Stations,NorthboundHull.Stations);
        static readonly Interaction[] smallStations = {
            new Interaction(Fixture.Lamp,new V(-.83f,0,1.28f),.61f),
            new Interaction(Fixture.Chart,new V(-.91f,0,2.995f),.525f),
            new Interaction(Fixture.Helm,new V(0,0,2.57f),1.37f),
            new Interaction(Fixture.Ring,new V(1.64f,0,-5.31f),1.52f),
            new Interaction(Fixture.Hatch,new V(0,0,-3.33f),.88f),
            new Interaction(Fixture.Ice,IceStation.UsePoint,.86f),
            new Interaction(Fixture.Board,new V(-1.64f,0,-5.31f),1.2f),
            new Interaction(Fixture.Roof,new V(1.8f,0,2),.7f)
        };
        static Block[] Build()
        {
            var result = new List<Block>();
            foreach (int side in new[]{-1,1})
            {
                result.Add(new Block("Ladder handle",side*.41f,.41f,-5.46f,.08f,.82f,.5f));
                result.Add(new Block("Side rail",side*2.25f,.5f,0,.1f,1,11));
                result.Add(new Block("Stern rail",side*1.45f,.5f,-5.45f,1.7f,1,.1f));
                result.Add(new Block("Cabin side",side*1.36f,1.2f,2.7f,.12f,2.4f,3.6f));
                result.Add(new Block("Cabin aft",side*AftSide,1.2f,.9f,AftPanel,2.4f,.12f));
            }
            result.Add(new Block("Forepeak",0,-.27f,5.86f,3.95f,2.17f,.82f));
            result.Add(new Block("Stem",0,-.12f,6.57f,2.12f,2.05f,.6f));
            result.Add(new Block("Roller",0,.41f,7.15f,.69f,1.26f,.56f));
            result.Add(new Block("Bow rail",0,.5f,5.45f,4.6f,1,.1f));
            result.Add(new Block("Windscreen",0,1.2f,4.5f,2.84f,2.4f,.12f));
            result.Add(new Block("Console",0,.53f,3.84f,2.5f,1.06f,1));
            result.Add(new Block("Roof",0,2.49f,2.7f,3,.18f,3.85f));
            result.Add(IceAccess.Body);
            return result.ToArray();
        }
        // Seen from above, is p over this boat's deck?
        public static bool Supported(V p) => Boat==Boat.Northbound ? NorthboundHull.Supported(p) :
            Big ? HeronHull.Supported(p) : MathF.Abs(p.X)<=4.6f/2 && MathF.Abs(p.Z)<=11f/2;
        // Height of the planking under p, metres. p.Y picks the deck on a boat that has several.
        public static float Floor(V p)=>Boat==Boat.Northbound ? NorthboundHull.Floor(p) : Big ? HeronHull.Floor(p):0;
        // How high the deck is under a boot, metres. feet: the middle of the body, somewhere a person can stand. p: the boot, which can be nearer to a wall than a body gets.
        public static float Under(V feet,V p)
        {
            if(Boat==Boat.Northbound && NorthboundHull.Stair(feet,p,out float stair))return stair;
            // Go there from the feet, because decks lie over each other. A drop or a wall higher than the tallest tread, .48, doesn't count.
            var way=new V(p.X-feet.X,0,p.Z-feet.Z);
            int parts=1+(int)(way.Length()/.2f);             // Pieces of up to 20 cm.
            float high=feet.Y;                               // So far, metres.
            for(int k=1;k<=parts;k++)
            {
                var at=feet+way*(k/(float)parts);at.Y=high;
                float next=Boat==Boat.Northbound ? NorthboundHull.Beside(feet,at):Floor(at);
                if(MathF.Abs(next-high)<.53f)high=next;
            }
            return high;
        }
        // Indoors: the hold, the wheelhouse or the Northbound's forecastle. Jumping there would put a head through steel.
        public static bool Indoors(V p)=>Big && (Boat==Boat.Northbound ? NorthboundHull.Indoors(p):HeronHull.Indoors(p));
        public static bool InHold(V p)=>Big && (Boat==Boat.Northbound ? NorthboundHull.InHold(p):HeronHull.InHold(p));
        public static bool Blocked(V p, float height, int cargo, float radius=Radius)
        {
            if (Big && height>=1) return Boat==Boat.Northbound ? NorthboundHull.Stops(p):HeronHull.Stops(p); // A person. Thrown things use the blocks below.
            foreach (Block box in Blocks)
                if (box.Contains(p,radius,height)) return true;
            return cargo!=0 && new Block("Weight",Cargo(cargo).X,.4f,-2.5f,.92f,.8f,.92f).Contains(p,radius,height);
        }
        public static bool CanShift(V p, int side) =>
            side==0 || !new Block("Weight",Cargo(side).X,.4f,-2.5f,.92f,.8f,.92f).Contains(p,Radius,1.8f);
        // The prompt and server use the same local, proximity-based fixtures.
        public static Fixture Nearby(V feet, Mode mode, int cargo)
        {
            if (mode==Mode.Swim)
                return V.Distance(feet+V.UnitY, Ladder)<2.05f && feet.Z < Pick(-5.34f,-8.95f,-16.95f)
                    ? Fixture.Ladder : Fixture.None;
            if (mode!=Mode.Deck) return Fixture.None;
            foreach (var station in Stations)
            {
                bool inside=station.Kind==Fixture.Helm || station.Kind==Fixture.Lamp || station.Kind==Fixture.Chart;
                if (inside && !Big && (feet.Z<1.17f || MathF.Abs(feet.X)>1.29f)) continue;
                if (station.Kind==Fixture.Ice ? IceAccess.Reach(feet,cargo):station.InRange(feet)) return station.Kind;
            }
            if (!Big && MathF.Abs(feet.Z+2.5f)<1.02f && MathF.Abs(feet.X-Cargo(cargo).X)<1.7f)
                return Fixture.Ballast;
            return Fixture.None;
        }
    }
}
