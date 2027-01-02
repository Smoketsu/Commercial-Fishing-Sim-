using System;
using System.Collections.Generic;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;

namespace Minnow.Heron
{
    // The fish of the Blue Heron's trawl and ring net as they are seen: packed in the hanging bag, pouring out of its mouth, and limp in a heap on deck.
    // Only for the picture. HeronTrawl owns the catch and says where each counted fish ends up; every screen works the rest out for itself, so nothing of it is in the packet.
    // To look like a catch, each counted fish brings up to three Mates that are only drawn. They stay near it and go down the hatch with it.
    // Each loose fish is four balls in a row, with the weight, the bumps and the limp bend of a dead fish. Scallops, rubble and shrimp are not here, see DeckPile.
    // Metres and seconds, Z from the transom. A fish model lies on its side with its nose toward +Z.
    public sealed class FishPour
    {
        public struct Body                       // One fish to draw.
        {
            public StockKind Kind;
            public FishMark Mark;
            public V At;                         // Its middle.
            public Q Turn;                       // Of its model.
            public float Bend;                   // How far its middle stands out of the line from nose to tail, toward its upper cheek, as a share of its length.
        }
        public readonly List<Body> Shown=new List<Body>(); // What the last Step worked out.
        public int Loose=>fish.Count;            // Fish out of the bag, with the Mates.
        public int Awake {get;private set;}      // Those that still move.
        /// <summary>Middle of the counted fish that is drawn for this slot of the deck. Null when there is none, or when it goes down the hatch.</summary>
        public V? Place(int slot)=>slots[slot] is One f && !f.Down?(f.P[1]+f.P[2])/2:(V?)null;
        public readonly List<(V At,V Speed)> Spray=new List<(V,V)>(); // Drops of water that the landing fish throw up.

        public const int Most=220;               // Most fish that are drawn for one haul, in the bag and on deck. Those of a haul before it come on top.
        public const float Lively=12;            // How long a fish flaps after it has come out, seconds. Trial.
        const int dots=4;                        // Balls in each fish.
        const float h=.01f,G=9.81f;              // Seconds in one step, and gravity.

        sealed class One
        {
            public int Slot=-1;                  // Its slot on deck for a counted fish, -1 for a Mate.
            public One Lead;                     // The counted fish that a Mate belongs to.
            public F Off;                        // Where a Mate wants to lie, from its Lead.
            public StockKind Kind;
            public FishMark Mark;
            public readonly V[] P=new V[dots],O=new V[dots]; // Its balls from tail to nose, now and one step ago.
            public V Cheek=V.UnitY;              // The way its upper cheek faces.
            public float Spin,Radius,Gap;        // Turning about its own length, radians a second. Half the width of a ball, and metres from one to the next.
            public F Goal;                       // Where HeronTrawl has it, or wants it.
            public bool Inside;                  // Some of it is still in the bag, and the netting holds it.
            public bool Down,Landed,Keen;        // It goes into the hatch. It has touched the deck or another fish. It is far from its goal, so the others give way.
            public float Age,Still,Flap=-1;      // Seconds since it came out, since it last moved, and into its present burst of flapping, below 0 between two of them.
            public float Hard;                   // How hard that burst is, 0 to 1.
            public bool Asleep=>Still>.7f;
            public int Seed;                     // For its own look.
            public int Out;                      // What DeckFish.Out said of it last.
        }
        readonly List<One> fish=new List<One>();
        readonly One[] slots=new One[Minnow.Spill.SpillBed.Capacity]; // The counted fish by their slots on deck.
        // A fish in the bag: how far up it lies as a share of the height of the heap, smoothed, and its own number.
        readonly List<(float Up,int Seed)> packed=new List<(float,int)>();
        int seeds;                               // Number of the next fish.
        float spare,clock;                       // Seconds that are not yet stepped, and seconds since the start.

