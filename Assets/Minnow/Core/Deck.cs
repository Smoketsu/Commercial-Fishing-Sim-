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

    public enum Fixture { None, Helm, Ballast, Ring, Ladder, Lamp, Ice, Hatch, Chart }
    public readonly struct Interaction
    {
        public readonly Fixture Kind;
        public readonly V Point;
        public readonly float Reach;
        public Interaction(Fixture kind, V point, float reach)
        { Kind = kind; Point = point; Reach = reach; }
        public bool InRange(V feet) => V.DistanceSquared(feet,Point)<=Reach*Reach;
    }

    public static class Deck
    {
        public const float Width = 4.6f, Length = 11, Radius = .28f;
        public const float DoorHalf=.61f, AftSide=(1.41f+DoorHalf)/2, AftPanel=1.41f-DoorHalf;
        public static readonly V Pilot = new V(0,0,2.57f);
        public static readonly V Ladder = new V(0,-.75f,-5.78f);
        public static readonly V Landing = new V(0,0,-4.68f);
        public static readonly V Rack = new V(1.64f,1.08f,-5.31f);
        public static readonly V Hatch = new V(0,0,-3.33f);
        // The middle socket clears the full 750 kg test load on either side.
        public static V Socket(int n) => new V(n<3 ? -2.14f : 2.14f,1,n%3==0 ? -1.5f : n%3==1 ? -3.43f : -4.54f);
        public static V Pad(int n) => new V(n<3 ? -.83f : .83f,0,-1.31f-n%3*1.11f);
        public static V Casting(int n) => new V(n<3 ? -1.65f : 1.65f,0,Socket(n).Z);
        // Visual trials only. Every preset uses the same motor and interaction envelope.
        public static float Eye(int preset) => preset==0 ? 1.47f : preset==2 ? 1.81f : 1.63f;
        public static V Spawn(int slot) => new V(slot%2==0 ? -.7f : .7f,0,-.55f-slot/2*1.34f);
        public static V Cargo(int side) => new V(1.65f * side,.4f,-2.5f);
        public static readonly Block[] Blocks = Build();
        public static readonly Interaction[] Stations = {
            new Interaction(Fixture.Lamp,new V(-.83f,0,1.28f),.61f),
            new Interaction(Fixture.Chart,new V(-.91f,0,2.995f),.525f),
            new Interaction(Fixture.Helm,Pilot,1.37f),
            new Interaction(Fixture.Ring,new V(Rack.X,0,Rack.Z),1.52f),
            new Interaction(Fixture.Hatch,Hatch,.88f),
            new Interaction(Fixture.Ice,IceStation.UsePoint,.86f)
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
        public static bool Supported(V p) => MathF.Abs(p.X)<=Width/2 && MathF.Abs(p.Z)<=Length/2;
        public static bool Blocked(V p, float height, int cargo, float radius=Radius)
        {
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
                return V.Distance(feet+V.UnitY, Ladder)<2.05f && feet.Z < -5.34f
                    ? Fixture.Ladder : Fixture.None;
            if (mode!=Mode.Deck) return Fixture.None;
            foreach (var station in Stations)
            {
                bool inside=station.Kind==Fixture.Helm || station.Kind==Fixture.Lamp || station.Kind==Fixture.Chart;
                if (inside && (feet.Z<1.17f || MathF.Abs(feet.X)>1.29f)) continue;
                if (station.Kind==Fixture.Ice ? IceAccess.Reach(feet,cargo):station.InRange(feet)) return station.Kind;
            }
            if (MathF.Abs(feet.Z+2.5f)<1.02f && MathF.Abs(feet.X-Cargo(cargo).X)<1.7f)
                return Fixture.Ballast;
            return Fixture.None;
        }
    }
}
