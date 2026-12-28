using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;

namespace Minnow.Heron
{
    // Free: it hangs on the rail. Down: the hook dances on the water. Bite: a fish has it. Fly: a fish swings aboard.
    // Up: the pole is up, look down to lower the hook again.
    public enum PolePhase : byte { Free, Down, Bite, Fly, Up }

    /// <summary>
    /// Pole-and-line fishing for skipjack from the Blue Heron in Noio Bay. The crew catches small live bait with the ring net, keeps it
    /// alive in the tank, throws it to a school that birds have shown them, and swings the fish aboard one by one. The fish drop on the
    /// deck and go down the hatch like the trawl's. HeronShip owns this and HeronTrawl owns the fish on deck.
    /// Positions are model metres, as in HeronDeck. A tick is 1/50 second. Every number marked trial is a guess to be tuned by playing.
    /// Guide and sources: Docs/Poles.md.
    /// </summary>
    public sealed class PoleRig
    {
        // Skipjack and the small anchovy the crew uses as bait, among the schools. Skipjack has the same number as in the books. The bait
        // is never sold, so it has none there. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Skipjack=(StockKind)12,Nehu=(StockKind)30;
        public const int Tank=24;             // Scoops of live bait the tank holds, two full hauls of the ring net. Trial.
        public const int DryTicks=3000;       // Without moving water for this long, 60 seconds, half the bait dies. As in the live crab tank.
        public const int ThrowTicks=40;       // Fewest ticks between two scoops. Trial.
        public const float Scoop=.3f;         // What one scoop adds to the frenzy. Trial.
        public const float Fade=.0008f;       // What the frenzy loses each tick, so it dies down in 25 seconds. Trial.
        public const float Reach=28;          // A school this close to the middle of the boat takes the bait, metres. Trial.
        public const float Calm=3;            // Fastest boat that keeps a school, knots. The winch has the same limit.
        public const int Hunger=3500;         // Ticks a school goes on biting, 70 seconds. Each differs by up to a quarter. Trial.
        public const int Away=9000;           // Ticks a school stays down after that, 3 minutes. Trial.
        const float bite=.006f;               // Chance of a bite in one tick at full frenzy with the spray on. Trial.
        const float dry=.5f;                  // Share of the bites that is left without the spray, when the fish see the boat. Trial.
        public const int BiteTicks=45;        // A fish not swung aboard within this many ticks shakes off the barbless hook. Trial.
        public const int FlyTicks=28;         // Time in the air. Trial.
        public const int UpTicks=20;          // Least time before the hook can go down again. Trial.
        public const float Swing=12;          // Degrees the view must jump up to swing a fish aboard. Trial.
        public const float SwingPace=.8f;     // Slower than this many degrees a tick is looking around. The same as with squid.
        public const float Lower=15;          // Degrees below level a player must look to put the hook on the water.
        const float step=.9f;                 // Walking this far from the rail hangs the pole up, metres.
        const float body=.42f;                // A flying fish hits whoever stands this close to its path, metres. Trial.
        // Where to stand with each pole, along the starboard rail, and where to stand at the bait tank in the port quarter.
        public static readonly F[] Rail={new F(2.6f,3.5f),new F(2.6f,4.4f),new F(2.6f,5.3f),new F(2.6f,8.5f),new F(2.6f,9.4f)};
        public static readonly F Well=new F(-2.6f,2.9f);

        public sealed class Pole
        {
            public int Seat=-1;               // Crew slot of whoever holds it, -1 on the rail.
            public PolePhase Phase;
            public int Timer;                 // Bite, Fly and Up: ticks left.
            public byte Landed,Lost;          // Fish swung aboard and fish that got off. They only go up, so guests hear each one.
            internal float pitch,rise;        // Where the player looked last tick, and degrees of the swing so far.
            internal int school,sample;       // The fish in the air: its school and its place there.
        }
        public readonly Pole[] Poles={new Pole(),new Pole(),new Pole(),new Pole(),new Pole()};
        public int Bait {get;private set;}    // Live scoops in the tank.
        public int Dry {get;private set;}     // Ticks without moving water. Runs back down while it flows.
        public bool Spray {get;private set;}  // The spray along the rail is switched on. It needs the deck power.
        public float Frenzy {get;private set;}// How wildly the school feeds, 0 to 1.
        public int School {get;private set;}  // Index of the school in reach, 0 when there is none. Host only, guests get 0 or 1.
        public byte Throws {get;private set;} // Scoops thrown, for the splash.
        public byte Hits {get;private set;}   // People hit by a fish, for the sound.
        int thrown=-ThrowTicks;               // Plant tick of the last scoop.
        int[] eaten=new int[0],down=new int[0]; // By school: ticks it has fed, and the plant tick at which it comes up again.