        static float Any(int n,int k){float a=MathF.Sin(n*12.9898f+k*78.233f+1)*43758.5453f;return a-MathF.Floor(a);} // The same number from 0 to 1 every time. k: which of n's numbers.
        /// <summary>It is a fish, so it is drawn here. Everything else is hard, see DeckPile.</summary>
        public static bool Soft(StockKind kind)=>kind!=ScallopGround.Kind && kind!=Rubble.Kind && kind!=ShrimpGround.Kind;
        /// <summary>Room that one piece takes up in the bag, in fish as large as a mackerel.</summary>
        public static float Bulk(StockKind kind)=>!Soft(kind)?3:MathF.Pow(DeckPile.Long(kind)/.31f,2.2f);
        /// <summary>How many fish are drawn beside each counted one. haul: counted fish in the bag, with those that still lie on deck.</summary>
        public static int Mates(int haul,StockKind kind)=>!Soft(kind) || haul<=0?0:
            Math.Clamp((int)(Most/(haul*MathF.Max(1,Bulk(kind)*.7f)))-1,0,3);

        /// <summary>One frame, after nets has done its own. dt: seconds since the last one.</summary>
        public void Step(HeronWatch w,HeronNets nets,float dt)
        {
            var t=w.Trawl;
            clock+=dt;
            if(nets.Anew){fish.Clear();Spray.Clear();packed.Clear();Array.Clear(slots,0,slots.Length);} // Another trip: nothing of the last one is on deck.
            bool full=(nets.Bag || nets.Afloat) && Soft(nets.Kind); // There is a bag with fish in it.
            Match(t,nets);
            int want=full?t.Bag*(1+nets.Mates):0;
            while(packed.Count>want)packed.RemoveAt(0);
            while(packed.Count<want)packed.Add((1,seeds++));
            bool pushed=false;
            foreach(var p in t.Pushers)pushed|=p.Seat>=0 && p.Down;
            spare=MathF.Min(spare+dt,.05f);      // After a slow frame the fish are slow too, and not wild.
            for(;spare>=h;spare-=h)
            {
                Awake=0;
                foreach(var f in fish)if(!f.Asleep || f.Down || pushed)Awake++;
                if(Awake>0)Move(w,nets);
                for(int i=Spray.Count-1;i>=0;i--)
                {
                    var (at,speed)=Spray[i];speed.Y-=G*h;at+=speed*h;
                    if(at.Y<.01f){Spray[i]=Spray[Spray.Count-1];Spray.RemoveAt(Spray.Count-1);}else Spray[i]=(at,speed);
                }
            }
            fish.RemoveAll(f=>
            {
                if(!f.Down || f.P[1].Y>=-.7f && f.Still<=90)return false; // Still counts up for a Mate that does not find the hatch, see Move.
                if(f.Slot>=0 && slots[f.Slot]==f)slots[f.Slot]=null;
                return true;
            });
            Show(nets,dt);
        }

