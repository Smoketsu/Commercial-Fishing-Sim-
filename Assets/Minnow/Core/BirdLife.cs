using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One bird at one moment.
    public readonly struct Sighting
    {
        public readonly int Id;         // The same bird has the same number all trip, on every computer.
        public readonly BirdKind Kind;  // Which bird.
        public readonly bool Rare;      // One of the trip's few rarities.
        public readonly bool Afloat;    // Sits on the water. Point.Y is then measured from the surface of the sea.
        public readonly V Point;        // Middle of the body, world metres.
        public readonly V Heading;      // Where the bill points, one metre long.
        public readonly float Bank;     // Lean to its right, radians.
        public readonly float Wing;     // Wings above level, radians. Negative on the downstroke.
        public readonly bool Perched;   // Sits on a pile or a roof, wings folded.
        public Sighting(int id,BirdKind kind,bool rare,bool afloat,V point,V heading,float bank,float wing,bool perched=false)
        {Perched=perched;Id=id;Kind=kind;Rare=rare;Afloat=afloat;Point=point;Heading=heading;Bank=bank;Wing=wing;}
    }

    // All birds of one trip. Places follow only from the region, the trip's seed and the trip's time, so nothing is sent between players.
    // None of these birds dives or circles low: a flock doing that always marks fish, see Feed.
    public sealed class BirdLife
    {
        public const float Cell=260;       // The sea is split into squares this wide, metres. Each has its own flocks.
        public const float High=18;        // Lowest height of a circling bird, metres. Feeding gulls stay well below it.
        public const int Rarities=3;       // Rare flocks in a trip.
        public const float Shy=35;         // Birds on the water make way for a boat this close, metres.
        const float Wide=230;              // Widest circle flown, metres. So wide that it looks straight.
        const float Lift=16,Over=50;       // Low birds climb this much over a boat, starting this far from it. Metres.
        const float Shallow=8;             // Flocks keep to water deeper than this, which holds them off cliffs. Metres.
        const int RareId=1<<28,FeedId=1<<29; // Added to the numbers of rare and of feeding birds.

        // A group that stays together all trip.
        sealed class Flock
        {
            public int Id;                 // Number of its first bird.
            public BirdType Type;          // What they are.
            public int Count;              // How many.
            public bool Afloat,Rare;       // On the water. One of the rarities.
            public V Middle;               // Middle of the circle they fly, or of the raft. Flat.
            public float Radius;           // Of that circle, or of the raft, metres.
            public float Height;           // Above the sea, metres.
            public float Turn;             // Radians a second round the circle. Negative goes the other way.
            public float Phase;            // Where on the circle they begin, radians.
        }
        readonly RegionId region;          // Where the trip is.
        readonly int seed;                 // The trip's seed.
        readonly IPracticeWater water;     // The region's chart. Null in Gull Inlet.
        readonly BirdRoll roll;            // The region's birds.
        readonly Dictionary<(int,int),Flock[]> cells=new Dictionary<(int,int),Flock[]>(); // Squares worked out so far.
        readonly List<Flock> rare=new List<Flock>(); // The trip's rarities, then its harbor flocks, in the air and afloat.
        readonly List<Sighting> perched=new List<Sighting>(); // Birds that sit on piles and roofs all trip.
        // Pelicans wait near every berth: on the quay's posts in Gull Inlet, on the water elsewhere. More of them than usual means that they are
        // after the catch, see PelicanRaid.
        const int Pod=6;                   // Pelicans there on a day of a raid.
        const float PostX=-11.76f,PostTop=1.414f; // The quay's edge posts: metres east of the berth, and the height of their tops.
        static readonly float[] posts={0,5.02f,7.53f,10.04f,12.55f,-12.55f}; // Posts that no gull, rope or gangway uses, metres north of the berth.
        readonly List<Sighting> pelicans=new List<Sighting>(); // Those on posts.
        Flock pod;                         // Those on the water. Null in Gull Inlet.
        /// <summary>Pelicans that have left their places to raid the boat, a bit each. The raid draws them, so Near leaves them out.</summary>
        public int Flown;

        public BirdLife(RegionId region,int seed)
        {
            this.region=region;this.seed=seed;water=Region.WaterOf(region);roll=BirdRoll.Of(region);
            var dice=new Dice(seed,(int)region,7919);
            for(int i=0;i<200 && rare.Count<Rarities;i++)
            {
                float a=dice.Next(0,2*PI),r=dice.Next(200,900);          // Bearing and distance from the berth.
                var flock=Settle(ref dice,BirdType.Of(roll.Rare),Harbor.Berth+new V(r*Sin(a),0,r*Cos(a)),RareId|rare.Count<<5);
                if(flock!=null){flock.Rare=true;rare.Add(flock);}
            }
            foreach(var kind in roll.Harbor)
                for(int i=0;i<60;i++)
                {
                    float a=dice.Next(0,2*PI),d=dice.Next(40,130);        // Bearing and distance from the berth.
                    var spot=Harbor.Berth+new V(d*Sin(a),0,d*Cos(a));
                    if(Depth(spot)<3)continue;                            // Over the water, but the circle may cross docks and low shore.
                    var type=BirdType.Of(kind);float r=dice.Next(20,38);
                    rare.Add(new Flock{Id=RareId|rare.Count<<5,Type=type,Count=14,Middle=Fishery.Flat(spot),Radius=r,Height=dice.Next(High,High+2),
                        Turn=(dice.Below(2)*2-1)*type.Speed/r,Phase=dice.Next(0,2*PI)});
                    break;
                }
            foreach(var spot in roll.Rafts)
            {
                var type=BirdType.Of(roll.Harbor[dice.Below(roll.Harbor.Length)]);
                rare.Add(new Flock{Id=RareId|rare.Count<<5,Type=type,Count=2+dice.Below(5),Afloat=true,Middle=Fishery.Flat(Harbor.Berth+spot),Radius=5,Phase=dice.Next(0,2*PI)});
            }
            float wind=dice.Next(0,2*PI);                                 // Sitting gulls all face about this way, radians.
            for(int i=0;i<roll.Perches.Length;i++)
            {
                var type=BirdType.Of(roll.Harbor[dice.Below(roll.Harbor.Length)]);float h=wind+dice.Next(-.5f,.5f); // h: where it looks, radians.
                if(dice.Below(100)>=60)continue;                          // Nobody sits here this trip.
                perched.Add(new Sighting((RareId|rare.Count<<5)+i,type.Kind,false,false,Harbor.Berth+roll.Perches[i]+V.UnitY*(.13f*type.Length), // The belly rests on the pile.
                    new V(Sin(h),0,Cos(h)),0,0,true));
            }
            Gather();
        }
        // Puts the pelicans in their places. Their dice are their own, so the other birds of a trip don't depend on them.
        void Gather()
        {
            var type=BirdType.Of(BirdKind.BrownPelican);var dice=new Dice(seed,(int)region,4241);
            int count=PelicanRaid.Due(seed)?Pod:2,id=RareId|rare.Count+1<<5;   // How many, and the number of the first.
            if(region==RegionId.GullInlet)
            {
                int first=dice.Below(Pod);                                    // The post of the first one.
                for(int i=0;i<count;i++)
                {
                    float h=PI/2+dice.Next(-.7f,.7f);                         // Where it looks, radians. Out over the water.
                    pelicans.Add(new Sighting(id+i,type.Kind,false,false,Harbor.Berth+new V(PostX,PostTop+.13f*type.Length,posts[(first+i)%Pod]),
                        new V(Sin(h),0,Cos(h)),0,0,true));
                }
                return;
            }
            if(roll.Pod is V open)pod=new Flock{Id=id,Type=type,Afloat=true,Middle=Fishery.Flat(Harbor.Berth+open),Radius=5,Phase=dice.Next(0,2*PI)}; // open: its place from the berth.
            for(int i=0;i<400 && pod==null;i++)
            {
                float a=dice.Next(0,2*PI),d=dice.Next(45,45+i*.4f);            // Bearing and distance from the berth. It looks farther out as it goes.
                pod=Settle(ref dice,type,Harbor.Berth+new V(d*Sin(a),0,d*Cos(a)),id);
            }
            if(pod!=null)pod.Count=count;
        }
        /// <summary>Where pelican i, 0 to 5, waits when it isn't raiding. A far place in the air when this trip has fewer. time and boat: as in Near.</summary>
        public V Roost(int i,float time,V boat)
        {
            boat.Y=0;
            if(i<pelicans.Count)return pelicans[i].Point;
            if(pod!=null && i<pod.Count)return Sitting(pod,i,time,boat).Point;
            return Harbor.Berth+new V(95+4*i,24+i,45-7*i);
        }
        public bool Matches(RegionId region,int seed)=>this.region==region && this.seed==seed;

        // Adds every bird within range metres of p to found. time: seconds since the trip began. boat: middle of the crew's boat, which birds avoid.
        public void Near(V p,float range,float time,V boat,List<Sighting> found)
        {
            p.Y=boat.Y=0;
            float reach=range+Wide+Cell/2; // A flock can be this far from the middle of its own square.
            int x0=(int)Floor((p.X-reach)/Cell),x1=(int)Floor((p.X+reach)/Cell),z0=(int)Floor((p.Z-reach)/Cell),z1=(int)Floor((p.Z+reach)/Cell);
            for(int x=x0;x<=x1;x++)for(int z=z0;z<=z1;z++)
                foreach(var flock in At(x,z))Add(flock,p,range,time,boat,found);
            foreach(var flock in rare)Add(flock,p,range,time,boat,found);
            foreach(var bird in perched)if(V.Distance(p,Fishery.Flat(bird.Point))<=range)found.Add(bird);
            for(int i=0;i<Pod;i++)
            {
                if((Flown>>i&1)!=0 || i>=(pod?.Count??pelicans.Count))continue;
                var bird=pod!=null?Sitting(pod,i,time,boat):pelicans[i];
                if(V.Distance(p,Fishery.Flat(bird.Point))<=range)found.Add(bird);
            }
        }
        // Adds the birds that dive over one school. number: stays with the school, 0 to 65535. school: its middle. birds: how many, at most 32.
        // Every ten more are of the roll's next kind and fly in a wider ring above the others.
        public void Feed(int number,V school,float time,List<Sighting> found,int birds=10)
        {
            const float cycle=5.2f;        // Seconds from one dive to the next.
            number&=0xffff;school.Y=0;
            V At(int j,float t)
            {
                float a=.8f*t+number+j*2.4f;                             // Bearing from the school.
                float u=(t+number*.7f+j*cycle/birds)%cycle/cycle;        // Part of the time to the next dive.
                float down=Max(0,1-Abs(u-.5f)*7);                        // 0 circling, 1 at the water.
                float r=(6+j%4*1.7f+j/10*4)*(1-.7f*down);
                return school+new V(r*Sin(a),(8+j%5*1.1f+j/10*6)*(1-down*down*(3-2*down))+.25f,r*Cos(a));
            }
            for(int j=0;j<birds;j++)
            {
                var type=BirdType.Of(roll.Feeders[(number+j/10)%roll.Feeders.Length]);
                V at=At(j,time),way=At(j,time+.05f)-at;
                float fold=way.Y<-.35f?.9f:.55f*Sin(2*PI*type.Beat*time+j); // Wings are held up in the dive.
                found.Add(new Sighting(FeedId|number<<5|j,type.Kind,false,false,at,V.Normalize(way),.3f,fold));
            }
        }

        static void Add(Flock f,V p,float range,float time,V boat,List<Sighting> found)
        {
            if(V.Distance(p,f.Middle)>range+f.Radius+20)return;
            for(int j=0;j<f.Count;j++)
            {
                var bird=f.Afloat?Sitting(f,j,time,boat):Flying(f,j,time,boat);
                if(V.Distance(p,Fishery.Flat(bird.Point))<=range)found.Add(bird);
            }
        }
        static Sighting Sitting(Flock f,int j,float time,V boat)
        {
            float a=f.Phase+j*2.4f,r=f.Radius*Sqrt((j+.5f)/f.Count);     // An even, loose raft.
            float drift=time*.05f+j;                                      // They paddle about slowly.
            V at=f.Middle+new V(r*Sin(a)+1.2f*Sin(drift),0,r*Cos(a)+1.2f*Cos(1.3f*drift));
            V off=at-boat;float gap=off.Length();
            float close=1-RodMotion.Ramp(gap/Shy);                        // 0 away from the boat, 1 right beside it.
            at+=(gap>.01f?off/gap:V.UnitX)*close*(Shy-gap);               // Never under the hull. Right in the middle, any way out will do.
            float under=f.Type.Dives?RodMotion.Ramp(2*close-j%3*.2f):0;   // They go down one after another.
            float h=f.Phase+.4f*Sin(drift*.7f)+j%3*.3f;                   // Where it looks, radians.
            return new Sighting(f.Id+j,f.Type.Kind,f.Rare,true,at+V.UnitY*(.05f*f.Type.Length-1.5f*under),new V(Sin(h),0,Cos(h)),0,0);
        }
        static Sighting Flying(Flock f,int j,float time,V boat)
        {
            V At(float t)
            {
                float lag=j*f.Type.Span*1.9f/f.Radius*Sign(f.Turn);        // Each flies behind the one before.
                float a=f.Phase+f.Turn*t-lag;
                float r=f.Radius,y=f.Height;
                if(f.Type.Way==BirdWay.Soar){a+=j*2.1f+.3f*Sin(.11f*t+j);y+=j%4*2.5f+2*(1+Sin(.17f*t+j));r+=j%3*3;} // Spread round the whole circle.
                else if(f.Type.Way==BirdWay.Skim)y+=2.5f*(1+Sin(.7f*t+j));  // Up into the wind and down behind the wave.
                else{y+=.35f*Sin(.9f*t+j*.6f);r+=j%2*.5f;}
                V at=f.Middle+new V(r*Sin(a),0,r*Cos(a));
                if(f.Type.Way!=BirdWay.Soar)y+=Lift*(1-RodMotion.Ramp(V.Distance(at,boat)/Over));
                at.Y=y;return at;
            }
            V now=At(time),way=At(time+.05f)-now;
            float lean=Atan(f.Turn*f.Type.Speed/9.81f);                    // The lean that turn needs.
            // Gulls, gannets and eagles glide between a few beats. Auks and ducks never stop beating.
            float glide=f.Type.Way==BirdWay.Line?1:RodMotion.Ramp(2*Sin(.6f*time+j*1.7f)-.6f);
            float wing=.12f*(1-glide)+glide*(.08f+.6f*Sin(2*PI*f.Type.Beat*time+j*1.3f));
            return new Sighting(f.Id+j,f.Type.Kind,f.Rare,false,now,V.Normalize(way),lean,wing);
        }

        Flock[] At(int x,int z)
        {
            if(cells.TryGetValue((x,z),out var flocks))return flocks;
            var list=new List<Flock>();                                   // The square's flocks.
            var dice=new Dice(seed,x,z);
            int first=((x&0x3ff)<<10|z&0x3ff)<<7;                         // Number of the square's first bird.
            for(int i=0;i<roll.Tries;i++)
            {
                var type=BirdType.Of(roll.Common[dice.Below(roll.Common.Length)]);
                var spot=new V((x+dice.Next(0,1))*Cell,0,(z+dice.Next(0,1))*Cell);
                if(dice.Below(100)>=65)continue;
                var flock=Settle(ref dice,type,spot,first|i<<5);
                if(flock!=null)list.Add(flock);
            }
            if(roll.Colony.Length>0 && water is ChartedWater chart)
                for(int i=0,n=0;i<chart.Stacks.Length && n<2;i++)         // n: colonies in this square.
                {
                    var rock=chart.Stacks[i];
                    if((int)Floor(rock.Point.X/Cell)!=x || (int)Floor(rock.Point.Z/Cell)!=z || rock.Tall<8)continue;
                    var type=BirdType.Of(roll.Colony[i%roll.Colony.Length]);
                    float r=rock.Radius+16;
                    bool room=true;                                       // No other rock or cliff in the way.
                    for(int k=0;k<24;k++)room&=chart.Shore(rock.Point+new V(r*Sin(k*PI/12),0,r*Cos(k*PI/12)))>6;
                    if(!room)continue;
                    list.Add(new Flock{Id=first|2+n++<<5,Type=type,Count=14,Middle=Fishery.Flat(rock.Point),Radius=r,Height=Math.Clamp(rock.Tall*.6f,7,45),
                        Turn=(i%2==0?1:-1)*type.Speed*.7f/r,Phase=dice.Next(0,2*PI)});
                }
            return cells[(x,z)]=list.ToArray();
        }
        // Finds room for a flock at a spot. Null when it is land, or too close to it.
        Flock Settle(ref Dice dice,BirdType type,V spot,int id)
        {
            var f=new Flock{Id=id,Type=type,Count=type.Least+dice.Below(type.Most-type.Least+1),Middle=spot,Phase=dice.Next(0,2*PI),
                Afloat=dice.Below(100)<type.Afloat};
            int hand=dice.Below(2)*2-1;                                   // 1 or -1: which way round.
            f.Radius=f.Afloat?1.5f+Sqrt(f.Count)*1.6f:type.Way==BirdWay.Soar?dice.Next(20,38):dice.Next(150,Wide);
            f.Height=type.Kind==BirdKind.BaldEagle?dice.Next(35,60):type.Way==BirdWay.Soar?dice.Next(High,34):type.Way==BirdWay.Skim?dice.Next(1.5f,3):dice.Next(1.5f,4);
            float least=f.Afloat?f.Radius:type.Way==BirdWay.Soar?20:60;    // Smallest circle worth flying.
            for(;f.Radius>=least;f.Radius*=.7f)
                if(Open(f.Middle,f.Radius+8)){f.Turn=hand*type.Speed/f.Radius;return f;}
            return null;
        }
        // Whether a circle and its middle lie over deep water. radius: metres.
        bool Open(V middle,float radius)
        {
            if(!Deep(middle))return false;
            int n=Math.Max(8,(int)(2*PI*radius/18));                      // A look every 18 m.
            for(int i=0;i<n;i++)
            {
                float a=2*PI*i/n;
                if(!Deep(middle+new V(radius*Sin(a),0,radius*Cos(a))))return false;
            }
            return true;
        }
        // Metres of water at p in this trip's region, 0 on land.
        public float Depth(V p)=>water!=null?water.Depth(p):Soundings.GullDepth(p);
        bool Deep(V p)=>Depth(p)>Shallow;

        // Random numbers that come out the same on every computer.
        struct Dice
        {
            uint state;                    // Changes with every number drawn.
            public Dice(int a,int b,int c){state=unchecked((uint)a*0x9e3779b1u^(uint)b*0x85ebca77u^(uint)c*0xc2b2ae3du);Draw();Draw();}
            uint Draw()
            {
                uint z=unchecked(state+=0x9e3779b9u);
                z=unchecked((z^z>>16)*0x21f0aaadu);z=unchecked((z^z>>15)*0x735a2d97u);
                return z^z>>15;
            }
            public int Below(int n)=>(int)(Draw()%(uint)n);
            public float Next(float low,float high)=>low+(high-low)*(Draw()>>8)/(1<<24);
        }
    }
}
