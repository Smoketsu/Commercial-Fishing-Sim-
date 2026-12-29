using System;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Away: not here. Warning: something rises, and leaving is free. Grip: the arm squeezes and the crew pops suckers.
    // Leaving: every sucker came off in time, so it sinks back. Lift: too slow, it picks the boat up. Flight: she is thrown.
    // Over: done. Left then counts the quiet time after it.
    public enum KrakenStage : byte { Away, Warning, Grip, Leaving, Lift, Flight, Over }

    // One patch of suckers on the arm.
    public struct KrakenPatch
    {
        public byte Left;               // Suckers still stuck. The arm comes loose there at 0.
        public byte Pried;              // Ticks of work on the next one, up to Kraken.Pop. Runs back when nobody pries.
    }

    // The kraken's attack on one boat, part one: one huge plain arm without the animal. It comes up on the starboard side, goes over
    // the deck like an arch, down the port side and under the keel, and its end lies along the starboard rail. People can walk
    // under the arch. Only the Blue Heron can be grabbed yet.
    // Host only. Guests get copies. Times are ticks, 50 a second. V is in world metres unless it says deck metres.
    // Nate's rules: get every sucker off in time and it just leaves. Otherwise it lifts the whole boat and throws her.
    // The numbers are Claude's first guesses. Guide with every name and value: Docs/Kraken.md.
    public struct Kraken
    {
        public const int Warning=1250;  // From the first sign to the grip, 25 seconds. The same as a squall's.
        public const int Hold=3000;     // Time to get every sucker off, 60 seconds.
        public const int Sinking=150;   // Time the arm takes to slide back into the sea, 3 seconds.
        public const int Rise=150;      // Time to lift the boat clear of the water, 3 seconds.
        public const int Lift=200;      // The same with the moment she hangs there, 4 seconds. The last chance to take hold.
        public const int Flight=500;    // Time in the air, 10 seconds.
        public const int Calm=4500;     // Quiet time after it, 90 seconds.
        public const int Pop=125;       // Work on one sucker by one person, 2.5 seconds. Two people on one patch halve it.
        public const int Slip=2;        // Ticks of work lost per tick while nobody pries.
        public const int FirstLeak=750,NextLeak=1500; // When the port and the starboard seam open, 15 and 30 seconds into the grip.
        public const int Brim=2500;     // Water that can be in her while it holds her up and in the quiet time after it, units of Bilge. That is half of what sinks her.
        public const int Lost=50;       // How long somebody who held on still counts as holding on while no word comes from their computer, 1 second.
        public const int Welcome=150;   // Time for somebody who joins in the air to take hold, 3 seconds.
        public const int Squeeze=500;   // The arm presses both sides of the hull again this often, every 10 seconds.
        public const float First=1100000,More=300000; // Joules of its first press on a side and of each one after. They bend her about .17 m at once and .4 m by the end.
        public const float Bottom=110000; // Joules of each of the three dents in the bottom when she lands, about .16 m deep.
        public const float Groove=1.7f; // Half the length of the groove the arm leaves up and down the side, metres.
        public const float Flee=60;     // Get this far from where the warning came and it loses her, metres.
        public const float High=7;      // How far it lifts her, metres.
        public const float Sight=25000; // How far everybody sees in the flight, metres. From its top, 130 m up, the flat sea needs 20.6 km to reach the horizon of the round sky behind it.
        public const float Farthest=450,Step=50; // Longest throw, and how much shorter it tries when no water there is deep enough, metres.
        public const float Room=40;     // Water this far round the landing place must be deep too, metres.
        public const float Deep=12;     // Depth she needs to land in, metres.
        public const float Berth=150;   // She never lands closer to the pier than this, metres.
        public const float Splash=6,Glide=8; // Speed down and speed ahead with which she meets the water again, m/s. The rest of it is lost in the splash.
        public const float Kick=3;      // How much faster than the boat somebody who let go flies up and out, m/s. They come down about 30 m from her.
        public const float Reach=2;     // How close to the middle of a patch's place on deck a person must stand to pry, metres.
        public const int Most=3;        // Patches of suckers there can be.
        public const float Along=-5.55f; // Where the arm crosses the deck, deck Z in metres: the open part between the shelter's roof and the trawl winch.

        // Where a patch is. 1: at the starboard rail. -1: at the port rail. 0: over the middle of the deck.
        public static int Side(int patch)=>patch==0?1:patch==1?-1:0;
        public static V Stand(int patch)=>new V(Side(patch)*2.1f,0,Along+.6f); // Middle of the place to pry from, just forward of the arm, deck metres.
        // Patches and suckers on each, for this many players. Alone it is half a minute of work, and a big crew has to share it out.
        public static (int Patches,int Suckers) Size(int players)=>players<2?(2,6):players<4?(2,10):(3,12);

        public KrakenStage Stage;
        public byte Each;               // Suckers every patch began with.
        public byte Prying;             // Crew slots that pry in this tick, a bit each.
        public KrakenPatch A,B,C;       // The patches, as Side counts them. One this crew is too small for has 0 suckers.
        public int Left;                // Time left in this stage.
        public V From;                  // Where the warning came, then where it holds her, then where the lift began: the deck's middle.
        public Q Turn;                  // How she lay when the lift began.
        public V Way;                   // Direction of the throw, flat and one metre long.
        public float Far;               // Length of the throw, metres.

        public KrakenPatch this[int patch]
        {
            get=>patch==0?A:patch==1?B:C;
            set{if(patch==0)A=value;else if(patch==1)B=value;else C=value;}
        }
        public int Suckers=>A.Left+B.Left+C.Left;                        // Still stuck, on the whole arm.
        public bool Here=>Stage!=KrakenStage.Away && Stage!=KrakenStage.Over; // It is about, or on the boat.
        public bool Busy=>Here || Stage==KrakenStage.Over && Left>0;      // The same with the quiet time after it. Other threats stay away.
        public bool Carries=>Stage==KrakenStage.Lift || Stage==KrakenStage.Flight; // It moves the boat, not the sea. Nothing may go from her into the sea then.
        public int Aloft=>Stage==KrakenStage.Lift?Lift-Left:Stage==KrakenStage.Flight?Lift+Flight-Left:0; // Ticks since the lift began.

        // Patch that a person at p can pry at, or -1. That is the nearest one with suckers left. p: deck metres.
        public int At(V p)
        {
            if(Stage!=KrakenStage.Grip || p.Y<-1)return -1; // Not from the hold.
            int near=-1;float best=Reach;        // The nearest so far, and how far off it is, metres.
            for(int i=0;i<Most;i++)
            {
                float off=V.Distance(new V(p.X,0,p.Z),Stand(i));
                if(this[i].Left>0 && off<=best){near=i;best=off;}
            }
            return near;
        }
        // Whether the throw takes this person off the boat. Not from the wheel, the wheelhouse or the hold, and not while they hold on.
        public static bool Throws(Sailor s)=>s.Id!=0 && s.Local && !(s.Mode is Mode.Helm or Mode.Ghost or Mode.Climbing) &&
            !Danger.InCabin(s.Pos) && !(s.Mode==Mode.Deck && s.Braced!=0);
        static float Ease(float t){t=Math.Clamp(t,0,1);return t*t*(3-2*t);}
        // Where the boat is this many ticks after the lift began, and how she lies. The whole move is worked out ahead, so it always ends upright in deep water.
        public (V Place,Q Turn) Path(float ticks)
        {
            var ahead=V.Transform(V.UnitZ,Turn);
            float heading=MathF.Atan2(ahead.X,ahead.Z);                  // The way she pointed when it took hold, radians.
            V top=From+V.UnitY*High;                                     // Where she hangs.
            if(ticks<=Lift)
                return (V.Lerp(From,top,Ease(ticks/Rise)),Q.Slerp(Turn,Q.CreateFromYawPitchRoll(heading,0,0),Ease(ticks/Rise)));
            float whole=Flight*Motor.Dt,t=Math.Min(whole,(ticks-Lift)*Motor.Dt),u=t/whole; // Seconds of the flight in all and so far, and the share.
            float fall=Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float)-top.Y;          // From there to floating, metres. Below zero.
            float up=fall/whole+.5f*9.81f*whole;                                           // Speed upward at the throw, m/s.
            V at=top+Way*(Far*u)+V.UnitY*(up*t-.5f*9.81f*t*t);
            // One flat turn, with the bow up first and a slow roll to both sides. All of it has died away when she lands.
            return (at,Q.CreateFromYawPitchRoll(heading+2*MathF.PI*Ease(u),-.35f*MathF.Sin(MathF.PI*u),.45f*MathF.Sin(2*MathF.PI*u)));
        }
        // Her speed there, m/s.
        public V Speed(float ticks)=>(Path(ticks+.5f).Place-Path(ticks-.5f).Place)/Motor.Dt;
    }

    public sealed partial class Watch
    {
        // Host only. Reset clears it.
        public Kraken Kraken;
        // By crew slot. pries: the left button belongs to the suckers, until they let go of it. held: their last word was that they hold on.
        readonly bool[] pries=new bool[6],held=new bool[6];
        readonly int[] silent=new int[6];            // Ticks since that word, up to Kraken.Lost.
        readonly int[] welcome=new int[6];           // Ticks for which the throw still spares somebody who has just joined.
        readonly Command[] sorted=new Command[6];    // What everybody presses, as the rest of the game sees it.

        void ForgetHands(int i){pries[i]=held[i]=false;silent[i]=welcome[i]=0;} // Somebody else gets crew slot i.
        // First thing in a tick. inputs: what everybody presses, by crew slot. It is not changed, because the kraken reads it later.
        // Returns the same for the rest of the game: without the button that pries, so that no gear works on it too,
        // and with the brace of whoever held on when their messages stopped a moment ago.
        Command[] SortHands(Command[] inputs)
        {
            for(int i=0;i<6;i++)
            {
                var c=inputs[i];
                bool down=c.Has(Buttons.Reel);
                if(c.Seq>0){silent[i]=0;held[i]=c.Has(Buttons.Brace);pries[i]&=down;}
                else if(silent[i]<Kraken.Lost)silent[i]++; // Seq 0: no message came. That isn't letting go.
                if(down && CanPry(Crew[i],Box,Line,Fishing) && Kraken.At(Crew[i].Pos)>=0)pries[i]=true;
                if(pries[i])c.Keys&=~Buttons.Reel;
                if(Kraken.Carries && held[i] && silent[i]<Kraken.Lost)c.Keys|=Buttons.Brace;
                sorted[i]=c;
            }
            return sorted;
        }
        // Host. Brings it up under the boat. hull: the boat now. False when she can't be grabbed or thrown from here, or other trouble is here or due before it is all over.
        // shortcut: only a drill calls this. Add one attack a day when contracts call it.
        public bool CallKraken(Frame hull)
        {
            const int whole=Kraken.Warning+Kraken.Hold+Kraken.Lift+Kraken.Flight+Kraken.Calm; // Ticks of the longest visit and the quiet time after it.
            if(Deck.Boat!=Boat.BlueHeron || Kraken.Busy || Risk.End!=Loss.None || Aground || Held || Towed ||
                Threat.Stage is ThreatStage.Warning or ThreatStage.Attack || Risk.Alert || Risk.Storm || Risk.Water.Holes!=0 ||
                SquallDue(hull,whole) || Aim(hull).Far==0)return false;
            Kraken=new Kraken{Stage=KrakenStage.Warning,Left=Kraken.Warning,From=hull.Origin};
            return true;
        }
        // One tick, after the crew has moved. f: the boat now.
        void StepKraken(Command[] inputs,Frame f)
        {
            ref var k=ref Kraken;
            bool ended=k.Left==0;   // The last tick was the last of this stage.
            k.Prying=0;
            if(k.Left>0)k.Left--;
            for(int i=0;i<6;i++)if(welcome[i]>0)welcome[i]--;
            switch(k.Stage)
            {
                case KrakenStage.Warning:
                    if(Inlet.Range(f.Origin,k.From)>Kraken.Flee || Held || Towed)k=new Kraken{Stage=KrakenStage.Over}; // It never touched her, so no quiet time is owed.
                    else if(k.Left==0)Seize(f);
                    break;
                case KrakenStage.Grip:
                    Pry(inputs);Press();
                    // Dug into the bottom or on the launch's line she can't be thrown: that would pull her right back.
                    if(k.Suckers==0 || Held || Towed){k.Stage=KrakenStage.Leaving;k.Left=Kraken.Sinking;}
                    else if(k.Left==0)PickUp(f);
                    break;
                case KrakenStage.Leaving:
                    if(k.Left==0){k.Stage=KrakenStage.Over;k.Left=Kraken.Calm;}
                    break;
                case KrakenStage.Lift:
                    if(k.Left==0){k.Stage=KrakenStage.Flight;k.Left=Kraken.Flight;}
                    break;
                case KrakenStage.Flight:
                    if(ended)TouchDown();else Fling(f); // Not before the boat has been at the very end of the path.
                    break;
            }
            if(k.Busy && k.Stage!=KrakenStage.Warning)KeepAfloat();
        }
        // The arm comes over the boat.
        void Seize(Frame f)
        {
            var (patches,each)=Kraken.Size(Living);
            Kraken.Stage=KrakenStage.Grip;Kraken.Left=Kraken.Hold;Kraken.From=f.Origin;Kraken.Each=(byte)each;
            for(int i=0;i<Kraken.Most;i++)Kraken[i]=new KrakenPatch{Left=(byte)(i<patches?each:0)};
        }
        // Everybody who holds the button beside a patch works on its next sucker. SortHands has decided whose button it is, before they moved.
        // shortcut: the gaff is in their hands as soon as they pry, add a rack to take it from when fetching it should cost time
        void Pry(Command[] inputs)
        {
            Span<int> hands=stackalloc int[Kraken.Most]; // People at each patch.
            hands.Clear();
            for(int i=0;i<6;i++)
            {
                int patch=pries[i] && inputs[i].Has(Buttons.Reel) && CanPry(Crew[i],Box,Line,Fishing)?Kraken.At(Crew[i].Pos):-1;
                if(patch<0)continue;
                hands[patch]++;Kraken.Prying|=(byte)(1<<i);
            }
            for(int i=0;i<Kraken.Most;i++)
            {
                var patch=Kraken[i];
                if(patch.Left==0)continue;
                int work=hands[i]>0?patch.Pried+hands[i]:Math.Max(0,patch.Pried-Kraken.Slip); // Left half done, it sticks again.
                if(work>=Kraken.Pop){patch.Left--;work=0;}
                patch.Pried=(byte)work;Kraken[i]=patch;
            }
        }
        // Their hands are free for the gaff. box, line, fish: the ballast crate, the life ring and the rods.
        public static bool CanPry(Sailor s,Tote box,Ring line,Fishery fish)=>
            CrewRules.Available(s,box.Owner,line.User) && s.Hands==HandPose.Idle && s.Patch==0 && !fish.Busy(s.Id);
        // The arm bends both sides of the hull a little more, but not where its suckers are off. The seams give way by the clock.
        void Press()
        {
            int age=Kraken.Hold-Kraken.Left; // Ticks it has held her, 1 at first.
            if(age%Kraken.Squeeze==1)
                for(int i=0;i<Kraken.Most;i++)
                {
                    int side=Kraken.Side(i);
                    if(side!=0 && Kraken[i].Left>0)
                        Blows.Add(new HullHit(new V(side*3.45f,-.3f,Kraken.Along),new V(-side,0,0),age==1?Kraken.First:Kraken.More,Kraken.Groove));
                }
            if(Risk.Enabled==0 || Risk.End!=Loss.None)return;
            if(age==Kraken.FirstLeak)Risk.Water.Holes|=Bilge.Port;
            if(age==Kraken.NextLeak)Risk.Water.Holes|=Bilge.Starboard;
        }
        // The arm holds her up, so she can't sink before it lets go or lifts her. Nor in the quiet time after it, or she would be
        // gone before those it threw off her are back on deck to patch her.
        void KeepAfloat()
        {
            for(int over=Risk.Water.Total-Kraken.Brim;over>0;over--)
                if(Risk.Water.Left>Risk.Water.Right)Risk.Water.Left--;else Risk.Water.Right--;
        }
        // Too slow. Whatever ties her to the sea is gone, and the way of the throw is settled.
        void PickUp(Frame f)
        {
            var (way,far)=Aim(f);
            if(far==0){Kraken.Stage=KrakenStage.Leaving;Kraken.Left=Kraken.Sinking;return;} // Nowhere safe to come down, so it lets her go.
            Kraken.Stage=KrakenStage.Lift;Kraken.Left=Kraken.Lift;Kraken.From=f.Origin;Kraken.Turn=f.Rotation;Kraken.Way=way;Kraken.Far=far;
            Risk.Water.Holes=0;Risk.Water.Left=Risk.Water.Right=0;Risk.Water.Critical=0; // It all runs out of her in the air. The seams open again when she lands.
            RaiseAnchor();DropPath(PathEnd.Stopped);Throttle=Rudder=0;Risk.Auto=0;
            if(Junk.Phase is JunkPhase.Thrown or JunkPhase.Hooked)ClearJunk(SeaJunk.Rest); // The hook's rope parts too.
            for(int i=0;i<6;i++) // Whoever hangs on a line behind her swims, because it parts. Whoever trails a lure steps back from the rail.
            {
                ref var s=ref Crew[i];
                if(s.Id!=0 && s.Mode==Mode.Trail)s.Board(s.Pos);
                if(s.Id==0 || !(s.Mode is Mode.Towed or Mode.Ski))continue;
                Release(s.Id);
                if(s.Mode==Mode.Ski){s.Pos=Ski.World(f,s.Pos);Ski.Off(ref s);}
                s.Mode=Mode.Swim;s.Revision++;
            }
            if(Line.State!=RingMode.Held)Line=default;
            Ship?.Shaken(Grounds);
        }
        // The farthest throw from f that ends in deep open water: its direction, and its length in metres. That is 0 when there is none.
        // It starts looking in another direction every trip.
        (V Way,float Far) Aim(Frame f)
        {
            const int ways=16;                           // Directions to try.
            float first=(uint)Fishing.TripSeed%ways;     // Which one comes first.
            for(float far=Kraken.Farthest;far>0;far-=Kraken.Step)
                for(int i=0;i<ways;i++)
                {
                    float angle=(first+i)*2*MathF.PI/ways;
                    var way=new V(MathF.Sin(angle),0,MathF.Cos(angle));
                    if(Safe(Fishery.Flat(f.Origin)+way*far))return (way,far);
                }
            return default;
        }
        // She can come down at p: deep water all round, away from the pier, shores, reefs and the edge of the map.
        bool Safe(V p)
        {
            if(Inlet.Range(p,Harbor.Berth)<Kraken.Berth || Region.Coast!=null && Region.Coast(p)<Kraken.Room || Region.Bare!=null && Region.Bare(p)<Kraken.Room)return false;
            if(Bottom(p)<Kraken.Deep)return false;
            for(int i=0;i<8;i++)
            {
                float angle=i*MathF.PI/4;
                if(Bottom(p+new V(MathF.Sin(angle),0,MathF.Cos(angle))*Kraken.Room)<Kraken.Deep)return false;
            }
            return true;
        }
        // She is in the air. Whoever is on the open deck and doesn't hold on flies beside her. They swim where they come down,
        // and are back on deck after the usual 35 seconds. The wheel, the wheelhouse and the hold are safe.
        // f: the boat now.
        void Fling(Frame f)
        {
            V speed=Kraken.Speed(Kraken.Aloft-.5f); // Hers in this tick, m/s. The hull is still where the last one left it.
            for(int i=0;i<6;i++)
            {
                ref var s=ref Crew[i];
                if(!Kraken.Throws(s) || welcome[i]>0)continue;
                Release(s.Id);
                if(s.Mode!=Mode.Deck)s.Board(s.Mode==Mode.Lookout?Lookout.Foot:s.Pos); // Down, staggering, carried, on the roof or on a trail line.
                V side=V.Transform(new V(s.Pos.X<0?-1:1,0,0),f.Rotation); // Out over the nearer rail.
                s.Pos=f.World(s.Pos);
                s.Velocity=speed+Fishery.Flat(side)*Kraken.Kick+V.UnitY*Kraken.Kick;
                s.Mode=Mode.Air;s.Thrown=0;s.Revision++;
            }
        }
        // Back in the water, bottom pushed in and both seams open.
        void TouchDown()
        {
            Kraken=new Kraken{Stage=KrakenStage.Over,Left=Kraken.Calm};
            for(int i=-1;i<=1;i++) // Shallow, because the floor of the hold is just above the bottom.
                Blows.Add(new HullHit(new V(0,Hydro.HeronKeel,i*3.5f),V.UnitY,Kraken.Bottom));
            if(Risk.Enabled!=0 && Risk.End==Loss.None)Risk.Water.Holes=Bilge.Port|Bilge.Starboard;
            for(int i=0;i<6;i++)
                if(Crew[i].Id!=0 && Crew[i].Mode==Mode.Deck && Crew[i].Braced==0){Release(Crew[i].Id);Crew[i].KnockDown();}
        }
    }
}