        // Gives every counted fish on deck its body.
        void Match(HeronTrawl t,HeronNets nets)
        {
            var old=(One[])slots.Clone();Array.Clear(slots,0,slots.Length);
            var homeless=new List<DeckFish>();
            foreach(var f in t.Loose)
            {
                if(!Soft(f.Kind))continue;
                var one=old[f.Slot];
                // Not the body of a fish that had this slot before the next bag: one on its way down the hatch, one farther off or of another kind or size, or one that was out for longer.
                if(one!=null && (f.Fall>0 || !one.Down) && one.Kind==f.Kind && one.Mark.Scale==f.Mark.Scale && F.DistanceSquared(one.Goal,f.At)<1 && f.Out>one.Out-8){Take(one,f);old[f.Slot]=null;}
                else if(f.Fall==0)homeless.Add(f); // Its body may be down there before the host has counted it.
            }
            foreach(var f in homeless)
            {
                One one=null;
                if(f.Out>=DeckFish.Fresh || !nets.Bag) // The next bag gives the fish that still lie there new slots.
                {
                    int near=-1;float best=.25f; // The nearest body of its size without a slot, and how far off it is, squared.
                    for(int i=0;i<old.Length;i++)
                        if(old[i]!=null && !old[i].Down && old[i].Kind==f.Kind && old[i].Mark.Scale==f.Mark.Scale && F.DistanceSquared(old[i].Goal,f.At)<best){near=i;best=F.DistanceSquared(old[i].Goal,f.At);}
                    if(near>=0){one=old[near];old[near]=null;}
                    else one=Lie(f);             // It was there before this screen came, or a pole swung it aboard.
                }
                else
                {
                    one=Leave(f.Kind,f.Mark,nets,0);
                    for(int n=0;n<nets.Mates;n++)
                    {
                        var mate=Leave(f.Kind,f.Mark,nets,n+1);mate.Lead=one;
                        float a=2*MathF.PI*Any(mate.Seed,1),r=.12f+.75f*Any(mate.Seed,2)*Any(mate.Seed,18)+.15f*Any(mate.Seed,19);mate.Off=new F(MathF.Cos(a),MathF.Sin(a))*r;
                    }
                }
                Take(one,f);
            }
            foreach(var one in old)if(one!=null)one.Down=true; // It is gone, and here it may still be on its way.
            foreach(var f in fish)
            {
                if(f.Lead==null)continue;
                f.Mark=f.Lead.Mark;              // As fresh as that one is now.
                if(f.Lead.Down && !f.Down){f.Down=true;f.Still=0;}
                F goal=f.Lead.Goal+f.Off;
                // Near the hatch they lie on its after side, or they would all be in it before their fish is.
                if(!f.Down && goal.Y>HeronTrawl.HatchAft-.1f && f.Lead.Goal.Y<HeronTrawl.HatchAft)goal.Y=HeronTrawl.HatchAft-.1f;
                Aim(f,goal);
            }
            void Take(One one,in DeckFish f)
            {
                slots[f.Slot]=one;one.Slot=f.Slot;one.Mark=f.Mark;one.Out=f.Out;
                if(one.Kind!=f.Kind)Size(one,f.Kind);
                if(f.Fall>0 && !one.Down){one.Down=true;one.Still=0;}
                Aim(one,f.At);
            }
        }
        static void Aim(One f,F goal)
        {
            if(f.Asleep && F.DistanceSquared(goal,f.Goal)<.0004f)return; // It sleeps on until the host has moved it two centimetres.
            if(f.Asleep)f.Still=0;
            f.Goal=goal;
        }
        static void Size(One f,StockKind kind)
        {
            f.Kind=kind;
            float size=f.Mark.Scale,l=DeckPile.Long(kind)*size;
            f.Radius=DeckPile.Thick(kind)*size*1.15f;f.Gap=(l-2.2f*f.Radius)/(dots-1)*.95f;
        }
        One New(StockKind kind,FishMark mark)
        {
            var f=new One{Mark=mark,Seed=seeds++};Size(f,kind);fish.Add(f);return f;
        }
        // A fish that lies still on deck from the start.
        One Lie(in DeckFish d)
        {
            var f=New(d.Kind,d.Mark);
            f.Age=99;f.Goal=d.At;f.Landed=true;f.Cheek=Any(f.Seed,3)<.5f?-V.UnitY:V.UnitY;
            for(int i=0;i<dots;i++)f.P[i]=f.O[i]=new V(d.At.X,f.Radius,d.At.Y)+new V(MathF.Sin(d.Yaw),0,MathF.Cos(d.Yaw))*(f.Gap*(i-(dots-1)/2f));
            return f;
        }
        // A fish that leaves the bag now. n: how many left with it, so that they come out one behind the other.
        One Leave(StockKind kind,FishMark mark,HeronNets nets,int n)
        {
            var f=New(kind,mark);
            int s=f.Seed;
            nets.Surface(.04f+.075f*n+.05f*Any(s,4),2*MathF.PI*Any(s,5),0,out V at,out V down,out V around,out V away);
            at-=away*(nets.Thick(0)*(.25f+.75f*MathF.Sqrt(Any(s,6)))); // Anywhere across the mouth.
            V way=V.Normalize(down*(Any(s,7)<.5f?1:-1)+around*(1.1f*(Any(s,8)-.5f))+away*(.8f*(Any(s,9)-.5f))); // Head or tail first, and not quite straight.
            V speed=down*(.8f+.9f*Any(s,10))+away*(.9f*(Any(s,11)-.35f))+around*(.8f*(Any(s,12)-.5f)),tumble=V.Cross(way,around)*(2.5f*(Any(s,13)-.5f)); // tumble: how fast nose and tail go past each other.
            for(int i=0;i<dots;i++)
            {
                float u=i-(dots-1)/2f;
                f.P[i]=at+way*(f.Gap*u);f.O[i]=f.P[i]-(speed+tumble*u)*h;
            }
            f.Spin=14*(Any(s,14)-.5f);f.Cheek=away;f.Inside=true;
            return f;
        }

