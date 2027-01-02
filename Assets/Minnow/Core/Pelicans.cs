using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What one pelican does. Away: sits at its own place. Come: flies from there to the boat. Circle: goes round over the boat.
    // Dive: comes down to the deck. Grab: stands on deck and pulls at a fish. Rise: back up, with a fish or slapped. Home: back to its place.
    public enum PelicanAct : byte { Away, Come, Circle, Dive, Grab, Rise, Home }
    // None: nothing yet on this trip. Called: the test menu wants one at the next sale. Here: it goes on. Over: done for this trip.
    // Refused: done too, but the sale did not go through after it, so the crew has to ask again.
    public enum RaidStage : byte { None, Called, Here, Over, Refused }

    // One bird of the raid.
    public struct Pelican
    {
        public PelicanAct Act;
        public byte Nerve;              // Slaps until it gives up and flies home.
        public byte By;                 // Crew slot of whoever slapped it last, plus 1. 0: nobody yet.
        public MarketFish Fish;         // The fish in its bill. 0: none.
        public int Left;                // Ticks left of this act.
        public V Spot;                  // Where it lands, or took off from, deck metres.
    }

    // The secret minigame: on some trips the pelicans of the harbor go for the catch when the crew starts to sell it. Each one that
    // stands on deck long enough flies off with a fish, which is then missing from the sale. A slap sends it back up.
    // Host only. Guests get copies. Times are ticks, 50 a second. V is in deck metres unless it says world metres.
    // The numbers are Claude's first guesses. Guide with every name and value: Docs/Pelicans.md.
    public struct PelicanRaid
    {
        public const int Most=6;        // Pelicans there can be.
        public const int Long=2250;     // Time in which they come down, 45 seconds.
        public const int Coming=150;    // Flight from their places to the boat, 3 seconds. Going home takes the same.
        public const int Diving=90;     // Way down to the deck, 1.8 seconds. This is the crew's warning.
        public const int Grabbing=100;  // Time on deck until it has a fish, 2 seconds.
        public const int Rising=125;    // Way back up, 2.5 seconds.
        public const int Soonest=50,Latest=200; // Shortest and longest time over the boat between two dives, 1 to 4 seconds.
        public const int Pause=Coming;  // Time between the end and the receipt, so that the last bird gets home and everybody can read what they took.
        public const int Told=400;      // Time for which the crew reads that the sale did not go through, 8 seconds.
        public const int Late=20;       // Ticks before it lands in which a slap already hits it.
        public const int Nerves=3;      // Slaps one pelican takes before it gives up.
        public const int Share=5;       // They never take more than one in this many of the fish they could take.
        public const int Least=8;       // Fewest such fish that are worth a raid.
        public const int Odds=3;        // One trip in this many has a raid.
        public const int Spare=Long+1500; // Ticks the day must still have, so that no raid makes a sale late. Every bird is home well within the 30 seconds after Long.
        public const float Reach=1.7f;  // How near a person must be to slap one, metres.
        public const float Room=2.2f;   // They land at least this far from everybody where they can, metres.

        public RaidStage Stage;
        public int Left;                // Ticks in which new dives can still come. When it is over: ticks until the sale goes through. Refused: ticks for which the crew is still told.
        public int Age;                 // Ticks since it began. Turns the birds round the boat.
        public int Stolen,Limit;        // Fish they have, and the most they take.
        public Pelican A,B,C,D,E,F;     // The birds, in the order of BirdLife.Roost.
        public Pelican this[int i]
        {
            get=>i==0?A:i==1?B:i==2?C:i==3?D:i==4?E:F;
            set{if(i==0)A=value;else if(i==1)B=value;else if(i==2)C=value;else if(i==3)D=value;else if(i==4)E=value;else F=value;}
        }
        public bool Here=>Stage==RaidStage.Here;                        // They are after the fish.
        public bool Busy=>Here || Stage==RaidStage.Over && Left>0;      // The same with the pause after it. The sale waits.

        // Whether the pelicans of this trip are after the catch. seed: the trip's, 0 in port. Everybody can work it out, so nobody has to send it.
        public static bool Due(int seed)=>seed!=0 && unchecked((uint)seed*0x9e3779b1u>>16)%Odds==0;
        // Birds for this many players.
        public static int Size(int players)=>Math.Clamp(players+2,3,Most);

        // Open, flat places on each deck with nothing overhead. PelicanLandings checks them.
        static readonly V[] tin={new V(1.3f,0,-4.6f),new V(0,0,-4.3f),new V(1.4f,0,-3.1f),new V(-.2f,0,-2.9f),new V(-1.3f,0,-1.5f),new V(.8f,0,-1.7f),new V(1.4f,0,-.3f),new V(-.4f,0,-.4f)};
        static readonly V[] heron={new V(1,0,-8.1f),new V(2.2f,0,-7.3f),new V(.2f,0,-6.4f),new V(1.6f,0,-6),new V(-2.5f,0,-5.7f),new V(.4f,0,-4.9f),new V(2.2f,0,-4.7f)};
        static readonly V[] northbound={new V(-2.6f,0,3),new V(-1,0,3.1f),new V(.9f,0,3.5f),new V(-2.4f,0,4.8f),new V(.2f,0,5.4f),new V(-3.4f,0,6.6f),new V(-1.2f,0,7.3f),new V(.6f,0,7.8f)};
        public static V[] Landings=>Deck.Pick(tin,heron,northbound);

        // The pelican that a person at p, deck metres, can slap now, or -1.
        public int At(V p)
        {
            if(!Here)return -1;
            int near=-1;float best=Reach;   // The nearest so far, and how far off it is, metres.
            for(int i=0;i<Most;i++)
            {
                var b=this[i];float off=V.Distance(p,b.Spot);
                if((b.Act==PelicanAct.Grab || b.Act==PelicanAct.Dive && b.Left<=Late) && off<=best){near=i;best=off;}
            }
            return near;
        }

        static float Ease(float t){t=Math.Clamp(t,0,1);return t*t*(3-2*t);}
        // Bird i to draw. late: ticks since this copy was made. hull: the boat. roost: its own place, world metres. id: its number among the birds.
        public Sighting Show(int i,float late,Frame hull,V roost,int id)
        {
            var b=this[i];float age=Age;
            // Place at a moment. t: ticks from this copy.
            V Place(float t)
            {
                float a=i*2*PI/Most+.013f*(age+t),r=Deck.Pick(9f,12f,17f);  // Bearing from the boat, and the width of the circle. Radians, metres.
                V ring=hull.Origin+new V(r*Sin(a),Deck.Pick(6f,9f,14f)+i%3*1.2f,r*Cos(a)),deck=hull.World(b.Spot+V.UnitY*(.13f*BirdType.Of(BirdKind.BrownPelican).Length));
                float left=b.Left-t;                                         // Ticks left of its act then.
                // Between the deck and the circle it is over the open middle of the boat before it is low. down: 0 up, 1 on deck.
                V Swoop(float down){V at=V.Lerp(ring,deck,Ease(down*1.3f));at.Y=ring.Y+(deck.Y-ring.Y)*Ease(down*1.4f-.4f);return at;}
                return b.Act switch
                {
                    PelicanAct.Come=>V.Lerp(roost,ring,Ease(1-left/Coming)),
                    PelicanAct.Home=>V.Lerp(ring,roost,Ease(1-left/Coming)),
                    PelicanAct.Dive=>Swoop(1-left/Diving),
                    PelicanAct.Rise=>Swoop(left/Rising),
                    PelicanAct.Grab=>deck,
                    PelicanAct.Away=>roost,
                    _=>ring
                };
            }
            V now=Place(late),way=Place(late+2)-now;                          // Two ticks on, to see where it is going.
            bool stands=b.Act==PelicanAct.Grab;                               // On deck, wings folded.
            float climb=way.Y;way.Y=0;                                        // Up or down between those two moments, metres.
            // Close to the deck it moves straight up or down, so there it looks the way it comes in, or goes out. The screens turn it gently, see ShowPelicans.
            if(stands || b.Act is PelicanAct.Dive or PelicanAct.Rise)
            {
                var spot=hull.World(b.Spot);float a=i*2*PI/Most+.013f*(age+late); // Bearing of the circle, as above.
                way=Fishery.Flat(spot-hull.Origin)-20*new V(Sin(a),0,Cos(a));
                way=V.Normalize(b.Act==PelicanAct.Rise?-way:way)*.15f;         // About as far as it moves in two ticks.
            }
            if(way.LengthSquared()<1e-6f)way=V.UnitZ*.1f;                     // It has not set off yet.
            way.Y=stands?0:Math.Clamp(climb,-.7f*way.Length(),.7f*way.Length()); // Never straight up or down.
            float wing=b.Act==PelicanAct.Dive?.55f:b.Act==PelicanAct.Circle?.12f+.1f*Sin(.05f*(age+late)+i):.1f+.6f*Sin(2*PI*.04f*(age+late)+i); // Two beats a second, held up on the way down.
            return new Sighting(id,BirdKind.BrownPelican,false,false,now,V.Normalize(way),b.Act==PelicanAct.Circle?.3f:0,wing,stands);
        }
    }

    public sealed partial class Watch
    {
        // Host only. Reset clears it.
        public PelicanRaid Raid;
        Random raidDice;                    // Chooses when and where they land.

        // A leak, water in the boat or a squall about to hit. The sale must not wait then, because a boat that sinks is paid nothing.
        bool Threatened=>Risk.End!=Loss.None || Risk.Water.Holes!=0 || Risk.Water.Total>0 || Risk.Alert;
        // The sale did not go through after the raid.
        public void RefuseSale(){Raid.Stage=RaidStage.Refused;Raid.Left=PelicanRaid.Told;}
        // The crew starts to sell. fish: how many of those aboard a pelican could take. False: no raid, so the sale goes on. One raid a trip.
        public bool StartRaid(int fish)
        {
            if(Raid.Stage>RaidStage.Called || Threatened || fish<PelicanRaid.Least)return false;
            int players=0;                  // People aboard. The hired deckhand doesn't slap pelicans.
            foreach(var s in Crew)if(s.Player && s.Mode!=Mode.Ghost)players++;
            raidDice=new Random(Fishing.TripSeed);
            Raid=new PelicanRaid{Stage=RaidStage.Here,Left=PelicanRaid.Long,Limit=fish/PelicanRaid.Share};
            for(int i=0;i<PelicanRaid.Size(players);i++)
                Raid[i]=new Pelican{Act=PelicanAct.Come,Nerve=PelicanRaid.Nerves,Left=PelicanRaid.Coming+i*40}; // One after another.
            return true;
        }
        // Once per tick. steal: takes one fish out of the boat and says which, 0 when there is none to take. True once, when the sale may go through.
        public bool StepRaid(Func<MarketFish> steal)
        {
            if(Raid.Stage==RaidStage.Refused && Raid.Left>0)Raid.Left--;
            if(!Raid.Busy)return false;
            if(Threatened){Raid.Stage=RaidStage.Over;Raid.Left=0;return true;}
            Raid.Age++;if(Raid.Left>0)Raid.Left--;
            bool busy=false;                // A bird is still at the boat.
            for(int i=0;i<PelicanRaid.Most;i++)
            {
                var b=Raid[i];
                if(b.Act==PelicanAct.Away)continue;
                bool full=Raid.Stolen>=Raid.Limit,last=full || Raid.Left<PelicanRaid.Diving+PelicanRaid.Grabbing; // They have enough. There is no time for one more dive.
                if(--b.Left<=0 || b.Act==PelicanAct.Circle && last)switch(b.Act)
                {
                    case PelicanAct.Come:case PelicanAct.Rise:
                        b.Fish=0;           // Swallowed.
                        b.Act=b.Nerve==0?PelicanAct.Home:PelicanAct.Circle;
                        b.Left=b.Nerve==0?PelicanRaid.Coming:raidDice.Next(PelicanRaid.Soonest,PelicanRaid.Latest+1);break;
                    case PelicanAct.Circle when last:b.Act=PelicanAct.Home;b.Left=PelicanRaid.Coming;break;
                    case PelicanAct.Circle:b.Spot=Landing();b.Act=PelicanAct.Dive;b.Left=PelicanRaid.Diving;break;
                    case PelicanAct.Dive:b.Act=PelicanAct.Grab;b.Left=PelicanRaid.Grabbing;break;
                    case PelicanAct.Grab:
                        if(!full && (b.Fish=steal())!=0)Raid.Stolen++;
                        b.Act=PelicanAct.Rise;b.Left=PelicanRaid.Rising;break;
                    default:b.Act=PelicanAct.Away;break;
                }
                busy|=b.Act!=PelicanAct.Away && b.Act!=PelicanAct.Home;
                Raid[i]=b;
            }
            if(!Raid.Here)return Raid.Left==0;
            if(!busy){Raid.Stage=RaidStage.Over;Raid.Left=PelicanRaid.Pause;}
            return false;
        }
        // A free place on deck, away from everybody. The one farthest from them when all are near somebody.
        V Landing()
        {
            var places=PelicanRaid.Landings;int from=raidDice.Next(places.Length);
            V best=places[from];float most=-1; // The best so far, and how far it is from the nearest person, metres.
            for(int n=0;n<places.Length;n++)
            {
                V p=places[(from+n)%places.Length];float gap=99; // gap: to the nearest person, metres.
                bool taken=false;           // Another pelican is there or on its way.
                for(int i=0;i<PelicanRaid.Most;i++)taken|=Raid[i].Act is PelicanAct.Dive or PelicanAct.Grab && Raid[i].Spot==p;
                if(taken)continue;
                foreach(var s in Crew)if(s.Id!=0 && s.Mode==Mode.Deck)gap=Math.Min(gap,V.Distance(p,s.Pos));
                if(gap>=PelicanRaid.Room)return p;
                if(gap>most){most=gap;best=p;}
            }
            return best;
        }
        // Held down for work: hauling at a rail, scooping, the intake's hook and more. Whoever holds one has no hand free, even with nothing in it.
        const Buttons Working=Buttons.Reel|Buttons.Work; // Not Ease: that is the right button, which slaps.
        /// <summary>Whether person s in crew slot i has a hand free for a slap. The host asks with the game as it is, the key and the prompt with what
        /// their computer last heard. input: their last command. fish, tote, ring: the rods, and who has the tote and the life ring. slap: the round of
        /// rock paper scissors. harpooner: crew slot with the shark harpoon, counted from 1. winch: who works the net's winch. line: they work the
        /// longline, see Set.Working. haul to gill: see GearInHand.</summary>
        public static bool CanSwat(Sailor s,int i,Command input,Fishery fish,ulong tote,ulong ring,SlapRound slap,byte harpooner,ulong winch,bool line,
            HaulState haul,SquidState squid,TunaState tuna,GillState gill)=>
            s.Id!=0 && s.Mode==Mode.Deck && s.Thrown==0 && s.Patch==0 && SlapRound.Free(s,fish,tote,ring) && !(slap.Planted && slap.Has(s.Id)) &&
            (input.Keys&Working)==0 && input.Panel==0 && harpooner!=i+1 && winch!=s.Id && !line && !GearInHand(i,haul,squid,tuna,gill);
        /// <summary>Whether crew slot i holds something of Tin Minnow's gear: fish, a line, a lamp or a harpoon. haul to gill: the kits as every
        /// computer knows them, null when not aboard. The longline answers for itself, see Set.Working.</summary>
        public static bool GearInHand(int i,HaulState haul,SquidState squid,TunaState tuna,GillState gill)=>
            haul!=null && haul.Held[i]>0 ||
            squid!=null && (squid.Held[i]>0 || squid.LampHand==i+1 || squid.LineOf(i)>=0) ||
            tuna!=null && (tuna.Winds(i) || tuna.Hauls(i) || tuna.HasIce(i) || tuna.Harpooner==i+1 || tuna.Gaffer==i+1) ||
            gill!=null && gill.Held(i,out _)>0;
        // The person in crew slot i slaps the pelican beside them. False when there is none, or no hand is free. The rest as in CanSwat.
        public bool Swat(int i,Command input=default,bool line=false,HaulState haul=null,SquidState squid=null,TunaState tuna=null,GillState gill=null)
        {
            int n=i<0 || !CanSwat(Crew[i],i,input,Fishing,Box.Owner,Line.User,Slap,Threat.Harpooner,NetRig?.Owner??0,line,haul,squid,tuna,gill)?-1:Raid.At(Crew[i].Pos);
            if(n<0)return false;
            var b=Raid[n];
            b.Act=PelicanAct.Rise;b.Left=PelicanRaid.Rising;b.Nerve--;b.By=(byte)(i+1);
            Raid[n]=b;
            return true;
        }
    }

    public sealed partial class Payday
    {
        /// <summary>Fish aboard that pelicans can carry off: from closed boxes, and not a tuna, a halibut, live crab or the last one of a box.</summary>
        public int Loot(Fishery fishing)=>(hold?.Loot??0)+fishing.Hold.Loot;
        /// <summary>A pelican takes one fish out of a box, which is then missing from the sale. rod: what the rods catch here. Returns the fish, 0 for none.</summary>
        public MarketFish Steal(ref Fishery fishing,MarketFish rod)
        {
            if(Frozen || Book.Stage!=TripStage.Sailing)return 0;
            var fish=hold?.Steal()??0;
            if(fish==0)return fishing.Hold.Steal()?rod:0;
            Restow(ref fishing);
            return fish;
        }
    }
}