        // The poles come aboard in Noio Bay only.
        public static bool Here=>Region.Now.Id==RegionId.NoioBay;
        internal int Flying=>Array.FindAll(Poles,p=>p.Phase==PolePhase.Fly).Length; // Fish in the air.
        public int Held(int seat)=>Array.FindIndex(Poles,p=>p.Seat==seat); // Pole of a crew slot, -1 for none.
        static bool Near(V p,F spot,float d)=>HeronDeck.Range(p,spot.X,spot.Y)<=d*d;
        // What a press would do for a crew slot. Runs on every screen, so it only reads what the packet carries. alternate: R instead of E.
        public Job Context(HeronWatch w,int seat,bool alternate)
        {
            var h=w.Crew[seat];
            if(h.Box || w.Trawl.Holds(seat))return Job.None;
            if(Held(seat)>=0)return alternate?Job.None:Job.HangPole;
            if(Near(h.Pos,Well,.7f))return alternate?(Spray?Job.StopSpray:Job.Spray):Bait>0?Job.Chum:Job.None;
            return !alternate && Free(h.Pos)>=0?Job.TakePole:Job.None;
        }
        int Free(V at)=>Array.FindIndex(Rail,r=>Near(at,r,.45f)) is var n && n>=0 && Poles[n].Phase==PolePhase.Free?n:-1; // Pole in reach that hangs on the rail, its last fish landed.

        // ---- Host only from here to the packet. ----
        internal bool Use(HeronWatch w,int seat,Job job)
        {
            switch(job)
            {
                case Job.TakePole:
                    var p=Poles[Free(w.Crew[seat].Pos)];
                    p.Seat=seat;p.Phase=PolePhase.Up;p.Timer=UpTicks;p.pitch=w.Crew[seat].Pitch;p.rise=0;
                    return true;
                case Job.HangPole:Hang(Held(seat));return true;
                case Job.Spray:case Job.StopSpray:Spray=job==Job.Spray;return true;
                case Job.Chum:
                    if(w.Tick-thrown<ThrowTicks)return false;
                    thrown=w.Tick;Bait--;Throws++;
                    if(School>0)Frenzy=MathF.Min(1,Frenzy+Scoop); // Otherwise nobody is there to eat it.
                    return true;
            }
            return false;
        }
        // Hangs a pole back on the rail. A fish on the hook gets off. One in the air still lands. n: -1 for none.
        void Hang(int n)
        {
            if(n<0)return;
            var p=Poles[n];p.Seat=-1;
            if(p.Phase==PolePhase.Bite)p.Lost++;
            if(p.Phase!=PolePhase.Fly)p.Phase=PolePhase.Free;
        }
        internal void PutBack(int seat)=>Hang(Held(seat));
        // More fish of this school may still land: they are in reach, or one of them is in the air. Its last box waits for them.
        internal bool Expects(int school)=>school==School || Array.Exists(Poles,p=>p.Phase==PolePhase.Fly && p.school==school);
        /// <summary>Live bait from the ring net. Returns nothing: what does not fit was let go before the haul.</summary>
        internal void Fill(int scoops)=>Bait=Math.Min(Tank,Bait+scoops);
        /// <summary>The school in reach stays hungry and wild. For the lesson, where one player cannot throw bait and hold a pole.</summary>
        internal void Tease()
        {
            if(School==0)return;
            Frenzy=MathF.Max(Frenzy,.7f);eaten[School]=0;
        }