        // ---- One step of h seconds. ----
        readonly List<(int A,int B)> pairs=new List<(int,int)>(); // Balls that may touch in this step: the number of the fish times dots, plus that of the ball.
        readonly int[] cells=new int[4096];      // The last ball in each cell of a grid, or -1. Cells far apart may share a place, and the distance sorts that out.
        int[] next=new int[64];                  // For each ball the one before it in the same cell.
        void Move(HeronWatch w,HeronNets nets)
        {
            const float deg=.017453293f;
            V down=new V(-G*MathF.Sin(w.Roll*deg),-G,G*MathF.Sin(w.Pitch*deg));
            foreach(var f in fish)
            {
                f.Age+=h;
                if(f.Asleep && !f.Down)continue;
                V mid=(f.P[1]+f.P[2])/2;
                F gap=f.Goal-new F(mid.X,mid.Z);
                if(f.Down)                       // To the nearest place over the hatch.
                    gap=new F(Math.Clamp(mid.X,-HeronTrawl.HatchHalf+.2f,HeronTrawl.HatchHalf-.2f)-mid.X,Math.Clamp(mid.Z,HeronTrawl.HatchAft+.25f,HeronTrawl.HatchFore-.25f)-mid.Z);
                // In the air it only drifts toward its place. On deck it slides there, and the heap it lies in may stop it short.
                float far=gap.Length();
                f.Keen=f.Down || f.Lead==null && far>.3f;
                float much=f.Landed?(f.Keen?.16f:f.Lead==null?.1f:.05f):f.Keen?.04f:.02f,most=f.Down || f.Keen?2.4f:f.Lead==null?2.2f:1.1f;
                F pull=far>.01f?gap*(MathF.Min(most,far*(f.Landed?5:2.2f))/far):F.Zero; // The pace it should have.
                for(int i=0;i<dots;i++)
                {
                    V v=(f.P[i]-f.O[i])/h;
                    v+=(f.Landed?new V(0,down.Y,0):down)*h; // The sloping deck moves the counted fish, and they take the rest along.
                    v.X+=(pull.X-v.X)*much*(far>.03f || f.Landed?1:0);v.Z+=(pull.Y-v.Z)*much*(far>.03f || f.Landed?1:0);
                    float speed=v.Length();if(speed>6)v*=6/speed;
                    f.O[i]=f.P[i];f.P[i]+=v*h;
                }
                Flap(f);
            }
            Near();
            for(int k=0;k<4;k++)
            {
                foreach(var f in fish)if(!f.Asleep || f.Down)Hold(f);
                foreach(var (a,b) in pairs)Touch(fish[a/dots],a%dots,fish[b/dots],b%dots);
                foreach(var f in fish)if(!f.Asleep || f.Down)Ground(f,k==0);
                Blades(w);
                foreach(var f in fish)if(f.Inside)Net(f,nets);
            }
            foreach(var f in fish)
            {
                if(f.Asleep && !f.Down)continue;
                float moved=0;
                for(int i=0;i<dots;i++)moved=MathF.Max(moved,(f.P[i]-f.O[i]).LengthSquared());
                f.Still=f.Down?f.Still+h*(f.Landed?30:0):moved<6e-7f && f.Landed && f.Flap<0?f.Still+h:0; // Slower than 8 cm a second. One on its way to the hatch gets three seconds.
                // Its cheek turns with it. Lying down, it rolls onto one of its flat sides.
                V way=V.Normalize(f.P[dots-1]-f.P[0]);
                V cheek=f.Cheek+V.Cross(way,f.Cheek)*(f.Spin*h);
                if(f.Landed){f.Spin*=.9f;if(f.Flap<0)cheek+=(f.Cheek.Y<0?-V.UnitY:V.UnitY)*(7*h);}
                cheek-=way*V.Dot(cheek,way);
                if(cheek.LengthSquared()>1e-4f)f.Cheek=V.Normalize(cheek);
            }
        }
        // It springs off the deck in short bursts, less and less often and hard.
        void Flap(One f)
        {
            if(f.Flap>=0){f.Flap+=h;if(f.Flap>.45f)f.Flap=-1;return;}
            float left=1-f.Age/Lively;           // Its strength, 1 to 0.
            if(!f.Landed || f.Down || left<=0)return;
            int n=f.Seed*977+(int)(f.Age/h);
            if(Any(n,20)>h*(.25f+1.5f*left))return;
            f.Flap=0;f.Hard=(.35f+.65f*Any(n,21))*MathF.Sqrt(left);
            float up=1.5f*f.Hard,turn=1.6f*f.Hard*(Any(n,22)-.5f); // How fast its ends leave the deck, and how fast it swings round, metres a second.
            V way=V.Normalize(f.P[dots-1]-f.P[0]),aside=V.Normalize(V.Cross(V.UnitY,way)+V.UnitX*1e-4f);
            for(int i=0;i<dots;i++)
            {
                bool end=i==0 || i==dots-1;
                f.O[i]-=(V.UnitY*(end?up:up*.55f)+aside*(turn*(i-1.5f)))*h;
            }
            f.Spin=(Any(n,23)-.5f)*16*f.Hard;
        }
        // Finds the balls that are close to each other.
        void Near()
        {
            pairs.Clear();Array.Fill(cells,-1);
            if(next.Length<fish.Count*dots)next=new int[fish.Count*dots*2];
            float cell=.05f;                     // Edge of a cell, as large as the largest ball with a little room.
            foreach(var f in fish)cell=MathF.Max(cell,2*f.Radius+.012f);
            static int Key(int x,int y,int z)=>(x*73856093^y*19349663^z*83492791)&4095;
            for(int i=0;i<fish.Count;i++)
            {
                var f=fish[i];
                if(f.Down && f.P[1].Y<0)continue;
                for(int k=0;k<dots;k++)
                {
                    V p=f.P[k]/cell;
                    int x=(int)MathF.Floor(p.X),y=(int)MathF.Floor(p.Y),z=(int)MathF.Floor(p.Z),me=i*dots+k;
                    for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)for(int c=-1;c<=1;c++)
                        for(int o=cells[Key(x+a,y+b,z+c)];o>=0;o=next[o])
                        {
                            var g=fish[o/dots];
                            if(g==f || f.Asleep && g.Asleep)continue;
                            float room=f.Radius+g.Radius+.01f;
                            if((f.P[k]-g.P[o%dots]).LengthSquared()<room*room)pairs.Add((o,me));
                        }
                    int key=Key(x,y,z);
                    next[me]=cells[key];cells[key]=me;
                }
            }
        }
        // Its balls stay the same distance apart, and it bends only so far.
        static void Hold(One f)
        {
            for(int i=1;i<dots;i++)Keep(ref f.P[i-1],ref f.P[i],f.Gap,1);
            Limp(ref f.P[0],ref f.P[2],f.Gap*2);Limp(ref f.P[1],ref f.P[3],f.Gap*2);Limp(ref f.P[0],ref f.P[3],f.Gap*3);
            // straight: their distance in a straight fish. It straightens softly, and hard once it is bent by a lot.
            void Limp(ref V a,ref V b,float straight)=>Keep(ref a,ref b,straight,(b-a).LengthSquared()<straight*straight*.94f?.8f:.3f);
            void Keep(ref V a,ref V b,float much,float how)
            {
                V d=b-a;float l=MathF.Max(1e-4f,d.Length());
                d*=.5f*how*(1-much/l);a+=d;b-=d;
            }
        }
        // Two balls push each other apart, and wet skin rubs a little.
        static void Touch(One f,int i,One g,int k)
        {
            V d=g.P[k]-f.P[i];
            float room=f.Radius+g.Radius,l2=d.LengthSquared();
            if(l2>=room*room)return;
            float l=MathF.Sqrt(l2);
            d=l<1e-4f?V.UnitY:d/l;
            float deep=(room-l)*.8f,mine=f.Asleep?0:g.Asleep?1:.5f,theirs=g.Asleep?0:f.Asleep?1:.5f; // One that sleeps does not give way.
            if(f.Keen!=g.Keen && !f.Asleep && !g.Asleep){mine=f.Keen?.12f:.88f;theirs=1-mine;}
            f.P[i]-=d*(deep*mine);g.P[k]+=d*(deep*theirs);
            if(f.Landed!=g.Landed && d.Y*(f.Landed?1:-1)>.3f)f.Landed=g.Landed=true;
            V slip=(g.P[k]-g.O[k])-(f.P[i]-f.O[i]);slip-=d*V.Dot(slip,d);
            float s=slip.Length();
            if(s<1e-6f || f.Keen || g.Keen)return;
            slip*=MathF.Min(1,.35f*deep/s);
            f.P[i]+=slip*mine;g.P[k]-=slip*theirs;
            // A hard bump wakes the one below.
            if((f.Asleep || g.Asleep) && s>.006f){f.Still=MathF.Min(f.Still,.3f);g.Still=MathF.Min(g.Still,.3f);}
        }
        // It leaves the bag through the mouth only.
        static void Net(One f,HeronNets nets)
        {
            f.Inside=false;
            if(nets.Bag && f.Age<1.5f)for(int i=0;i<dots;i++)f.Inside|=nets.Within(ref f.P[i],f.Radius);
        }
        // The deck, its bulwarks and what stands on it.
        void Ground(One f,bool first)
        {
            for(int i=0;i<dots;i++)
            {
                ref V p=ref f.P[i];
                var at=new F(p.X,p.Z);
                bool hole=MathF.Abs(at.X)<HeronTrawl.HatchHalf && at.Y>HeronTrawl.HatchAft && at.Y<HeronTrawl.HatchFore;
                if(f.Down && (hole || p.Y<-.02f))
                {
                    if(p.Y<f.Radius){p.X=Math.Clamp(p.X,-HeronTrawl.HatchHalf+.03f,HeronTrawl.HatchHalf-.03f);p.Z=Math.Clamp(p.Z,HeronTrawl.HatchAft+.03f,HeronTrawl.HatchFore-.03f);}
                    continue;
                }
                if(p.Y<1){HeronTrawl.Block(ref at);p.X=at.X;p.Z=at.Y;}
                if(p.Y>=f.Radius)continue;
                float hit=(f.O[i].Y-p.Y)/h;      // How fast it came down, metres a second.
                if(first && hit>1.6f && !f.Landed && Spray.Count<90)
                    for(int n=0;n<3;n++)
                    {
                        int s=f.Seed*13+i*7+n;float a=2*MathF.PI*Any(s,30),out_=.4f+1.1f*Any(s,31);
                        Spray.Add((new V(p.X,.02f,p.Z),new V(MathF.Cos(a)*out_,.7f+1.4f*Any(s,32),MathF.Sin(a)*out_)));
                    }
                V was=f.O[i],move=p-was;
                p.Y=f.Radius;f.Landed=true;
                if(first && hit>.9f)f.O[i].Y=p.Y-hit*.22f*h; // It bounces a little.
                // The wet deck lets it slide, and holds it in the end.
                float slide=MathF.Sqrt(move.X*move.X+move.Z*move.Z),grip=slide<1e-7f?0:MathF.Min(1,(.0006f+.05f*slide)/slide);
                p.X-=move.X*grip;p.Z-=move.Z*grip;
            }
        }
        // The pushers that are down shove the whole heap.
        void Blades(HeronWatch w)
        {
            foreach(var b in w.Trawl.Pushers)
            {
                if(b.Seat<0 || !b.Down)continue;
                var man=w.Crew[b.Seat];
                var ahead=new F(MathF.Sin(b.Yaw),MathF.Cos(b.Yaw));
                F middle=new F(man.Pos.X,man.Pos.Z)+ahead*HeronTrawl.Arm,along=new F(ahead.Y,-ahead.X);
                foreach(var f in fish)
                {
                    if(F.Dot((f.Lead??f).Goal-middle,ahead)<-.1f)continue; // The host's blade has slid over that one, so this one does too.
                    for(int i=0;i<dots;i++)
                    {
                        F d=new F(f.P[i].X,f.P[i].Z)-middle;
                        float side=F.Dot(d,along),far=F.Dot(d,ahead),room=f.Radius+.03f;
                        if(MathF.Abs(side)>Minnow.Spill.Blade.Half+.02f || far<-.16f || far>room || f.P[i].Y>.3f || f.Down)continue;
                        f.P[i].X+=ahead.X*(room-far)*.6f;f.P[i].Z+=ahead.Y*(room-far)*.6f;
                        f.Still=0;
                    }
                }
            }
        }

