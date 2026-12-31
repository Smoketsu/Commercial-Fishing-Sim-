using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Adrift: floating by. Thrown: a hook is in the air. Hooked: on the rope. Aboard: shut, on deck. Opened: its contents are out.
    public enum JunkPhase : byte { None, Adrift, Thrown, Hooked, Aboard, Opened }
    public enum JunkKind : byte { Crate, Barrel, Suitcase, Bathtub }
    // The first five stay on the wheelhouse roof. The last three are gone once everybody has had a look.
    public enum JunkPrize : byte { Duck, Gnome, Disco, Flamingo, Trophy, Seal, Glove, Smaller }
    public enum JunkAct : byte { Throw, Tug, Pry, Take, Toss, Party, Dance, Rave } // Take and Toss are for the gnome, see Gnome.cs, Party and Dance for the disco ball, see Party.cs, and Rave for the button on the Northbound's bridge, see Rave.cs.

    // One piece of sea junk, and what the crew has kept so far. The host owns it. Guide: Docs/Sea-Junk.md.
    public struct Junk
    {
        public JunkPhase Phase;
        public JunkKind Kind;
        public JunkPrize Prize;      // What is inside. Default until it is open, so nobody's computer knows early.
        public int Number;           // Rises with every piece.
        public ulong User;           // Who threw the hook, or who opened it.
        public ulong Spotter;        // Who saw it first, or 0. Everybody has a marker on it from then on.
        public V Point;              // Adrift and Thrown: world metres. Later: deck metres.
        public V Hook,Speed;         // The flying hook, deck metres, and its speed over the ground, m/s.
        public V Rail;               // Where the rope crosses the rail, deck metres.
        public float Rope;           // Metres of rope from the rail to the junk.
        public ushort Left;          // Ticks left of this phase, or while Hooked, of this calm spell or dive.
        public byte Diving;          // 1 while it dives. Pulling then loses rope.
        public byte Slips;           // Pulls made during a dive. The third lets it go.
        public byte Hits;            // Blows on the lid so far.
        public byte Small;           // 1 when it came out of another one.
        public byte Pullers;         // Crew places that pulled just now, one bit each.
        public byte Kept;            // What stands on the roof, one bit for each JunkPrize.
    }

    public static class SeaJunk
    {
        public const float Least=2.5f;               // Boat speed that brings junk, m/s. She is on her way somewhere.
        public const int First=1500,Rest=3500;       // Ticks under way before the first piece, and between two pieces.
        public const float Ahead=110,Aside=28;       // Metres in front of her that it appears, and at most to either side.
        public const float Sight=100;                // Metres from which it can be spotted.
        public const float Throw=20;                 // Metres at which the hook is offered. It flies about 15.
        public const float Catch=1.7f;               // Metres from its middle that still hook it.
        public const float Gone=60;                  // Metres behind her at which it is left behind.
        public const float Reach=3.2f;               // Metres from the rope at the rail to pull on it.
        public const float Pull=.9f,Slip=2.2f;       // Metres won by a pull, and lost by one during a dive.
        public const float Fast=4;                   // Boat speed above which the rope runs out, m/s. About 8 knots.
        public const float Longest=30;               // Metres of rope. Run out, it is lost.
        public const int Breath=9;                   // Ticks between two pulls of one person.
        public const int Grace=20;                   // Ticks of a dive that still forgive a pull, so a slow connection is fair.
        public const int Lid=6;                      // Blows that open it.
        public const float Beside=1.8f;              // Metres to pry it open.
        public const float Room=1.1f;                // Metres it keeps from everybody's feet, and from the fish crate, when it lands on deck.
        public const float Dip=1.4f;                 // Metres a dive takes it under. Only the flag stays above the water.
        public const ushort Show=1500,Dry=6000;      // Ticks the contents stay out, and that a shut one waits on deck.
        public const int Keepers=5;                  // Prizes that stay.

        public static string Name(JunkKind kind)=>kind==JunkKind.Crate?"Crate":kind==JunkKind.Barrel?"Barrel":kind==JunkKind.Suitcase?"Suitcase":"Bathtub";
        public static string Name(JunkPrize prize)=>prize switch{JunkPrize.Duck=>"A giant rubber duck!",JunkPrize.Gnome=>"A garden gnome!",
            JunkPrize.Disco=>"A disco ball!",JunkPrize.Flamingo=>"A plastic flamingo!",JunkPrize.Trophy=>"Second prize for third place!",
            JunkPrize.Seal=>"Somebody lives in here",JunkPrize.Glove=>"Ow!",_=>"Another one!"};
        // Where the kept prize number i stands: along the after edge of the wheelhouse roof, deck metres.
        public static V Shelf(int i)
        {
            var roof=Array.Find(Deck.Blocks,b=>b.Name=="Roof" || b.Name=="House roof");
            float half=(Keepers-1)*.5f*MathF.Min(1,(roof.Size.X-.6f)/Keepers),port=roof.Centre.X-half,starboard=roof.Centre.X+half; // The row's middle to its ends, and those ends.
            V at=roof.Centre+new V(0,roof.Size.Y/2,.4f-roof.Size.Z/2),climb=Lookout.Edge; // climb: where the lookout steps onto the roof.
            if(climb.Z<at.Z)                         // They walk forward past the row, so it leaves them 0.9 m.
                if(climb.X<at.X)port=MathF.Max(port,climb.X+.9f);
                else starboard=MathF.Min(starboard,climb.X-.9f);
            at.X=port+(starboard-port)*i/(Keepers-1);
            if(Deck.Boat==Boat.Northbound)at.Y=5.93f;    // Her solid block also covers the masts. This is the roof as drawn.
            return at;
        }
        // Where someone looks, world axes. Yaw is from the bow, and Pitch is down.
        public static V Look(Sailor s,Frame hull)
        {
            float up=Math.Clamp(-s.Pitch,-80,80)*MathF.PI/180;
            return hull.Direction(Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(up)+V.UnitY*MathF.Sin(up));
        }
        public const float Aim=.95f;                 // Facing above this is looking at a find on the roof: within 18 degrees.
        public const float Sure=.985f;               // Facing above this, within 10 degrees, is looking right at it. Then E is for the find, whatever job they stand at.
        // How straight someone on open deck looks at prize number i on the roof: 1 is right at it. -1 from indoors, or from farther than far metres.
        public static float Facing(int i,Sailor s,Frame hull,float far)
        {
            V to=hull.World(Shelf(i)+V.UnitY*.45f)-hull.World(s.Pos+V.UnitY*1.6f);float d=to.Length();
            return Deck.Indoors(s.Pos) || d>=far?-1:V.Dot(to/d,Look(s,hull));
        }
        // What this person can do about it now. free: on their feet with empty hands.
        public static bool Offer(Junk j,Sailor s,Frame hull,bool free,out JunkAct act)
        {
            act=JunkAct.Throw;
            if(!free || s.Mode!=Mode.Deck)return false;
            if(j.Phase==JunkPhase.Adrift)return (Deck.Nearby(s.Pos,s.Mode,0) is var spot && spot==Fixture.None || spot==Fixture.Board && !Ski.Ready(hull)) && !Deck.Indoors(s.Pos) &&
                Fishery.Flat(j.Point-hull.World(s.Pos)).Length()<Throw;
            if(j.Phase==JunkPhase.Hooked){act=JunkAct.Tug;return V.Distance(s.Pos,j.Rail)<Reach;}
            act=JunkAct.Pry;
            return j.Phase==JunkPhase.Aboard && V.Distance(s.Pos,j.Point)<Beside;
        }
        // junk: the words of Prompt. other: the prompt already there, such as a rod's. Both in one line, or null when E or both places are taken.
        public static string Join(string junk,string other)
        {
            var parts=PromptLine.Read(other);
            int keys=0;                              // Actions with a key in the other prompt.
            foreach(var p in parts){if(Array.IndexOf(p.Keys,"E")>=0)return null;if(p.Keys.Length>0)keys++;}
            return keys>1?null:keys==0 || !PromptLine.HasKeys(PromptLine.Read(junk))?junk:junk+"     "+other;
        }
        public static string Prompt(Junk j,JunkAct act,Frame hull)=>act==JunkAct.Throw ? "E  Throw the hook" : act==JunkAct.Pry ? "E  Pry it open" :
            j.Diving!=0 ? "Wait, it is diving" : Fishery.Flat(hull.Velocity).Length()>Fast ? "E  Pull     Slow down" : "E  Pull";
    }

    public sealed partial class Watch
    {
        // shortcut: one piece at a time. Keep a list if crews ever want more.
        public Junk Junk;
        public int JunkChange {get;private set;}     // Rises when guests must hear something at once.
        int junkWait=SeaJunk.First;                  // Ticks under way until the next piece.
        JunkPrize inside;                            // What the piece holds. Guests learn it when it opens.
        readonly int[] lastPull=new int[6],gazed=new int[6]; // Tick of each crew place's last pull, and ticks they have looked at the junk.
        int junkTick=100;                            // Counts StepJunk. Starts late enough that nobody pulled just now.
        Random junkLuck=new Random(1);               // Where junk drifts and what is in it.

        // kept: the prizes already on this company's roof. seed: today's luck.
        public void StartJunk(byte kept,int seed)
        {
            Junk=new Junk{Kept=kept,Number=Junk.Number};junkLuck=new Random(seed);junkWait=SeaJunk.First;JunkChange++;Gnome=default;Party=default;Cup=default;
        }
        void ClearJunk(int wait)
        {
            Junk=new Junk{Kept=Junk.Kept,Number=Junk.Number};junkWait=wait;JunkChange++;
        }
        // For tests: the next piece comes as soon as she is under way. False while one is about.
        public bool HurryJunk()
        {
            if(Junk.Phase!=JunkPhase.None)return false;
            junkWait=1;return true;
        }
        // For tests: every find that stays is on the roof. False when they all are.
        public bool FillRoof()
        {
            const byte all=(1<<SeaJunk.Keepers)-1;
            if(Junk.Kept==all)return false;
            Junk.Kept=all;JunkChange++;return true;
        }
        bool JunkFree(int i)=>i>=0 && EmptyHands(Crew[i]) && !Fishing.Busy(Crew[i].Id);

        // The wish of player id about piece number. False when they cannot do it now.
        public bool ActJunk(ulong id,JunkAct act,int number,Frame hull)
        {
            int i=id==0?-1:Find(id);
            if(!JunkFree(i) || Kraken.Carries && act==JunkAct.Throw || number!=Junk.Number || !SeaJunk.Offer(Junk,Crew[i],hull,true,out var can) || can!=act)return false;
            var s=Crew[i];
            if(act==JunkAct.Throw)
            {
                V from=hull.World(s.Pos+V.UnitY*1.48f);
                Junk.Phase=JunkPhase.Thrown;Junk.User=id;Junk.Hook=hull.Local(from);
                Junk.Speed=hull.At(from)+SeaJunk.Look(s,hull)*11+V.UnitY*3.5f;
                Junk.Left=200;
            }
            else
            {
                if(junkTick-lastPull[i]<SeaJunk.Breath)return false;
                lastPull[i]=junkTick;
                if(act==JunkAct.Tug)PullJunk(i);
                else if(++Junk.Hits>=SeaJunk.Lid)OpenJunk(i,hull);
            }
            JunkChange++;
            return true;
        }
        void PullJunk(int i)
        {
            Junk.Pullers|=(byte)(1<<i);
            if(Junk.Diving==0){Junk.Rope-=SeaJunk.Pull;return;}
            if(Dive-Junk.Left<SeaJunk.Grace)return;  // They pressed before they could see it.
            Junk.Rope+=SeaJunk.Slip;
            if(++Junk.Slips<3)return;
            Junk.Phase=JunkPhase.Adrift;Junk.Point=lastHull.World(Junk.Point);Junk.User=0;Junk.Slips=Junk.Diving=Junk.Pullers=0; // They may try again.
        }
        const int Dive=50;                           // Ticks that a dive lasts.
        void OpenJunk(int i,Frame hull)
        {
            Junk.Phase=JunkPhase.Opened;Junk.Prize=inside;Junk.User=Crew[i].Id;Junk.Left=SeaJunk.Show;
            if((int)inside<SeaJunk.Keepers)Junk.Kept|=(byte)(1<<(int)inside);
            if(inside==JunkPrize.Smaller)Junk.Left=100;
            if(inside!=JunkPrize.Glove)return;
            Release(Crew[i].Id);Crew[i].KnockDown();
        }
        JunkPrize Pick()
        {
            // Something new for the roof comes up more often than not, so the shelf fills in an evening.
            int missing=0;                           // Prizes not on the roof yet.
            for(int k=0;k<SeaJunk.Keepers;k++)if((Junk.Kept>>k&1)==0)missing++;
            if(missing>0 && junkLuck.Next(5)<3)
            {
                int n=junkLuck.Next(missing);
                for(int k=0;k<SeaJunk.Keepers;k++)if((Junk.Kept>>k&1)==0 && n--==0)return (JunkPrize)k;
            }
            // Never twice in a row a box in a box.
            return (JunkPrize)(SeaJunk.Keepers+junkLuck.Next(Junk.Small!=0?2:3));
        }

        // Host, once per tick at sea after the crew have moved. was, now: the hull before and after this tick.
        public void StepJunk(Frame was,Frame now,ISea sea)
        {
            junkTick++;StepGnome(was,now,sea);StepCup();if(Party.On!=0)Party.Since++;
            float speed=Fishery.Flat(now.Velocity).Length();
            switch(Junk.Phase)
            {
                case JunkPhase.None:
                    if(speed<SeaJunk.Least || --junkWait>0)return;
                    LaunchJunk(now);return;
                case JunkPhase.Adrift:
                case JunkPhase.Thrown:
                    V p=InletShore.Swimmer(Junk.Point,now,BuyerQuay);
                    p.Y=sea.Height(p);Junk.Point=p;
                    if(Junk.Phase==JunkPhase.Thrown){StepHook(was,now,sea);return;}
                    V local=now.Local(p);
                    if(local.Z<-SeaJunk.Gone || V.Distance(p,now.Origin)>SeaJunk.Ahead*1.6f){ClearJunk(SeaJunk.Rest);return;}
                    if(Junk.Spotter==0)Spot(now);
                    return;
                case JunkPhase.Hooked:Tow(was,now,sea,speed);return;
                case JunkPhase.Aboard:if(--Junk.Left==0)ClearJunk(SeaJunk.Rest);return;
            }
            if(--Junk.Left>0)return;                 // Opened.
            if(Junk.Prize!=JunkPrize.Smaller){ClearJunk(SeaJunk.Rest);return;}
            Junk.Small=1;inside=Pick();
            Junk.Phase=JunkPhase.Aboard;Junk.Prize=default;Junk.Hits=0;Junk.User=0;Junk.Left=SeaJunk.Dry;JunkChange++;
        }
        void LaunchJunk(Frame now)
        {
            V way=V.Normalize(Fishery.Flat(now.Velocity)),side=new V(way.Z,0,-way.X); // Her course, and to the right of it.
            for(int t=0;t<8;t++)                     // Tries for open water.
            {
                V p=Fishery.Flat(now.Origin)+way*SeaJunk.Ahead+side*((float)junkLuck.NextDouble()*2-1)*SeaJunk.Aside;
                if(!InletShore.Open(p,true,8) || Soundings.Depth(p)<3)continue;
                Junk=new Junk{Phase=JunkPhase.Adrift,Number=Junk.Number+1,Kept=Junk.Kept,Point=p,Kind=(JunkKind)junkLuck.Next(4)};
                Array.Clear(gazed,0,6);inside=Pick();JunkChange++;
                return;
            }
            junkWait=250;                            // Land ahead. Try again in five seconds.
        }
        // Anybody who looks straight at it for half a second has spotted it.
        void Spot(Frame now)
        {
            for(int i=0;i<6;i++)
            {
                var s=Crew[i];
                bool sees=s.Id!=0 && (s.Mode==Mode.Deck || s.Mode==Mode.Helm) && !Deck.InHold(s.Pos);
                if(sees)
                {
                    V to=Junk.Point+V.UnitY-now.World(s.Pos+V.UnitY*1.6f);float d=to.Length();
                    sees=d>.001f && d<SeaJunk.Sight && V.Dot(to/d,SeaJunk.Look(s,now))>.996f; // Within 5 degrees.
                }
                gazed[i]=sees?gazed[i]+1:0;
                if(gazed[i]<25)continue;
                Junk.Spotter=s.Id;JunkChange++;return;
            }
        }
        void StepHook(Frame was,Frame now,ISea sea)
        {
            V h=was.World(Junk.Hook);                // The hook in the world.
            Junk.Speed.Y-=9.81f*Motor.Dt;h+=Junk.Speed*Motor.Dt;
            Junk.Hook=now.Local(h);
            if(V.Distance(h,Junk.Point+V.UnitY*.4f)<SeaJunk.Catch){HookJunk(now);return;}
            if(--Junk.Left>0 && h.Y>sea.Height(h)-.3f && V.Distance(h,now.Origin)<40)return;
            Junk.Phase=JunkPhase.Adrift;Junk.User=0;JunkChange++; // A miss.
        }
        void HookJunk(Frame now)
        {
            int i=Find(Junk.User);
            V at=now.Local(Junk.Point),feet=i>=0 && Crew[i].Mode==Mode.Deck?Crew[i].Pos:Deck.Landing; // The junk, and the thrower.
            Junk.Rail=new V((at.X<0?-1:1)*(Deck.Width/2-.1f),feet.Y,feet.Z);
            Junk.Phase=JunkPhase.Hooked;Junk.Point=at;Junk.Slips=Junk.Diving=0;
            Junk.Rope=MathF.Max(3,Fishery.Flat(at-Junk.Rail).Length());
            if(Junk.Spotter==0)Junk.Spotter=Junk.User;
            Junk.Left=75;JunkChange++;
        }
        // Open deck near the rail for it to stand on, clear of everybody's feet. Deck metres.
        V Berth()
        {
            V best=Junk.Rail;float least=float.MaxValue; // The best place so far, and how bad it is: metres from the rail, and more for a bad spot.
            float inward=Junk.Rail.X<0?1:-1;         // Towards the middle of the boat.
            for(float x=.6f;x<Deck.Width;x+=.2f)for(float z=-4;z<4.1f;z+=.25f)
            {
                V q=Junk.Rail+new V(inward*x,0,z);
                if(!Deck.Supported(q) || Deck.Indoors(q))continue;
                q.Y=Deck.Floor(q);
                if(MathF.Abs(q.Y-Junk.Rail.Y)>.5f || Deck.Blocked(q,.9f,Cargo,.25f) || Deck.Blocked(q,1.6f,Cargo) || Rigging.Blocked(Fitted,q,1.6f))continue;
                float bad=V.Distance(q,Junk.Rail)+(Deck.Nearby(q,Mode.Deck,Cargo)==Fixture.None?0:1)+(Deck.Blocked(q,.9f,Cargo,.45f)?1:0)+MathF.Max(0,.9f-x)*2; // Other jobs use E as well, it is wide, and its lid opens toward the rail.
                foreach(var s in Crew)if(s.Id!=0)bad+=MathF.Max(0,SeaJunk.Room-V.Distance(s.Pos,q))*10000;
                if(Box.Mode==ToteMode.Deck)          // The fish crate. People come first. The open lid lies toward the rail, so there it needs more room.
                    foreach(float lid in new[]{0,.4f})bad+=MathF.Max(0,SeaJunk.Room-Fishery.Flat(Box.Point-q+new V(inward*lid,0,0)).Length())*1000;
                if(bad<least){least=bad;best=q;}
            }
            return best;
        }
        void Tow(Frame was,Frame now,ISea sea,float speed)
        {
            if(speed>SeaJunk.Fast)Junk.Rope+=(speed-SeaJunk.Fast)*.8f*Motor.Dt;
            if(Junk.Rope>SeaJunk.Longest){ClearJunk(SeaJunk.Rest);return;}
            if(Junk.Pullers!=0)
                for(int i=0;i<6;i++)if((Junk.Pullers>>i&1)!=0 && junkTick-lastPull[i]>40){Junk.Pullers&=(byte)~(1<<i);JunkChange++;}
            if(--Junk.Left==0)
            {
                Junk.Diving^=1;Junk.Left=(ushort)(Junk.Diving!=0?Dive:junkLuck.Next(60,140));JunkChange++;
            }
            if(Junk.Rope<1.6f)
            {
                Junk.Phase=JunkPhase.Aboard;Junk.Point=Berth();Junk.Diving=Junk.Pullers=0;Junk.User=0;Junk.Left=SeaJunk.Dry;JunkChange++;
                return;
            }
            // It trails behind the rail on a tight rope, and stays clear of her side and the land.
            V p=was.World(Junk.Point),rail=now.World(Junk.Rail),off=Fishery.Flat(p-rail);
            float far=off.Length();
            if(far>Junk.Rope)p=rail+off*(Junk.Rope/far);
            p=InletShore.Swimmer(p,now,BuyerQuay);
            p.Y=sea.Height(p)-(Junk.Diving!=0?SeaJunk.Dip:0);
            Junk.Point=now.Local(p);
        }
    }
}