        /// <summary>
        /// One tick on deck. room: how many more fish of a school the hold takes. land: puts a fish on deck, given its school, its place
        /// there, where it drops, its speed and the way it lies.
        /// </summary>
        internal void Step(HeronWatch w,Population day,Frame hull,Func<int,int> room,Action<int,int,F,F,float> land)
        {
            Dry=Math.Clamp(Dry+(w.Power?-1:1),0,DryTicks);
            if(Dry==DryTicks){Bait/=2;Dry=0;w.Revision++;}
            StepSchool(w,day,hull);
            for(int n=0;n<Poles.Length;n++)
            {
                var p=Poles[n];
                if(p.Seat>=0)
                {
                    var h=w.Crew[p.Seat];
                    if(!h.Active || h.Lower || h.Stun>0 || !Near(h.Pos,Rail[n],step)){Hang(n);w.Revision++;}
                }
                StepPole(n,w,day,room,land);
            }
        }
        void StepSchool(HeronWatch w,Population day,Frame hull)
        {
            if(day==null){School=0;Frenzy=0;return;}
            if(eaten.Length!=day.Groups.Length){eaten=new int[day.Groups.Length];down=new int[day.Groups.Length];}
            int near=0;float best=Reach;      // Closest school that takes bait, and how far off it is.
            for(int i=1;i<day.Groups.Length;i++)
            {
                var s=day.Groups[i];
                if(s.Species!=Skipjack)continue;
                if(w.Tick<down[i]){s.Alarm=1;continue;} // Deep down, so no birds feed over it either.
                float d=Inlet.Range(s.Center,hull.Origin);
                if(d<best && s.Available>0){best=d;near=i;}
            }
            if(MathF.Abs(w.Knots)>Calm || w.NetPhase!=0)near=0; // A moving boat leaves them behind, and the net would be in the way.
            if(near!=School){School=near;Frenzy=0;w.Revision++;}
            Frenzy=MathF.Max(0,Frenzy-Fade);
            if(near==0 || Frenzy==0 || ++eaten[near]<Hunger*(.75f+(unchecked((uint)(day.Seed*31+near)*2654435761u)>>24)/512f))return;
            eaten[near]=0;down[near]=w.Tick+Away;School=0;Frenzy=0;w.Revision++; // As suddenly as it began.
        }
        void StepPole(int n,HeronWatch w,Population day,Func<int,int> room,Action<int,int,F,F,float> land)
        {
            var p=Poles[n];
            if(p.Timer>0)p.Timer--;
            if(p.Phase==PolePhase.Fly && p.Timer==0)
            {
                Land(n,w,land);p.Phase=p.Seat<0?PolePhase.Free:PolePhase.Up;p.Timer=UpTicks;w.Revision++;
            }
            if(p.Seat<0)return;
            bool fits=School>0 && room(School)>Flying; // Fish in the air have their place already.
            float look=w.Crew[p.Seat].Pitch,up=p.pitch-look; // Positive pitch looks down. up: degrees the view rose this tick.
            p.pitch=look;p.rise=MathF.Max(0,p.rise+up-SwingPace);
            bool swung=p.rise>=Swing;
            if(swung)p.rise=0;
            switch(p.Phase)
            {
                case PolePhase.Up:
                    if(p.Timer==0 && look>=Lower)p.Phase=PolePhase.Down;
                    break;
                case PolePhase.Down:
                    if(swung){p.Phase=PolePhase.Up;p.Timer=UpTicks;} // Nothing on the hook.
                    else if(fits && Chance(day,n)<bite*Frenzy*(Spray && w.Power?1:dry))
                    {
                        p.Phase=PolePhase.Bite;p.Timer=BiteTicks;p.rise=0;w.Revision++;
                    }
                    break;
                case PolePhase.Bite:
                    if(swung && fits)
                    {
                        long op=day.NextRodOperation();
                        uint got=day.Reserve(op,School,day.Tick,uint.MaxValue,1); // One bit: the fish on this hook.
                        if(got!=0)
                        {
                            day.Close(op,true);
                            p.school=School;p.sample=0;while((got&1u<<p.sample)==0)p.sample++;
                            p.Phase=PolePhase.Fly;p.Timer=FlyTicks;p.Landed++;w.Revision++;
                            break;
                        }
                    }
                    if(p.Timer==0 || School==0){p.Lost++;p.Phase=PolePhase.Up;p.Timer=UpTicks;w.Revision++;}
                    break;
            }
        }
        // The fish of pole n comes down behind whoever swung it, in the middle of the deck. Anyone upright in its way goes down too.
        void Land(int n,HeronWatch w,Action<int,int,F,F,float> land)
        {
            var p=Poles[n];var rail=Rail[n];
            var (at,lies)=Drop(n,p.Landed);
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                if(i==p.Seat || !h.Active || h.Lower || h.Duck || h.Stun>0 || MathF.Abs(h.Pos.Z-rail.Y)>body || h.Pos.X<at.X-body || h.Pos.X>rail.X-.5f)continue;
                h.Stun=1.4f;Hits++;           // The same as a sliding crate.
            }
            land(p.school,p.sample,at,new F(-1.2f,.5f*Mix(p.sample,n)-.25f),lies);
        }
        /// <summary>Where a fish drops on deck and the way it lies, radians. n: its pole. landed: how many that pole has landed, with this one.</summary>
        public static (F At,float Yaw) Drop(int n,int landed)=>(new F(1.7f*Mix(n+3,landed)-.85f,Rail[n].Y),6.28f*Mix(n+11,landed));
        static float Mix(int a,int b)=>FishMark.Roll(a,b)/(float)FishMark.Steps; // 0 to 1, always the same for the same two numbers.
        // Repeatable 0 to 1 value for this tick. n: the pole.
        static float Chance(Population day,int n)
        {
            uint x=unchecked((uint)(day.Seed*73856093^n*19349663^day.Tick*2654435));
            x^=x>>15;x*=0x2c1b3c6d;x^=x>>12;x*=0x297a2d39;x^=x>>15;
            return (x&0xffffff)/16777216f;
        }