        // ---- What is drawn. ----
        void Show(HeronNets nets,float dt)
        {
            Shown.Clear();
            // In the bag they lie along the netting in a few layers, all ways round. The lowest go first, and the others sink after them.
            float settle=1-MathF.Exp(-14*dt),tremble=nets.Tied?.25f:1; // tremble: how much they stir.
            float size=DeckPile.Long(nets.Kind);
            for(int i=0;i<packed.Count;i++)
            {
                var (up,seed)=packed[i];
                up+=((i+.5f)/packed.Count-up)*settle;packed[i]=(up,seed);
                float u=(MathF.Acos(1-2*Math.Clamp(up,.001f,.999f))/MathF.PI*.5f+up*.5f),d=.05f+(nets.Deep-.07f)*u,a=seed*2.399963f+.25f*Any(seed,1); // u: its height, with fewer fish at the narrow ends. a: where round the bag.
                float thick=DeckPile.Thick(nets.Kind),inset=thick*1.05f+.006f+(seed%3==0?thick*1.3f:0);
                float lean=MathF.PI*Any(seed,2)+.05f*tremble*MathF.Sin(clock*(3+5*Any(seed,3))+seed); // Which way its nose points on the netting.
                inset=MathF.Min(inset,nets.Thick(d)*.8f);
                nets.Surface(d,a,-inset,out V at,out V down,out V around,out V away);
                float steep=Math.Clamp((nets.Thick(d+.03f)-nets.Thick(d-.03f))/.06f,-2,2); // They lie along the slope of the bag.
                V flat=down;down=V.Normalize(down-away*steep);away=V.Normalize(away+flat*steep);
                V nose=down*MathF.Cos(lean)+around*MathF.Sin(lean);
                float curve=MathF.Sin(lean)*MathF.Sin(lean)*size/(8*MathF.Max(.16f,nets.Thick(d)))*.9f; // It follows the round bag.
                bool flip=Any(seed,4)<.5f;       // Its other cheek is outside.
                Shown.Add(new Body{Kind=nets.Kind,Mark=new FishMark(12+(int)(38*Any(seed,5)),100),At=at,Turn=Look(nose,flip?-away:away),Bend=(flip?-curve:curve)+.03f*tremble*MathF.Sin(clock*9+seed)});
            }
            foreach(var f in fish)
            {
                float on=f.Asleep && !f.Down?0:spare/h; // Share of a step that the picture is ahead.
                V tail=f.P[0]+(f.P[0]-f.O[0])*on,back=f.P[1]+(f.P[1]-f.O[1])*on,front=f.P[2]+(f.P[2]-f.O[2])*on,nose=f.P[3]+(f.P[3]-f.O[3])*on;
                V way=V.Normalize(nose-tail),out_=(back+front)*.5f-(nose+tail)*.5f; // out_: how far its middle stands out of line.
                float bend=V.Dot(out_,f.Cheek)*2/DeckPile.Long(f.Kind)/f.Mark.Scale;
                if(f.Flap>=0)bend+=.17f*f.Hard*MathF.Sin(f.Flap*2*MathF.PI*6.7f)*MathF.Sin(MathF.PI*f.Flap/.45f);
                else if(!f.Landed)bend+=.1f*Any(f.Seed,16)*MathF.Sin(f.Age*24+f.Seed);
                else bend+=.05f*(Any(f.Seed,17)-.5f); // None lies quite straight.
                Shown.Add(new Body{Kind=f.Kind,Mark=f.Mark,At=(tail+nose)*.25f+(back+front)*.25f,Turn=Look(way,f.Cheek),Bend=Math.Clamp(bend,-.2f,.2f)});
            }
        }
        public int Packed=>packed.Count;         // How many of Shown are still in the bag. They come first.
        /// <summary>Bends one corner of a fish model like its Body. at, normal: of that corner, with the nose toward +Z and the cheek toward +Y. length: of the model, metres. bend: see Body.</summary>
        public static void Curl(ref V at,ref V normal,float length,float bend)
        {
            float z=at.Z/(length/2),high=bend*length,turn=MathF.Atan(-4*bend*z),cos=MathF.Cos(turn),sin=MathF.Sin(turn); // z: -1 at the tail, 1 at the nose. high: how far the middle stands out. turn: of the back at this place.
            at=new V(at.X,high*(.5f-z*z)+at.Y*cos,at.Z*(1-2.4f*bend*bend)-at.Y*sin);
            normal=new V(normal.X,normal.Y*cos+normal.Z*sin,normal.Z*cos-normal.Y*sin);
        }
        // The turn of a model with its nose toward way and its upper cheek toward cheek.
        static Q Look(V way,V cheek)
        {
            way=V.Normalize(way);
            V x=V.Normalize(V.Cross(cheek,way)),y=V.Cross(way,x);
            return Q.CreateFromRotationMatrix(new System.Numerics.Matrix4x4(x.X,x.Y,x.Z,0,y.X,y.Y,y.Z,0,way.X,way.Y,way.Z,0,0,0,0,1));
        }
    }
}
