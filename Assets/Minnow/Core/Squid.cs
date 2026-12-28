using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Open water where squid come up at night. Public habitat, like the herring grounds.
    // shortcut: all of them lie in Gull Inlet, give each ground a region before squid opens anywhere else
    public readonly struct SquidGround
    {
        // Same number as MarketFish.Squid. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Kind=(StockKind)8;
        public readonly string Name; // Shown on the job chart and the squid readout.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Tens of squid on it each new night, at most 32. Trial value.
        SquidGround(string name,float x,float z,int stock){Name=name;Point=new V(x,0,z);Stock=stock;}
        public const float Width=12; // Metres the school may wander from the middle.
        public const float Radius=9; // Size of the school, metres.
        public const float Light=45; // The lamps draw a school from this far off, metres.
        public static readonly SquidGround[] All={ // 21 to 30 m of water for 40 m around.
            new SquidGround("Lamp edge",35,90,28),
            new SquidGround("East deep",200,-90,32),
            new SquidGround("South deep",95,-285,32),
            new SquidGround("Outer bowl",260,-60,32),
            new SquidGround("North deep",140,285,32)};
        public static int Nearest(V p) // Index into All. p: world position.
        {
            int best=0;
            for(int i=1;i<All.Length;i++)if(Inlet.Range(p,All[i].Point)<Inlet.Range(p,All[best].Point))best=i;
            return best;
        }
    }

    public sealed partial class Watch
    {
        bool squidFitted;            // True while the jigging gear is aboard.
        // Returns false on a bigger boat, or when the net or the longline has the rail.
        public bool FitSquid(bool fitted)
        {
            if(fitted && (Deck.Big || NetRig!=null || lineFitted || tunaFitted || gillFitted))return false;
            squidFitted=fitted;return true;
        }
    }

    // Free: rolled up, nobody has it. Down: in the water. Haul: on its way up. Rail: squid at the surface, about to squirt.
    // Tangle: wound up by a shark. Rerig: cut away, a new one is being tied.
    public enum JigPhase : byte { Free, Down, Haul, Rail, Tangle, Rerig }
    // What a deckhand can ask for. Jigging and hauling are not here: the host reads them from the mouse in Command.
    public enum SquidAct : byte { None, Lamps, LampUp, LampDown, Dark, LeanPort, LeanStarboard, Line, Cut, Take, Ice, Drop }

    /// <summary>
    /// Host side of jigging for squid at night from Tin Minnow. One player works the lamps, which gather the school and bring it up
    /// into the boat's shadow. The others jig by hand at the rail. This class decides which squid are caught and carries them to a sold box.
    /// Every number marked "trial" is a guess to be tuned by playing. Guide and sources: Docs/Squid.md.
    /// </summary>
    public sealed class SquidRig
    {
        public const int Ten=10;              // Squid in one unit of cargo. About 3 kg, and it sells as one.
        public const int Lamps=4;             // Lamps on the rack.
        public const int MostOnLine=6;        // Squid one line can hold, one on each jig.
        public const int BasketHolds=3;       // Tens a basket at the rail holds. A full one stops its line. Trial.
        public const int Armful=2;            // Tens one player can carry. Trial.
        public const int BoxHolds=4;          // Tens in a full box, like four fish.
        public const int MaxBoxes=6;          // Deck pads on Tin Minnow, shared with rod boxes.
        public const float Deepest=24;        // Length of a line, metres.
        public const float Sink=2.6f;         // How fast a line runs out, metres a second. Trial.
        public const float Pull=.9f;          // Metres of line one arm brings in. Trial.
        public const int Rushed=5;            // Pulls closer together than this tear a squid off, ticks. Trial.
        public const int Slack=75;            // Longer than this between pulls and a squid drops off the barbless jigs, ticks. Trial.
        public const int LetGo=100;           // This long without a pull and the line fishes again, ticks.
        public const float Flick=5;           // Degrees the view must jump up for one stroke of the jigs. Trial.
        public const float FlickPace=.8f;     // Slower than this many degrees a tick is looking around, not a stroke. Trial.
        public const int Stroke=30;           // Fewest ticks between two strokes.
        public const int FallFrom=12,FallTo=70; // Ticks after a stroke in which the jigs fall and squid grab them. Trial.
        public const int Bored=250;           // This long without a stroke and squid start to let go, ticks. Trial.
        const float Grab=.021f;               // Chance of one squid in one tick of a perfect fall. Trial.
        const float Fine=1.5f,Blind=4.5f;     // Metres off the school's depth where a line starts to catch less, and where it catches nothing. Trial.
        public const int RailTicks=45;        // Warning before squid at the surface squirt, ticks.
        public const int InkTicks=300;        // Ink stays on a face this long, 6 seconds. Trial.
        const float InkChance=.6f;            // Share of hauls that squirt. Trial.
        const float InkReach=2.3f;            // Ink flies this far from the line, metres.
        public const int RerigTicks=750;      // Time to tie a new line after cutting one, 15 seconds. Trial.
        public const int Knots=14;            // Pulls that clear a tangle. Trial.
        public const int Startle=200;         // A second lamp switched within this many ticks scares the school. Trial.
        public const int FrightTicks=500;     // A scared school stays down this long, 10 seconds. Trial.
        public const int SharkTangle=500;     // Sharks foul a line this often, 10 seconds.
        public const float Lean=.25f;         // One press moves the shadow this share of the way to a side.
        public const float Mass=60;           // Weight of the lamps, lines and baskets in kilograms.
        public const float Calm=1.5f;               // Above this many knots the light leaves the school behind.
        // By lamps lit, 0 to 4: the share of the school that stays, and the depth it settles at in metres. All trial.
        static readonly float[] Hold={0,.35f,.6f,.85f,1},Settle={16,5,9,13,18};
        // Where the lamp box hangs, outside the cabin beside the door, and where to stand for it. Deck metres.
        public static readonly V Box=new V(1.01f,1.25f,.8f),BoxFeet=new V(1.01f,0,.25f);

        public sealed class Line
        {
            public ulong Owner;               // Who has it in hand, 0 when nobody does.
            public JigPhase Phase;
            public float Depth;               // Metres of line in the water.
            public int Squid;                 // Squid on the jigs.
            public int Timer;                 // Rail and Rerig: ticks left. Tangle: pulls left.
            public int Since;                 // Ticks since the last stroke. Starts past FallTo, so only a real stroke catches squid.
            public int Gap;                   // Ticks since the last pull.
            public byte Caught,Lost;          // Count squid that grabbed and that got off. They only ever go up, so guests hear each one.
            internal float rise,pitch;        // Degrees of the stroke so far, and where the player looked last tick.
            internal Buttons keys;            // Mouse buttons last tick.
            internal Buttons arm;             // Button of the last pull. The next must be the other.
            public bool Wet=>(Phase==JigPhase.Down || Phase==JigPhase.Haul) && Depth>.5f; // Something a shark can foul.
        }
        // Ten squid that travel together. Every ten is in exactly one place.
        public sealed class Batch
        {
            public int Group,Sample;          // School and place in it. Together its identity.
            public long Lot;                  // Stock claim it was caught under.
            public Berth At;                  // Well means a basket at the rail.
            public int Seat;                  // Crew slot when Held, socket when in a basket.
            public int Air,Ice=-1;            // Trip ticks when it came aboard and when it was iced.
            public int Grams=>Weigh(Group,Sample);
        }

        readonly Watch watch;                 // The boat this gear is on.
        readonly Population day;              // Stock of the current night.
        readonly Line[] lines=new Line[6];    // One at each rod socket.
        readonly int[] loose=new int[6];      // Squid in each basket that do not make ten yet.
        readonly List<Batch> tens=new List<Batch>(); // All tens caught this night that are not boxed yet.
        readonly V[] feet=new V[6];           // Last place each crew slot stood on deck.
        long operation;                       // Last stock claim number used this night.
        int switched=Startle;                 // Ticks since the last lamp was switched.
        public IReadOnlyList<Line> Lines=>lines;
        public IReadOnlyList<Batch> All=>tens;
        public int Loose(int n)=>loose[n];
        public ulong LampHand {get;private set;} // Who has the lamp box, 0 when nobody does.
        public int Lit {get;private set;}     // Lamps switched on, 0 to 4.
        public float Tilt {get;private set;}  // Where the lamp hand wants the shadow: -1 port, 1 starboard.
        public int School {get;private set;}  // Index of the school in reach of the light, 0 when there is none.
        public float Gather {get;private set;}// Share of that school under the boat, 0 to 1.
        public float Deep {get;private set;}=16; // Depth of the school, metres.
        public float Side {get;private set;}  // Where the shadow and the school really are: -1 port, 1 starboard.
        public int Fright {get;private set;}  // Ticks the school is still scared.
        public readonly int[] Ink=new int[6]; // Ticks of ink left on each crew slot's face.
        public int Boxes {get;private set;}   // Closed squid boxes on the pads.
        public int Iced {get;private set;}    // Tens iced this night.
        public bool SwitchedOff;              // Practice switch that cuts the lamps' power.
        // The lamps run off the engine, like the net winch.
        public bool Powered=>!SwitchedOff && watch.Readings.Red==0 && !watch.Risk.Water.Slow;
        public int Shining=>Powered?Lit:0;
        public bool For(Population grounds)=>ReferenceEquals(day,grounds);
        public int Count(Berth at){int n=0;foreach(var b in tens)if(b.At==at)n++;return n;}
        int Count(Berth at,int seat){int n=0;foreach(var b in tens)if(b.At==at && b.Seat==seat)n++;return n;}
        public int Held(int slot)=>Count(Berth.Held,slot);
        public int Basket(int n)=>Count(Berth.Well,n);

        public SquidRig(Watch watch)
        {
            if(watch.Fitted!=RailKit.Squid)throw new InvalidOperationException("Fit the jigging gear first");
            this.watch=watch;day=watch.Grounds??throw new InvalidOperationException("Start the trip first");
            for(int i=0;i<6;i++)lines[i]=new Line();
        }
        // Weight of ten squid in grams, 2.7 to 3.3 kg, varied by their place in the school.
        static int Weigh(int group,int sample)=>2700+(int)(unchecked((uint)(group*19349663^sample*83492791))%601);
        // Repeatable 0 to 1 value. n: line or crew slot. salt: what it is for.
        float Chance(int n,int salt)
        {
            uint x=unchecked((uint)(day.Seed*73856093^n*19349663^salt*83492791^day.Tick*2654435));
            x^=x>>15;x*=0x2c1b3c6d;x^=x>>12;x*=0x297a2d39;x^=x>>15;
            return (x&0xffffff)/16777216f;
        }
        static bool Port(int n)=>n<3; // Sockets 0 to 2 are on the port side.

        /// <summary>Call once after every Watch.Tick. hull: the boat now. inputs: the same commands that tick used, by crew slot.</summary>
        public void Step(Frame hull,Command[] inputs)
        {
            for(int i=0;i<6;i++)
            {
                var s=watch.Crew[i];
                if(Ink[i]>0)Ink[i]--;
                if(s.Id==0){Ink[i]=0;PutBack(i);continue;}
                if(s.Mode==Mode.Deck)feet[i]=s.Pos;
                if(!watch.FreeForLine(i))PutBack(i); // Anyone who leaves, falls or grabs other gear drops their squid in the nearest basket.
            }
            int lamp=watch.Find(LampHand);           // Crew slot of the lamp hand.
            if(LampHand!=0 && (lamp<0 || !watch.FreeForLine(lamp) || !AtBox(watch.Crew[lamp].Pos)))LampHand=0; // The lamps stay as they are.
            StepSchool(hull);
            for(int n=0;n<6;n++)StepLine(n,hull,inputs);
            StepSharks(hull);
        }
        void StepSchool(Frame hull)
        {
            switched=Math.Min(switched+1,Startle);
            if(Fright>0)Fright--;
            int near=0;float best=SquidGround.Light; // Closest school inside the light, and how far off it is.
            for(int g=1;g<day.Groups.Length;g++)
            {
                if(day.Groups[g].Species!=SquidGround.Kind || day.Groups[g].Available==0)continue;
                float d=Inlet.Range(day.Groups[g].Center,hull.Origin);
                if(d<best){best=d;near=g;}
            }
            if(near!=School){School=near;Gather=0;}
            int on=Shining;
            bool shy=Harbor.Speed(hull)>Calm || MathF.Abs(watch.Throttle)>Fishery.Quiet || watch.Risk.Storm; // Moving, engine noise or a squall.
            float goal=near==0 || shy?0:Hold[on]; // Share that wants to be here.
            float pace=goal>Gather?.0075f*on:shy?.06f:on==0?.03f:.005f; // Change a second. They come in half a minute, and leak away slowly.
            Gather+=Math.Clamp(goal-Gather,-pace*Motor.Dt,pace*Motor.Dt);
            float floor=Soundings.Depth(hull.Origin)-2; // They stay off the bottom.
            Deep+=Math.Clamp(Math.Min(floor,Fright>0?22:Settle[on])-Deep,-.4f*Motor.Dt,(Fright>0?3:.4f)*Motor.Dt);
            // The boat swings on her anchor, so the shadow wanders and the lamp hand must keep following it.
            float t=day.Tick*Motor.Dt+day.Seed%60,wander=.45f*MathF.Sin(t*.097f)+.3f*MathF.Sin(t*.041f+1.3f);
            Side+=Math.Clamp(Math.Clamp(Tilt+wander,-1,1)-Side,-.15f*Motor.Dt,.15f*Motor.Dt);
        }
        /// <summary>How well line n fishes now, 0 to 1: enough squid, on its side of the boat, at its depth.</summary>
        public float Reach(int n)=>Fright>0 || School==0?0:Gather*(1-.5f*MathF.Abs(Side-(Port(n)?-1:1)))*
            Math.Clamp((Blind-MathF.Abs(lines[n].Depth-Deep))/(Blind-Fine),0,1);

        void StepLine(int n,Frame hull,Command[] inputs)
        {
            var l=lines[n];
            int slot=l.Owner==0?-1:watch.Find(l.Owner); // Crew slot of whoever has it.
            if(l.Owner!=0 && (slot<0 || !watch.FreeForLine(slot) || !Fishery.Reach(watch.Crew[slot].Pos,n))){LetLine(n);slot=-1;}
            if(l.Phase==JigPhase.Rerig){if(--l.Timer<=0)l.Phase=l.Owner==0?JigPhase.Free:JigPhase.Down;return;}
            if(slot<0)return;
            var cmd=inputs[slot];
            if(cmd.Seq==0)cmd=new Command{Seq=0,Pitch=l.pitch,Keys=l.keys}; // No packet came. Nothing moved.
            var press=cmd.Keys&~l.keys;                       // Buttons that went down this tick.
            float up=l.pitch-cmd.Pitch;                       // Degrees the view rose. Looking down is positive pitch.
            l.keys=cmd.Keys;l.pitch=cmd.Pitch;
            var arm=press&(Buttons.Reel|Buttons.Ease);        // The arm that pulls now, if any.
            bool pulled=(arm==Buttons.Reel || arm==Buttons.Ease) && arm!=l.arm;
            switch(l.Phase)
            {
                case JigPhase.Down:
                    l.Since++;
                    if(arm==Buttons.Reel && (l.Depth>.5f || l.Squid>0)){l.Phase=JigPhase.Haul;Raise(l,arm);break;} // Squid can be hauled in from any depth.
                    if(cmd.Has(Buttons.Ease))l.Depth=MathF.Min(l.Depth+Sink*Motor.Dt,MathF.Min(Deepest,Soundings.Depth(hull.Origin)-1));
                    l.rise=MathF.Max(0,l.rise+up-FlickPace);
                    if(l.rise>=Flick && l.Since>=Stroke && l.Depth>1){l.Since=0;l.rise=0;}
                    if(l.Since>=FallFrom && l.Since<=FallTo && l.Squid<MostOnLine && Free>0 && Chance(n,1)<Grab*Reach(n)){l.Squid++;l.Caught++;}
                    if(l.Since>=Bored && l.Squid>0 && (l.Since-Bored)%100==0)Drop(l); // The jigs hang still.
                    break;
                case JigPhase.Haul:
                    l.Gap++;
                    if(pulled)
                    {
                        if(l.Gap<Rushed && l.Squid>0)Drop(l); // Torn off.
                        Raise(l,arm);
                    }
                    else if(l.Gap>=LetGo){l.Phase=JigPhase.Down;l.Since=FallTo+1;} // It fishes again, with the squid still on it.
                    else if(l.Gap>Slack && (l.Gap-Slack-1)%50==0 && l.Squid>0)Drop(l); // The first at once, then one a second.
                    break;
                case JigPhase.Rail:
                    if(--l.Timer>0)break;
                    Land(n);l.Phase=JigPhase.Down;
                    watch.Duties[slot]?.Credit(Contribution.Fish);
                    break;
                case JigPhase.Tangle:
                    if(!pulled)break;
                    l.arm=arm;
                    if(--l.Timer<=0){l.Phase=JigPhase.Down;l.Since=FallTo+1;}
                    break;
            }
        }
        static void Drop(Line l){l.Squid--;l.Lost++;}
        // One pull. arm: the button that made it. At the surface, squid come over the rail and an empty line fishes again.
        static void Raise(Line l,Buttons arm)
        {
            l.arm=arm;l.Gap=0;l.Depth-=Pull;
            if(l.Depth>0)return;
            l.Depth=0;l.Since=FallTo+1;
            if(l.Squid>0){l.Phase=JigPhase.Rail;l.Timer=RailTicks;}
            else l.Phase=JigPhase.Down;
        }
        // Squid of the school that are not on a line or loose in a basket yet.
        int Free
        {
            get
            {
                if(School==0)return 0;
                int n=day.Groups[School].Available*Ten;
                for(int i=0;i<6;i++)n-=loose[i]+lines[i].Squid;
                return n;
            }
        }
        // The squid of line n come over the rail. Some squirt at whoever faces them.
        void Land(int n)
        {
            var l=lines[n];
            if(Chance(n,2)<InkChance)
                for(int i=0;i<6;i++)
                {
                    var s=watch.Crew[i];
                    V d=Deck.Socket(n)-s.Pos;d.Y=0; // From the player to the line.
                    if(s.Id==0 || s.Mode!=Mode.Deck || s.Duck!=0 || d.Length()>InkReach)continue; // Ducking behind the rail helps.
                    if(V.Dot(Motor.Wish(new Command{Yaw=s.Yaw,Z=1}),d)>.6f*d.Length())Ink[i]=InkTicks; // So does looking away.
                }
            loose[n]+=l.Squid;l.Squid=0;
            while(loose[n]>=Ten)
            {
                // Claim ten from the shared stock once. Take the school in reach, or any other they may have come from.
                loose[n]-=Ten;long lot=++operation;
                int group=School;uint got=group==0?0:day.Reserve(lot,group,day.Tick,uint.MaxValue,1);
                for(int g=1;got==0 && g<day.Groups.Length;g++)
                    if(day.Groups[g].Species==SquidGround.Kind){group=g;lot=++operation;got=day.Reserve(lot,g,day.Tick,uint.MaxValue,1);}
                if(got==0)return;
                day.Close(lot,true);
                tens.Add(new Batch{Group=group,Sample=First(got),Lot=lot,At=Berth.Well,Seat=n,Air=watch.Fishing.Hold.Clock});
            }
        }
        static int First(uint bits){int i=0;while((bits&1u<<i)==0)i++;return i;} // Lowest bit set. bits: never 0.
        // The line comes home by itself. What hung on it is gone.
        void LetLine(int n)
        {
            var l=lines[n];l.Owner=0;l.Depth=0;
            if(l.Squid>0){l.Squid=0;l.Lost++;}
            if(l.Phase==JigPhase.Tangle){l.Phase=JigPhase.Rerig;l.Timer=RerigTicks;} // Letting go of a tangle is as good as cutting it.
            else if(l.Phase!=JigPhase.Rerig)l.Phase=JigPhase.Free;
        }
        // Sharks come for squid under a light. They wind themselves up in the lines. In the dark they lose interest.
        void StepSharks(Frame hull)
        {
            if(watch.Threat.Kind!=ThreatKind.Sharks)return;
            int hooked=lines.Sum(l=>l.Squid);
            int lure=Shining==0 || Gather<.2f?0:hooked>0?3:1;
            if(!watch.StepThreat(hull,lure,lines.Any(l=>l.Wet),SharkTangle))return;
            var wet=lines.Where(l=>l.Wet).ToArray();
            if(wet.Length==0)return;
            var hit=wet[(int)(Chance(0,3)*wet.Length)];
            if(hit.Squid>0){hit.Squid=0;hit.Lost++;}
            hit.Phase=JigPhase.Tangle;hit.Timer=Knots;hit.arm=0;
            watch.Threat.Losses++;
        }

        public static bool AtBox(V at){V d=at-BoxFeet;d.Y=0;return d.Length()<=1.1f;}
        int LineOf(ulong id)=>Array.FindIndex(lines,l=>l.Owner==id); // Socket of the line this player has, -1 for none.
        /// <summary>An order for the shark harpoon, see Watch.Harpoon. It needs both hands, so nobody takes it with a line, the lamps or squid in them.</summary>
        public bool Harpoon(ulong id,HarpoonAct act,int shark)
        {
            int slot=watch.Find(id);
            return slot>=0 && LampHand!=id && LineOf(id)<0 && Held(slot)==0 && watch.Harpoon(id,act,shark);
        }
        /// <summary>A crew order. id: sender. n: rod socket for Line and Take. False, and nothing changes, when it does not apply any more.</summary>
        public bool Request(ulong id,SquidAct act,int n)
        {
            int slot=watch.Find(id);
            if(id==0 || slot<0 || !watch.FreeForLine(slot) || watch.Threat.Harpooner==slot+1)return false;
            V at=watch.Crew[slot].Pos;
            int held=Held(slot),mine=LineOf(id);
            switch(act)
            {
                case SquidAct.Lamps:
                    if(LampHand==id){LampHand=0;return true;}
                    if(LampHand!=0 || held>0 || mine>=0 || !AtBox(at))return false;
                    LampHand=id;return true;
                case SquidAct.LampUp:case SquidAct.LampDown:case SquidAct.Dark:
                    int lit=act==SquidAct.Dark?0:Lit+(act==SquidAct.LampUp?1:-1); // Lamps after the switch.
                    if(LampHand!=id || lit==Lit || lit<0 || lit>Lamps)return false;
                    if(Gather>.1f && (switched<Startle || Math.Abs(lit-Lit)>1)){Fright=FrightTicks;Gather*=.8f;} // Too much at once.
                    Lit=lit;switched=0;return true;
                case SquidAct.LeanPort:case SquidAct.LeanStarboard:
                    if(LampHand!=id)return false;
                    float to=Math.Clamp(Tilt+(act==SquidAct.LeanPort?-Lean:Lean),-1,1);
                    if(to==Tilt)return false;
                    Tilt=to;return true;
                case SquidAct.Line:
                    if(mine>=0){LetLine(mine);return true;}
                    if(n<0 || n>=6 || held>0 || LampHand==id || lines[n].Owner!=0 || !Fishery.Reach(at,n) || Basket(n)>=BasketHolds)return false;
                    var l=lines[n];
                    l.Owner=id;l.Depth=0;l.Squid=0;l.Since=FallTo+1;l.arm=0;l.rise=0;l.pitch=watch.Crew[slot].Pitch;l.keys=Buttons.Reel|Buttons.Ease; // A held button is not a pull.
                    if(l.Phase==JigPhase.Free)l.Phase=JigPhase.Down;
                    return true;
                case SquidAct.Cut:
                    if(mine<0 || lines[mine].Phase!=JigPhase.Tangle)return false;
                    lines[mine].Phase=JigPhase.Rerig;lines[mine].Timer=RerigTicks;lines[mine].Depth=0;return true;
                case SquidAct.Take:
                    if(n<0 || n>=6 || mine>=0 && mine!=n || LampHand==id || held>=Armful || Basket(n)==0 || !Fishery.Reach(at,n))return false;
                    if(mine==n){if(lines[n].Wet || lines[n].Squid>0)return false;LetLine(n);} // Both hands are needed.
                    foreach(var b in tens.Where(b=>b.At==Berth.Well && b.Seat==n).Take(Armful-held)){b.At=Berth.Held;b.Seat=slot;}
                    return true;
                case SquidAct.Ice:
                    if(held==0 || !Fishery.AtIce(at,watch.Cargo) || !watch.IceOpen)return false;
                    int room=Math.Min(held,Room);
                    if(room==0)return false;
                    foreach(var b in tens.Where(b=>b.At==Berth.Held && b.Seat==slot).Take(room)){b.At=Berth.Iced;b.Ice=watch.Fishing.Hold.Clock;}
                    Iced+=room;watch.Duties[slot]?.Credit(Contribution.Box);
                    Reserve();return true;
                case SquidAct.Drop:
                    if(held==0)return false;
                    if(Room==0 && Fishery.AtIce(at,watch.Cargo))tens.RemoveAll(b=>b.At==Berth.Held && b.Seat==slot); // No box left for them: over the side.
                    else PutBack(slot);
                    return true;
                default:return false;
            }
        }
        void PutBack(int slot)
        {
            foreach(var b in tens)
                if(b.At==Berth.Held && b.Seat==slot)
                {
                    b.At=Berth.Well;b.Seat=0;
                    for(int n=1;n<6;n++)if(V.Distance(feet[slot],Deck.Casting(n))<V.Distance(feet[slot],Deck.Casting(b.Seat)))b.Seat=n;
                }
        }

        // Box rules are the net kit's, with one kind of catch. Pads promised: closed boxes, and enough for all loose iced squid,
        // which can be more than one box when several people ice between two ticks.
        int Reserved=>Boxes+(Count(Berth.Iced)+BoxHolds-1)/BoxHolds;
        /// <summary>How many more tens the boxes can take.</summary>
        public int Room
        {
            get
            {
                var hold=watch.Fishing.Hold;
                int rods=hold.Slots+(hold.Count+watch.Fishing.Pending>0?1:0); // Pads used by rod fish.
                return Math.Max(0,(MaxBoxes-Boxes-rods)*BoxHolds-Count(Berth.Iced));
            }
        }
        void Reserve()
        {
            ref var hold=ref watch.Fishing.Hold;
            if(hold.ReservedSlots==Reserved)return;
            hold.ReservedSlots=(byte)Reserved;hold.Revision++;
        }
        /// <summary>
        /// Closes every full box, and a part-full one too when sealAll is set, just before a sale or the deadline. commit records one box
        /// in the company's books and returns false to try again later. In practice it is null and boxes are only counted.
        /// </summary>
        public void Stow(Func<CargoItem[],bool> commit,bool sealAll)
        {
            while(Count(Berth.Iced)>=BoxHolds || sealAll && Count(Berth.Iced)>0)
            {
                var box=tens.Where(b=>b.At==Berth.Iced).Take(BoxHolds).ToArray();
                if(commit!=null && !commit(box.Select(b=>new CargoItem(b.Lot,0,b.Group,b.Sample,MarketFish.Squid,
                    b.Air,b.Grams,Custody.Box,Boxes,b.Ice)).ToArray()))return;
                tens.RemoveAll(b=>Array.IndexOf(box,b)>=0);Boxes++;Reserve();
            }
        }
        /// <summary>Weights to hang on the hull, as deck position and kilograms. booked: the company's books already weigh the boxes.</summary>
        public void Loads(Action<V,float> add,bool booked)
        {
            add(new V(0,2.6f,.8f),Mass);
            foreach(var b in tens)add(b.At==Berth.Well?Deck.Casting(b.Seat):b.At==Berth.Held?feet[b.Seat]:IceStation.Tray,b.Grams*.001f);
            if(!booked)for(int i=0;i<Boxes;i++)add(Deck.Pad(5-i),12);
        }
    }
}