        // ---- Packet: 6 bytes, and 4 for each pole. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)Bait);w.Write((byte)(Dry/25));w.Write((byte)((Spray?1:0)|(School>0?2:0)));
            w.Write((byte)MathF.Ceiling(Frenzy*255));w.Write(Throws);w.Write(Hits);
            foreach(var p in Poles){w.Write((byte)((p.Seat+1)|(byte)p.Phase<<4));w.Write((byte)p.Timer);w.Write(p.Landed);w.Write(p.Lost);}
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal static PoleRig Read(BinaryReader r)
        {
            var rig=new PoleRig{Bait=r.ReadByte(),Dry=r.ReadByte()*25};
            int flags=r.ReadByte();rig.Spray=(flags&1)!=0;rig.School=flags>>1;
            rig.Frenzy=r.ReadByte()/255f;rig.Throws=r.ReadByte();rig.Hits=r.ReadByte();
            foreach(var p in rig.Poles)
            {
                int head=r.ReadByte();p.Seat=(head&15)-1;p.Phase=(PolePhase)(head>>4);
                p.Timer=r.ReadByte();p.Landed=r.ReadByte();p.Lost=r.ReadByte();
                if(p.Seat>5 || p.Phase>PolePhase.Up)throw new InvalidDataException();
            }
            if(rig.Bait>Tank || flags>3)throw new InvalidDataException();
            return rig;
        }

        // ---- Words. ----
        /// <summary>The text for a crew slot at a pole or at the tank, or null when neither is in reach.</summary>
        public string Hint(HeronWatch w,int seat)
        {
            int n=Held(seat);
            if(n>=0)return Poles[n].Phase switch
            {
                PolePhase.Bite=>"Fish on   Flick the mouse up",
                PolePhase.Up=>"Look down at the water     E  Hang up the pole",
                PolePhase.Down=>School==0 || Frenzy==0?"Wait for bait in the water     E  Hang up the pole":"Wait for a bite     E  Hang up the pole",
                _=>""
            };
            string spray=Spray?"R  Spray off":"R  Spray on";
            return Context(w,seat,true)!=Job.None?(Bait>0?$"E  Throw bait   /   {Bait} scoops left     ":"No bait   Net some in the lagoon     ")+spray:
                Context(w,seat,false)==Job.TakePole?"E  Take a pole":null;
        }
        /// <summary>One line for the readout: what the school or the tank needs now.</summary>
        public string Line(HeronWatch w)=>Dry>250 && !w.Power?$"No water in the tank   Half the bait dies in {(DryTicks-Dry)/50} s":
            School==0?$"Bait {Bait}/{Tank}   "+(Bait==0?"Net some in the lagoon":"Look for diving birds"):
            Frenzy==0?"Skipjack here   Throw bait":Frenzy<.35f?"They lose interest   Throw bait":
            Spray && w.Power?"They bite   Bait "+Bait:"They bite   Turn on the spray";
    }
}
