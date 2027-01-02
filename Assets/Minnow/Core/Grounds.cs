using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Authored bathymetry in metres below mean water. Never add HDRP wave displacement.
    public static class Soundings
    {
        public static V At(float x,float z)=>new V(x,0,z);
        public static V Unit(float deg)=>At(Sin(deg*PI/180),Cos(deg*PI/180));
        public static float Bearing(V d)=>(Atan2(d.X,d.Z)*180/PI+360)%360;
        public static float Depth(V p)=>Region.Water!=null?Region.Water.Depth(p):GullDepth(p);
        // Depth in Gull Inlet, whichever region the game is in. p: world position.
        internal static float GullDepth(V p)
        {
            float gap=p.X-InletMainland.East(p.Z);
            if(Abs(p.Z)<250 && p.X<210)
                foreach(var s in InletShore.Land)gap=Min(gap,s.Gap(p));
            if(gap<=0)return 0;
            float shelf=19+.019f*p.X+4*Sin(.019f*p.Z+.011f*p.X)+3*Cos(.025f*p.X-.013f*p.Z);
            // The gap above is measured due west. Close in, use the true distance, so headlands and coves shelve evenly too.
            return Min(Shoals.Shelve(p,Min(gap,InletMainland.Gap(p))),Min(58,Min(3+gap*.39f,Max(10,shelf))));
        }
        // Every metre, inflate the clearance by an extra half stride to cover corners.
        public static bool Leg(V a,V b,float pad=6.3f)
        {
            if(Region.Water!=null)return Region.Water.Leg(a,b,pad);
            int n=Math.Max(1,(int)Ceiling(Inlet.Range(a,b)));
            for(int i=0;i<=n;i++) if(!InletShore.Open(V.Lerp(a,b,(float)i/n),true,pad+.51f))return false;
            return true;
        }
        public static bool Beam(V a,V b,float depth)
        {
            if(Region.Water!=null)return Region.Water.Beam(a,b,depth);
            int n=Math.Max(1,(int)Ceiling(Inlet.Range(a,b)));
            for(int i=1;i<=n;i++)
            {
                V p=V.Lerp(a,b,(float)i/n);
                if(!InletShore.Open(p,true,.55f)||Depth(p)<=depth*i/n)return false;
            }
            return true;
        }
        public static bool Suitable(V p,float radius=10)=>Inlet.Range(p,Harbor.Berth)>44+radius &&
            InletShore.Open(p,true,radius+1) && Depth(p)>9;
    }

    public enum Habitat : byte { Cove, Headland, Channel, Offshore }
    public enum StockKind : byte { Mackerel=1, Herring=2, Pollock=3, Cod=4, Halibut=5 }
    public readonly struct Bank
    {
        public readonly string Name;
        public readonly Habitat Zone;
        public readonly V Point;
        public readonly float Width;
        public Bank(string name,Habitat zone,float x,float z,float width)
        {Name=name;Zone=zone;Point=Soundings.At(x,z);Width=width;}
    }
    public readonly struct HabitatProfile
    {
        public readonly StockKind Species;
        public readonly float MinDepth,MaxDepth,PreferredDepth,Radius,Speed;
        public HabitatProfile(StockKind species,float lo,float hi,float preferred,float radius,float speed)
        {Species=species;MinDepth=lo;MaxDepth=hi;PreferredDepth=preferred;Radius=radius;Speed=speed;}
        public static HabitatProfile Mackerel(Habitat zone)=>zone==Habitat.Offshore ?
            new HabitatProfile(StockKind.Mackerel,10,58,28,10,.42f):
            new HabitatProfile(StockKind.Mackerel,9,50,18,7,.26f);
    }
    public static class Banks
    {
        public static Bank[] All=>Region.Water?.Banks??Gull; // In the region the game is in.
        // Public habitat, not spawn coordinates. The first bank covers the harbor approach.
        public static readonly Bank[] Gull={
            new Bank("Lamp run",Habitat.Cove,8,90,53),
            new Bank("North hook",Habitat.Headland,-55,126,52),
            new Bank("Stack race",Habitat.Channel,190,-62,55),
            new Bank("South bight",Habitat.Cove,-18,-288,47),
            new Bank("Long ledge",Habitat.Headland,-71,350,112),
            new Bank("East bank",Habitat.Offshore,294,103,118),
            new Bank("South drift",Habitat.Channel,119,-433,120),
            new Bank("Blue reach",Habitat.Offshore,636,273,175),
            new Bank("Outer sound",Habitat.Offshore,778,-670,218),
            new Bank("North race",Habitat.Channel,70,811,205),
            new Bank("Cape edge",Habitat.Headland,-82,-853,116),
            new Bank("Far shelf",Habitat.Offshore,1120,55,244),
            // From here on between and beyond the twelve above. Population deals them their schools last, so those of the twelve stay where they were.
            new Bank("North rip",Habitat.Channel,330,540,100),
            new Bank("South rip",Habitat.Channel,390,-590,95),
            new Bank("Middle ledge",Habitat.Offshore,440,-200,90),
            new Bank("Grey water",Habitat.Offshore,800,-210,110),
            new Bank("Gannet bank",Habitat.Offshore,980,640,110),
            new Bank("Deep ledge",Habitat.Offshore,1320,400,110),
            new Bank("Long water",Habitat.Offshore,1290,-430,110),
            new Bank("North deep",Habitat.Channel,400,1210,120),
            new Bank("Cape deep",Habitat.Channel,430,-1190,120)};
        internal const int Inshore=12; // The first banks of Gull, which share Population.PerDay schools.
        // Banks of Gull Inlet that hold pollock instead of mackerel: Long ledge, South drift, Cape edge, North deep and Cape deep. They lie away from the
        // harbor, so a new crew meets mackerel first. i: index into Gull.
        internal static bool PollockBank(int i)=>i==4 || i==6 || i==10 || i==19 || i==20;
        // Which fish a rod school at p is, in the region the game is in. Guests get no species with a school, so they ask here.
        // The bank it keeps to is the one it is closest to, counted in widths of that bank.
        public static StockKind Kind(V p)
        {
            if(Region.Water is SoundingMap && SalmonRun.On(p))return SalmonRun.Kind;
            if(Region.Water is NoioBay)return NoioFish.At(p);
            if(Region.Now.Rod!=MarketFish.Mackerel || Region.Water!=null)return (StockKind)(byte)Region.Now.Rod;
            int best=0;float near=float.MaxValue; // The bank so far, and how many of its widths away p is.
            for(int i=0;i<Gull.Length;i++)
            {
                float d=Inlet.Range(p,Gull[i].Point)/Gull[i].Width;
                if(d<near){near=d;best=i;}
            }
            return PollockBank(best)?StockKind.Pollock:StockKind.Mackerel;
        }
    }
    // Charted longline grounds inside a day's run. Public habitat, like the banks above.
    public readonly struct BottomGround
    {
        public readonly string Name;       // Shown on the longline readout.
        public readonly StockKind Species; // Cod or Halibut.
        public readonly V Point;           // Middle of the ground, world metres.
        public readonly int Stock;         // Fish in the school on each new day, at most 32.
        public BottomGround(string name,StockKind species,float x,float z,int stock)
        {Name=name;Species=species;Point=Soundings.At(x,z);Stock=stock;}
        public const float Width=26;       // Metres the school may wander from the middle.
        public static BottomGround[] All=>Region.Water?.Bottom??Gull; // In the region the game is in.
        internal static readonly BottomGround[] Gull={
            new BottomGround("Stack race",StockKind.Cod,213,-78,24),
            new BottomGround("Long ledge",StockKind.Cod,-23,398,28),
            new BottomGround("East bank",StockKind.Cod,244,53,26),
            new BottomGround("South drift",StockKind.Halibut,119,-361,14),
            new BottomGround("East hole",StockKind.Halibut,365,103,14),
            new BottomGround("Blue reach",StockKind.Halibut,636,273,18),
            // Farther out, with more fish on each.
            new BottomGround("North rip",StockKind.Cod,330,540,30),
            new BottomGround("Grey water",StockKind.Cod,800,-210,30),
            new BottomGround("Gannet bank",StockKind.Cod,980,640,32),
            new BottomGround("Long water",StockKind.Cod,1290,-430,32),
            new BottomGround("South rip",StockKind.Halibut,390,-590,18),
            new BottomGround("Deep ledge",StockKind.Halibut,1320,400,26),
            new BottomGround("Cape deep",StockKind.Halibut,430,-1190,24)};
        public static int Nearest(V p) // Index into All. p: world position.
        {
            int best=0;
            for(int i=1;i<All.Length;i++)if(Inlet.Range(p,All[i].Point)<Inlet.Range(p,All[best].Point))best=i;
            return best;
        }
    }
    // Herring that feed near the top when the net is fitted. Public habitat, like the banks above.
    public readonly struct HerringGround
    {
        public readonly string Name; // Shown on the net readout.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Fish in the school on each new day, at most 32.
        public HerringGround(string name,float x,float z,int stock){Name=name;Point=Soundings.At(x,z);Stock=stock;}
        public const float Width=30; // Metres the school may wander from the middle.
        public static HerringGround[] All=>Region.Water?.Herring??Gull; // In the region the game is in.
        internal static readonly HerringGround[] Gull={
            new HerringGround("Lamp run",86,104,32),
            new HerringGround("Stack race",185,-10,32),
            new HerringGround("Long ledge",20,300,32),
            new HerringGround("South drift",110,-300,32),
            new HerringGround("East bank",300,150,32),
            new HerringGround("Harbor run",150,-215,32),
            new HerringGround("Hook water",-20,190,32),
            new HerringGround("Middle ground",170,130,32),
            new HerringGround("Drift edge",230,-260,32),
            // Farther out. From Gannet bank on they come in fours. With the two rod schools there, one trip brings the Blue Heron more than a day near the harbor.
            new HerringGround("North rip",360,470,32),
            new HerringGround("South rip",330,-520,32),
            new HerringGround("Blue reach",560,330,32),
            new HerringGround("Gannet bank",940,560,32),
            new HerringGround("Gannet bank",1040,600,32),
            new HerringGround("Gannet bank",900,660,32),
            new HerringGround("Gannet bank",1020,710,32),
            new HerringGround("Long water",1220,-360,32),
            new HerringGround("Long water",1310,-310,32),
            new HerringGround("Long water",1200,-460,32),
            new HerringGround("Long water",1380,-400,32),
            new HerringGround("Cape deep",400,-1100,32),
            new HerringGround("Cape deep",500,-1130,32),
            new HerringGround("Cape deep",340,-1190,32),
            new HerringGround("Cape deep",530,-1230,32)};
        public static int Nearest(V p) // Index into All. p: world position.
        {
            int best=0;
            for(int i=1;i<All.Length;i++)if(Inlet.Range(p,All[i].Point)<Inlet.Range(p,All[best].Point))best=i;
            return best;
        }
    }
    public readonly struct FishSample
    {
        public readonly int Index,Weight;
        public readonly V Point;
        public readonly float Depth;
        public FishSample(int index,V point,float depth){Index=index;Weight=1;Point=point;Depth=depth;}
    }
    public struct SchoolView
    {
        public int Id,Tick,Available;
        public StockKind Species;
        public V Center,Velocity;
        public float Radius,Alarm;
    }
    // Host state only. One bit per fish, including the deep and feeding layers.
    public sealed class Population
    {
        public const int MaxFish=32;
        internal const int PerDay=32;           // Mackerel and pollock schools on the first Banks.Inshore banks of Gull Inlet each day.
        internal const int Apiece=2;            // Schools on each of its other banks.
        public const float Outer=900;           // Metres from the berth beyond which a rod school is a full one, and all of it feeds.
        /// <summary>Whether a rod school that lives at p is a full one. p: world position.</summary>
        public static bool Full(V p)=>Inlet.Range(p,Harbor.Berth)>Outer;
        public const float Quay=170;            // Metres from the berth that every school in Gull Inlet starts the day beyond.
        const float Shy=20;                     // Metres nearer than that which one may stray later.
        // Whether a school may swim at p. radius: water it needs around it, metres.
        static bool Room(V p,float radius)=>Soundings.Suitable(p,radius) && Inlet.Range(p,Harbor.Berth)>Quay-Shy;
        public sealed class School
        {
            public int Id,Capacity,Home,Feeders;
            internal int peak;
            internal float feedingLevel;
            internal float startPhase;
            public StockKind Species=StockKind.Mackerel;
            public float Radius,CoreDepth,Alarm;
            public V Center,Velocity;
            internal float phase,course,cruise;
            internal HabitatProfile habitat;
            internal V den;       // Middle of the water this school keeps to.
            internal float range; // How far it may wander from den, in metres.
            internal V driven;    // How far nets have moved den, metres. den-driven is where it was in the morning.
            // Cod, halibut, shrimp and scallops lie on the bottom, below any rod, so rods and gulls ignore them.
            public bool Bottom=>Species==StockKind.Cod || Species==StockKind.Halibut || Species==ShrimpGround.Kind || Species==ScallopGround.Kind;
            internal bool netOnly; // Gulls and the chart show this school, but rods cannot catch from it.
            /// <summary>Whether this is a rod school of a far bank, which feeds all day. It goes by the bank, wherever the school swims or a net drives it.</summary>
            public bool Rich=>!netOnly && !Bottom && Population.Full(den-driven);
            internal float left,clocked; // Salmon: metres to the closed water, and seconds into the current swim and rest. See SalmonRun.
            internal int penned=-9; // Last tick that a closing net was round it.
            internal uint alive,held;
            public uint Free=>alive&~held;
            public int Available=>Count(Free);
            public int Stock=>Count(alive);
            public int Feeding
            {
                get
                {
                    if(Alarm>.31f)return 0;
                    if(SampleProfile==null && Alarm<.052f && feedingLevel>=peak)return Count(Free&Mask(peak));
                    int n=0;
                    for(int i=0;i<Feeders;i++)if((Free&(1u<<i))!=0 && Sample(i,clock).Depth<=2.5f)n++;
                    return n;
                }
            }
            float home=-1; // Metres from the berth to where it starts the day. Below 0 until it is measured, which Advance does before anything moves.
            /// <summary>Size number of fish i of this school, see FishMark. It never changes, wherever the school goes later.</summary>
            public int Size(int i)
            {
                if(home<0)home=Inlet.Range(Center,Harbor.Berth);
                return FishMark.Grown(FishMark.Roll(Id,i),home);
            }
            internal int clock;
            public float Spread=>Radius*(1+.42f*Alarm);
            public void Start(int size,int feeders)
            {
                Capacity=Math.Clamp(size,1,32);peak=Feeders=Math.Clamp(feeders,0,Capacity);feedingLevel=peak;startPhase=phase;
                alive=Mask(Capacity);held=0;
            }
            internal Func<V,float> floor;
            // Configure motion without restarting the school or modifying ownership.
            public void SetHabitat(HabitatProfile profile){
                habitat=profile;Species=profile.Species;Radius=profile.Radius;cruise=profile.Speed;
                Velocity=Soundings.Unit(course)*cruise;
            }
            // Optional practice habitat. Company schools keep the original sampler.
            public Func<School,FishSample,int,FishSample> SampleProfile;
            public FishSample Sample(int i,int tick)
            {
                float t=Species==ScallopGround.Kind?0:tick*Motor.Dt; // Scallops stay where they lie.
                float a=i*2.399963f+phase+.15f*t;
                float r=Spread*Sqrt((i+.5f)/Capacity);
                V p=Center+Soundings.At(r*Cos(a),r*.83f*Sin(a));
                float shallow=1.42f+.74f*Sin(i*2.54f+t*.7f);
                float deep=CoreDepth+.56f*Sin(i*1.73f+t*.3f);
                float mix=i>=peak?0:Math.Clamp((feedingLevel-i)*.38f+.62f,0,1);
                float z=deep+(shallow-deep)*mix;
                var sample=new FishSample(i,p,Min((floor==null?Soundings.Depth(p):floor(p))-.4f,z+Alarm*6.5f));
                return SampleProfile==null ? sample : SampleProfile(this,sample,tick);
            }
        }
        static uint Mask(int n)=>n==32 ? uint.MaxValue:(1u<<n)-1;
        static int Count(uint n){int i=0;while(n!=0){n&=n-1;i++;}return i;}
        public readonly int Seed;
        public int Tick{get;private set;}
        public School[] Groups{get;private set;}
        public readonly int[] Visible={0,0,0};
        public int Captured{get;private set;}
        public int Releases{get;private set;}
        // Optional per-trip adapter. Existing Gull voyages have no regional overrides.
        readonly IPracticeWater practice;
        internal bool Roams=>practice==null; // The schools steer themselves and swim home, as in Gull Inlet. Otherwise each follows a circuit or a course that starts from its den.
        internal Population(int seed,IPracticeWater water,School[] schools)
        {
            Seed=seed;practice=water;Groups=schools;
            foreach(var group in Groups)group.floor=water.Depth;
        }
        // bottomFish adds the longline grounds after the usual schools. They use their own random numbers,
        // so the mackerel of a given seed are the same with and without them.
        public Population(int seed,bool bottomFish):this(seed)
        {
            if(!bottomFish)return;
            int first=Groups.Length; // Index of the first cod school.
            var all=Groups;Array.Resize(ref all,first+BottomGround.All.Length);Groups=all;
            var dice=new Random(seed^0x4c494e45);
            for(int k=0;k<BottomGround.All.Length;k++)
            {
                var g=BottomGround.All[k];bool flat=g.Species==StockKind.Halibut;
                var habitat=new HabitatProfile(g.Species,12,58,Soundings.Depth(g.Point),flat?20:22,flat?.05f:.08f);
                var s=Groups[first+k]=new School{Id=first+k,Home=0,den=g.Point,range=BottomGround.Width,habitat=habitat,
                    Center=g.Point+Soundings.Unit((float)dice.NextDouble()*360)*(BottomGround.Width*.7f*(float)dice.NextDouble()),
                    Species=g.Species,Radius=habitat.Radius,cruise=habitat.Speed,CoreDepth=100,
                    course=(float)dice.NextDouble()*360,phase=(float)dice.NextDouble()*6.28f};
                s.Start(g.Stock,0);
                s.Velocity=Soundings.Unit(s.course)*s.cruise;
            }
        }
        // Adds the herring grounds after the usual schools, with their own random numbers, as bottomFish does.
        public static Population WithHerring(int seed)
        {
            var day=new Population(seed);
            int first=day.Groups.Length; // Index of the first herring school.
            var all=day.Groups;Array.Resize(ref all,first+HerringGround.All.Length);day.Groups=all;
            var dice=new Random(seed^0x4e455421);
            for(int k=0;k<HerringGround.All.Length;k++)
            {
                var g=HerringGround.All[k];
                var habitat=new HabitatProfile(StockKind.Herring,9,58,Soundings.Depth(g.Point),7,.3f);
                var s=all[first+k]=new School{Id=first+k,Home=0,den=g.Point,range=HerringGround.Width,habitat=habitat,netOnly=true,
                    Center=g.Point+Soundings.Unit((float)dice.NextDouble()*360)*(HerringGround.Width*.5f*(float)dice.NextDouble()),
                    Species=StockKind.Herring,Radius=habitat.Radius,cruise=habitat.Speed,CoreDepth=8,
                    course=(float)dice.NextDouble()*360,phase=(float)dice.NextDouble()*6.28f};
                s.Start(g.Stock,g.Stock);
                s.Velocity=Soundings.Unit(s.course)*s.cruise;
            }
            return day;
        }
        // Adds the shrimp grounds after the schools already there, with their own random numbers, as WithHerring does.
        public Population WithShrimp()=>Patches(ShrimpGround.Kind,Array.ConvertAll(ShrimpGround.All,g=>(g.Point,g.Stock)),0x5348524d,ShrimpGround.Width,ShrimpGround.Radius,100);
        // The same for the squid grounds. By day and without a light they keep to 15 m.
        public Population WithSquid()=>Patches(SquidGround.Kind,Array.ConvertAll(SquidGround.All,g=>(g.Point,g.Stock)),0x53515549,SquidGround.Width,SquidGround.Radius,15);
        // The same for the tuna grounds.
        public Population WithTuna()=>Patches(TunaGround.Kind,Array.ConvertAll(TunaGround.All,g=>(g.Point,g.Stock)),0x54554e41,TunaGround.Width,TunaGround.Radius,20);
        // Adds the scallop beds of the region the game is in, after the schools already there.
        internal Population WithScallops()
        {
            var beds=ScallopGround.All;int first=Groups.Length; // first: index of the first bed.
            var all=Groups;Array.Resize(ref all,first+beds.Length);Groups=all;
            for(int k=0;k<beds.Length;k++)
            {
                var s=all[first+k]=new School{Id=first+k,Home=0,den=beds[k].Point,Center=beds[k].Point,Species=ScallopGround.Kind,netOnly=true,
                    Radius=ScallopGround.Radius,CoreDepth=100,phase=(Seed&1023)*.0061f+k,floor=practice==null?null:practice.Depth}; // phase: they lie elsewhere on it every day.
                s.Start(beds[k].Stock,0);
            }
            return this;
        }
        // species: what lives there. places: middle and stock of each ground. salt: keeps its random numbers apart. width, radius: how far a school
        // may wander and its size, metres. core: its depth, metres, never below the bottom.
        Population Patches(StockKind species,(V Point,int Stock)[] places,int salt,float width,float radius,float core)
        {
            int first=Groups.Length; // Index of the first patch.
            var all=Groups;Array.Resize(ref all,first+places.Length);Groups=all;
            var dice=new Random(Seed^salt);
            for(int k=0;k<places.Length;k++)
            {
                var g=places[k];
                var habitat=new HabitatProfile(species,12,58,Soundings.Depth(g.Point),radius,.05f);
                var s=all[first+k]=new School{Id=first+k,Home=0,den=g.Point,range=width,habitat=habitat,netOnly=true,
                    Center=g.Point+Soundings.Unit((float)dice.NextDouble()*360)*(width*.7f*(float)dice.NextDouble()),
                    Species=species,Radius=habitat.Radius,cruise=habitat.Speed,CoreDepth=core,
                    course=(float)dice.NextDouble()*360,phase=(float)dice.NextDouble()*6.28f};
                s.Start(g.Stock,0);
                s.Velocity=Soundings.Unit(s.course)*s.cruise;
            }
            return this;
        }
        public Population(int seed)
        {
            Seed=seed;
            uint state=unchecked((uint)seed*2654435761u+17);
            float Roll(){state=unchecked(1664525u*state+1013904223u);return (state>>8)/16777216f;}
            Groups=new School[1+PerDay+Apiece*(Banks.Gull.Length-Banks.Inshore)];
            // Group zero is the bounded incidental catch pool. It produces no acoustic target.
            Groups[0]=new School();Groups[0].Start(6,0);
            for(int i=1;i<Groups.Length;i++)
            {
                int home=i<=PerDay?(i-1)%Banks.Inshore:Banks.Inshore+(i-1-PerDay)/Apiece; // Index into Gull.
                Bank bank=Banks.Gull[home];
                var habitat=HabitatProfile.Mackerel(bank.Zone);
                V p=bank.Point;
                for(int attempt=0;attempt<64;attempt++)
                {
                    V q=bank.Point+Soundings.Unit(360*Roll())*(bank.Width*Sqrt(Roll()));
                    if(!Soundings.Suitable(q,16) || Inlet.Range(q,Harbor.Berth)<Quay || Soundings.Depth(q)<habitat.MinDepth || Soundings.Depth(q)>habitat.MaxDepth)continue;
                    if(i==1 && (q.Z<5 || Abs(q.X)>32 || !Soundings.Leg(Harbor.Berth,q) ||
                        !Soundings.Leg(q,q-V.UnitX*13)))continue;
                    bool apart=true;
                    for(int k=1;k<i;k++)if(Inlet.Range(Groups[k].Center,q)<29)apart=false;
                    if(apart){p=q;break;}
                }
                bool far=bank.Zone==Habitat.Offshore;
                var s=Groups[i]=new School{Id=i,Home=home,den=bank.Point,range=bank.Width,Center=p,habitat=habitat,Species=Banks.PollockBank(home)?StockKind.Pollock:habitat.Species,Radius=habitat.Radius,
                    course=Roll()*360,phase=Roll()*6.28f,cruise=habitat.Speed+Roll()*.36f,
                    CoreDepth=i%4==0?14:8+Roll()*3};
                int size=Math.Min(MaxFish,(far?30:26)+(int)(Roll()*7));bool full=Full(bank.Point);
                if(full)size=MaxFish;
                s.Start(size,i==1 || full?size:i%4==0?0:i%3==0?12:size*3/4);
                s.Velocity=Soundings.Unit(s.course)*s.cruise;
            }
        }
        public int Query(int id,int tick,FishSample[] samples,out SchoolView view)
        {
            view=default;
            if(id<1 || id>=Groups.Length || tick!=Tick || samples==null || samples.Length<32)return 0;
            var s=Groups[id];
            view=new SchoolView{Id=id,Tick=tick,Center=s.Center,Velocity=s.Velocity,Species=s.Species,
                Radius=s.Spread,Available=s.Available,Alarm=s.Alarm};
            int n=0;
            for(int j=0;j<s.Capacity;j++)if((s.Free&(1u<<j))!=0)samples[n++]=s.Sample(j,tick);
            return n;
        }
        public void Advance(V boat,float throttle,float speed)
        {
            if(Tick==0)foreach(var s in Groups)s.Size(0); // Measures where each one starts.
            Tick++;
            if(practice!=null){practice.Move(this,boat,throttle,speed);return;}
            float noise=Math.Clamp(Max((Abs(throttle)-Fishery.Quiet)/(1-Fishery.Quiet),(speed-8)/6),0,1); // speed: knots.
            for(int i=1;i<Groups.Length;i++)
            {
                var s=Groups[i];s.clock=Tick;
                if(s.Species==ScallopGround.Kind)continue; // Nothing moves or frightens them.
                V away=s.Center-Fishery.Flat(boat);
                float d=away.Length(),threat=noise*Math.Clamp((31-d)/16,0,1);
                s.Alarm=Max(Min(threat,s.Alarm+.018f),Max(0,s.Alarm-.0025f));
                if(s.Id>1 && s.peak>0 && !s.Rich)
                {
                    float feed=.5f+.5f*Sin(Tick*Motor.Dt*.037f+s.startPhase);
                    float target=s.peak*(.22f+.78f*feed);
                    float least=s.penned>=Tick-1?0:-.009f; // Fish that stop feeding go down, too deep for a net. In one that closes round them none do.
                    s.feedingLevel+=Math.Clamp(target-s.feedingLevel,least,.009f);
                    s.Feeders=Math.Min(s.peak,(int)Ceiling(s.feedingLevel+1.64f));
                }
                if(Tick%10==1)
                {
                    var home=s.den-s.Center;
                    float theta=s.course+46*Sin(.031f*Tick*Motor.Dt+s.phase);
                    V desired=Soundings.Unit(theta)*s.cruise;
                    // A gentle cross-slope correction keeps a travelling school near its depth band.
                    if(s.Id!=1)
                    {
                        float depth=Soundings.Depth(s.Center);
                        V slope=Soundings.At(Soundings.Depth(s.Center+V.UnitX*4)-depth,
                            Soundings.Depth(s.Center+V.UnitZ*4)-depth);
                        desired+=slope*Math.Clamp((s.habitat.PreferredDepth-depth)*.013f,-.16f,.16f);
                    }
                    if(home.Length()>s.range*.78f)desired+=V.Normalize(home)*.93f;
                    if(d>.01f)desired+=away/d*(threat*1.7f);
                    if(s.netOnly)desired*=.4f; // Slow enough to put a net round.
                    s.Velocity=V.Lerp(s.Velocity,desired,.14f);
                    if(!Room(s.Center+s.Velocity*5,s.Radius*1.5f+1))
                    {s.course+=131;s.Velocity*=-.45f;}
                }
                V next=s.Center+s.Velocity*Motor.Dt;
                if(Room(next,s.Radius*1.5f))s.Center=next;
                else {s.course+=92;s.Velocity*=-.5f;}
            }
        }
        public void Project(ref Fishery fish,V boat)
        {
            // Retain a visible slot until it fades. Slots are never used as stock keys.
            for(int j=0;j<3;j++)
            {
                int best=0;
                float range=210;
                for(int i=1;i<Groups.Length;i++)
                {
                    var s=Groups[i];
                    float d=Inlet.Range(s.Center,boat)+(Visible[j]==i?-12:0);
                    if(d>=range || s.Feeding==0 || !(practice?.Leg(boat,s.Center,0)??Soundings.Leg(boat,s.Center,0)))continue;
                    bool used=false;
                    for(int k=0;k<j;k++)if(Visible[k]==i)used=true;
                    if(!used){best=i;range=d;}
                }
                Visible[j]=best;
            }
            fish.Port=Visual(0);fish.Starboard=Visual(1);fish.Outer=Visual(2);
        }
        Shoal Visual(int slot)
        {
            var s=Groups[Visible[slot]];
            return new Shoal{EastMm=(short)Round(s.Center.X*10),NorthMm=(short)Round(s.Center.Z*10),
                Alarm=s.Id==0?(byte)255:(byte)(201+Round(50*s.Alarm)),
                Loss=(byte)(255-255*s.Feeding/s.Capacity)};
        }
        public long NextRodOperation()=> (1L<<48) + ++rodNumber;
        long rodNumber;
        public int Slot(int id)=>id<=0?-1:Array.IndexOf(Visible,id);
        public int Patch(V point)
        {
            for(int i=1;i<Groups.Length;i++)
            {
                var s=Groups[i];
                if(!s.netOnly && Inlet.Range(s.Center,point)<=s.Radius && s.Feeding>0)return i;
            }
            return -1;
        }

        // A unique operation belongs to one population instance. A closed operation
        // remains a tombstone for this day. Retries cannot consume or release twice.
        struct Claim {public int Id;public uint Bits;public bool Closed;}
        readonly Dictionary<long,Claim> claims=new Dictionary<long,Claim>();
        public uint Reserve(long op,int id,int observedTick,uint eligible,int cap)
        {
            if(op<=0 || id<0 || id>=Groups.Length || observedTick!=Tick || cap<1 || claims.ContainsKey(op))return 0;
            var s=Groups[id];
            uint mask=s.Free&eligible,chosen=0;
            int left=Math.Min(cap,12);
            while(mask!=0 && left-->0){chosen|=mask&unchecked(0u-mask);mask&=mask-1;}
            claims.Add(op,new Claim{Id=id,Bits=chosen,Closed=chosen==0});
            s.held|=chosen;
            return chosen;
        }
        public int Close(long op,bool capture)
        {
            if(!claims.TryGetValue(op,out var c)||c.Closed)return 0;
            c.Closed=true;claims[op]=c;
            var s=Groups[c.Id];
            s.held&=~c.Bits;
            int n=Count(c.Bits);
            if(capture){s.alive&=~c.Bits;Captured+=n;}
            else {Releases+=n;if(s.Species!=ScallopGround.Kind)s.Alarm=Max(s.Alarm,.2f);} // Nothing frightens scallops, or they would lie elsewhere from then on.
            return n;
        }
        public int Dip(V point,int rail,int revision,long op)
        {
            int id=Patch(point);
            uint mask;
            if(id<0)
            {
                for(int i=1;i<Groups.Length;i++)
                    if(!Groups[i].Bottom && Inlet.Range(point,Groups[i].Center)<=Groups[i].Spread)return -1;
                if(practice!=null || !Soundings.Suitable(point) || Soundings.Depth(point)>36 ||
                    unchecked((uint)(Seed*137+Tick*43+rail*29+revision*1879))%13!=0)return -1;
                id=0;mask=uint.MaxValue;
            }
            else
            {
                var s=Groups[id];mask=0;
                for(int i=0;i<s.Feeders;i++)if((s.Free&(1u<<i))!=0 && s.Sample(i,Tick).Depth<=2.5f)mask|=1u<<i;
            }
            return Reserve(op,id,Tick,mask,1)==0?-1:id;
        }
    }
    public sealed partial class Watch
    {
        // One tick of the fight of a pollock, or of another fish that dives. It runs down instead of across, and the reel alone hardly moves it: the rod has to be
        // pumped. done: set, so that StepFishing leaves out the mackerel's fight. The rest: see FishFight.Step.
        partial void PollockFight(ref Rod r,int n,Frame hull,Command cmd,ISea sea,int lightTouch,float crank,ref bool done)
        {
            if(!RodFish.Dives(Fishing.Kind(r)) && !(r.Pollock && Region.Now.Rod==MarketFish.Pollock))return; // Rods meet only divers where pollock is the region's rod fish.
            done=true;
            FishFight.Step(ref r,ref fights[n],n,hull,cmd,sea,lightTouch,StockKind.Pollock,Fishing.Mark(r).Scale,atlantic:Region.Now.Rod==MarketFish.Mackerel,demanding:true,company:true,crank:crank);
        }
        // Adds the cod and halibut grounds for the longline kit and the gillnet, the squid for the jigging gear, the tuna for their rods, or the herring for a net that can catch. seed is the trip seed, so the
        // mackerel stay the same as without the kit.
        partial void StockBottom(int seed)
        {
            if(Region.Water!=null)Grounds=Region.Water.Open(seed);
            else if(Fitted is RailKit.Longline or RailKit.Gill)Grounds=new Population(seed,true);
            else if(Fitted==RailKit.Squid)Grounds=new Population(seed).WithSquid();
            else if(Fitted==RailKit.Tuna)Grounds=new Population(seed).WithTuna();
            else if(Deck.Boat==Boat.BlueHeron)Grounds=Population.WithHerring(seed).WithShrimp();
            else if(NetRig?.Catching==true)Grounds=Population.WithHerring(seed);
            if(Deck.Boat==Boat.BlueHeron)Grounds.WithScallops(); // Only her dredge reaches them.
        }
    }
}
