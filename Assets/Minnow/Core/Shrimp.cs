using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow
{
    // Shrimp mud inside a day's run. Public habitat, like the cod and herring grounds.
    // shortcut: all of them lie in Gull Inlet, give each ground a region before shrimp opens anywhere else
    public readonly struct ShrimpGround
    {
        // Same number as MarketFish.Shrimp. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Kind=(StockKind)7;
        public readonly string Name; // Shown on the job chart.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Scoops of shrimp on it each new day, at most 32. Trial value.
        ShrimpGround(string name,float x,float z,int stock){Name=name;Point=new V(x,0,z);Stock=stock;}
        public const float Width=14;  // Metres the shrimp may wander from the middle.
        public const float Radius=16; // Size of the patch, metres.
        public static readonly ShrimpGround[] All={ // Open water with 18 to 30 m of even bottom.
            new ShrimpGround("Near mud",110,110,28),
            new ShrimpGround("South mud",180,-160,28),
            new ShrimpGround("East mud",260,-30,32),
            new ShrimpGround("Far south mud",80,-330,32),
            new ShrimpGround("North mud",200,260,32)};
        public static bool Here=>Region.Now.Id==RegionId.GullInlet; // The grounds are in the water the boat sails.
    }
}

namespace Minnow.Heron
{
    // A crab or small fish among the shrimp on the sorting table.
    public struct Stray
    {
        public bool On;          // Still aboard.
        public bool Crab;        // Otherwise a small fish.
        public F At,Speed;       // Its middle, and metres a second. Guests do not know the speed.
        public float Yaw;        // Way its claws or nose point, radians from forward.
        public int Seat;         // Crew slot of whoever holds it, -1 when nobody does.
        public int Air;          // Ticks it still flies after a flick. Only then does it clear the rim.
        public int Held;         // Ticks in somebody's hand. Host only.
    }

    // The sorting table when shrimp lies on it. One box at a time: the crew grabs every crab and small fish with the mouse
    // and flicks it over the port side. What is left is clean shrimp. HeronShip brings the next box.
    // The hand is where the player looks, so this needs no messages of its own. Only the host runs Step.
    // Every number marked "trial" is an assumption.
    public sealed class ShrimpTable
    {
        public const int Most=4;                       // Strays in one box, one for each scoop.
        public const float Top=.99f;                   // Height of the table above the deck, metres. Measured on the boat's model, like its rim.
        public const float Left=-2.86f,Right=-1.84f,Aft=4.48f,Fore=5.66f; // Its rim. What crosses Left goes over the bulwark.
        const float sea=-3.6f;                         // Outside the port bulwark.
        public const float Eye=1.63f;                  // Eyes above the feet, metres.
        public const float Over=.06f;                  // Height of the hand and the strays above the table, metres. What the crosshair is on is what you grab.
        const float reach=2.3f;                        // Farthest the hand goes from the feet, metres.
        const float grab=.17f;                         // A stray this close to the hand can be taken, metres. Trial.
        const float flick=1.1f;                        // Slowest hand that throws, metres a second. Trial.
        const float room=.3f,crawl=.5f;                // A loose crab keeps this far from the rim on every side but the players', so a hand fits behind it. Metres, and metres a second. Trial.
        const int nipTicks=60,patience=125;            // How long a pinched hand hurts, and how long a crab stays quiet in it. Trial.
        const int flight=22,rest=25;                   // Ticks a flicked stray flies, and ticks before a clean box moves on.

        public readonly Stray[] Strays=new Stray[Most];
        public int Scoops {get;private set;}           // Scoops of shrimp in this box, 0 when the table is free.
        public bool Busy=>Scoops>0;
        public int Count{get{int n=0;foreach(var s in Strays)if(s.On)n++;return n;}}
        public bool Clean=>Busy && wait<=0;            // Ready to move on.
        readonly int[] nip=new int[6];                 // Ticks each crew slot's hand still hurts.
        readonly F?[] hand=new F?[6];                  // Where each hand was in the last tick.
        // Ticks over which a hand's speed is measured. A slow computer sends the same place for a few ticks and then a jump, and that jump alone
        // must not look like a flick. Six ticks hold a whole number of frames at 50, 25 and 17 a second.
        const int span=6;
        // Yaw (X) and pitch (Y) each player looked at in the last span ticks, by the clock, degrees without the correction. Only turning the look
        // is a flick: a rolling boat or a step moves the hand as well, but throws nothing.
        readonly F?[,] trail=new F?[6,span];
        readonly F[] speed=new F[6];                   // Speed of each hand over those ticks, metres a second.
        readonly bool[] pressed=new bool[6];           // The button was down in the last tick, so holding it does not grab again.
        int wait,clock;                                // Ticks before a clean box moves on, and ticks since the trip began.

        public bool Hurt(int seat)=>nip[seat]>0;
        // Whether h stands at the table with free hands.
        public static bool At(Hand h)=>h.Active && !h.Lower && !h.Box && !h.Engaged && h.Stun<=0 && h.Climb<=0 && HeronDeck.Range(h.Pos,-1.77f,5.17f)<=1.15f*1.15f;
        // The pitch that aims from Eye at what a camera at another height has in its crosshair. pitch: of the camera, degrees down.
        // eye: height of the camera above the feet, metres. Squatting eyes too close to the table keep their own pitch.
        public static float Level(float pitch,float eye)
        {
            float above=eye-Top-Over; // Camera above the hand, metres.
            return pitch<=0 || pitch>=89 || above<.2f?pitch:MathF.Atan(MathF.Tan(pitch*.017453293f)*(Eye-Top-Over)/above)*57.29578f;
        }
        // The way a camera looks, in deck directions, because it leans less with the boat than the table does.
        // yaw, pitch: of the camera against its own horizon, degrees, pitch down. lean: turns the camera's horizon into the deck's. d: the way it looks.
        public static (float Yaw,float Pitch) Turn(float yaw,float pitch,System.Numerics.Quaternion lean)
        {
            float down=pitch*.017453293f,way=yaw*.017453293f; // The same angles in radians.
            var d=V.Transform(new V(MathF.Cos(down)*MathF.Sin(way),-MathF.Sin(down),MathF.Cos(down)*MathF.Cos(way)),lean);
            return (MathF.Atan2(d.X,d.Z)*57.29578f,-MathF.Asin(Math.Clamp(d.Y,-1,1))*57.29578f);
        }
        // Where h's hand is: under their crosshair, with the correction that came with their input. Null when they look past the table.
        public static F? Hand(Hand h)=>Aim(h.Pos,h.Yaw+h.Input.HandYaw,h.Pitch+h.Input.HandPitch);
        // The spot on the table that somebody looks at, or null when they look past it. feet: model metres. yaw, pitch: degrees, pitch down.
        public static F? Aim(V feet,float yaw,float pitch)
        {
            float down=pitch*.017453293f,way=yaw*.017453293f;
            if(down<.12f)return null;
            float far=MathF.Min((feet.Y+Eye-Top-Over)/MathF.Tan(down),reach);
            return new F(feet.X+far*MathF.Sin(way),feet.Z+far*MathF.Cos(way));
        }
        // Puts a new box on the table. scoops: 1 to 4. crabs, fish: strays in it. mix: any number, spreads them differently.
        public void Load(int scoops,int crabs,int fish,int mix)
        {
            if(crabs+fish==0)fish=1; // There is always something.
            Scoops=scoops;wait=rest;
            for(int i=0;i<Most;i++)
            {
                float turn=(mix*.37f+i*.61f)%1*2*MathF.PI; // Any direction.
                Strays[i]=i>=crabs+fish?new Stray{Seat=-1}:new Stray{On=true,Crab=i<crabs,Seat=-1,Yaw=MathF.IEEERemainder(turn,2*MathF.PI),
                    At=new F(-2.35f+(i%2*2-1)*.25f+.1f*MathF.Cos(turn),4.82f+i/2*.5f+.1f*MathF.Sin(turn))};
            }
        }
        // Somebody else takes this crew slot, so its hand starts afresh and lets go.
        public void Leave(int seat)
        {
            nip[seat]=0;hand[seat]=null;speed[seat]=F.Zero;pressed[seat]=false;
            for(int n=0;n<span;n++)trail[seat,n]=null;
            for(int k=0;k<Most;k++)if(Strays[k].On && Strays[k].Seat==seat){Strays[k].Seat=-1;Strays[k].At=Inside(Strays[k].At);}
        }
        internal void Clear(){Scoops=0;Array.Clear(Strays,0,Most);}
        // One tick of 1/50 s. slope: pull of the roll and pitch along the table, metres a second squared.
        internal void Step(HeronWatch w,F slope)
        {
            const float dt=HeronWatch.Dt;
            clock++;
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                if(nip[i]>0)nip[i]--;
                bool here=Busy && At(h) && !w.Trawl.Holds(i);
                F? now=here?Hand(h):null;                      // Where the hand is.
                var look=new F(h.Yaw,h.Pitch);                 // The way they look now, as in trail.
                bool down=now!=null && nip[i]==0 && h.Input.Has(Buttons.Reel);
                if(!here)for(int n=0;n<span;n++)trail[i,n]=null; // A hand that comes back starts afresh.
                ref var old=ref trail[i,clock%span];           // The way they looked span ticks ago.
                // Where that look would put the hand now, from the same feet and with the same correction.
                F? from=old!=null?Aim(h.Pos,old.Value.X+h.Input.HandYaw,old.Value.Y+h.Input.HandPitch):null;
                speed[i]=now!=null && from!=null?(now.Value-from.Value)/(span*dt):F.Zero;
                old=here?look:null;
                hand[i]=now;
                int mine=Array.FindIndex(Strays,s=>s.On && s.Seat==i);
                if(mine>=0)Carry(ref Strays[mine],i,down);
                else if(down && !pressed[i])
                {
                    Grab(i,now.Value);
                    if(Array.Exists(Strays,s=>s.On && s.Seat==i))for(int n=0;n<span;n++)trail[i,n]=look; // Reaching for it is no part of a flick.
                }
                pressed[i]=h.Input.Has(Buttons.Reel);
            }
            if(!Busy)return;
            for(int k=0;k<Most;k++)if(Strays[k].On && Strays[k].Seat<0)Slide(ref Strays[k],k,slope,dt);
            wait=Count>0?rest:wait-1;
        }
        void Grab(int seat,F at)
        {
            int best=-1;float near=grab;
            for(int k=0;k<Most;k++)
            {
                float d=(Strays[k].At-at).Length();
                if(Strays[k].On && Strays[k].Seat<0 && Strays[k].Air==0 && d<near){best=k;near=d;}
            }
            if(best<0)return;
            ref var s=ref Strays[best];
            // The claws reach everything in front of a crab. Behind them it is harmless.
            if(s.Crab && F.Dot(at-s.At,Way(s.Yaw))>.015f){Pinch(ref s,seat);return;}
            s.Seat=seat;s.Held=0;s.Speed=F.Zero;
        }
        void Pinch(ref Stray s,int seat)
        {
            nip[seat]=nipTicks;s.Seat=-1;
            s.At=Inside(s.At);s.Speed=-Way(s.Yaw)*.8f; // It backs away.
        }
        void Carry(ref Stray s,int seat,bool down)
        {
            if(down)
            {
                s.At=hand[seat].Value;
                if(++s.Held>patience && s.Crab)Pinch(ref s,seat);
                return;
            }
            // Let go. A quick hand throws it. Past the rim it goes over in any case.
            s.Seat=-1;
            s.Speed=speed[seat].Length()>4?F.Normalize(speed[seat])*4:speed[seat];
            if(s.At.X<Left || s.Speed.Length()>=flick)s.Air=flight;
            else {s.At=Inside(s.At);s.Speed=F.Zero;}
        }
        void Slide(ref Stray s,int k,F slope,float dt)
        {
            if(s.Air>0)
            {
                if(s.At.X<Left)s.Speed.X=MathF.Min(s.Speed.X,-1.5f); // Clears the gap to the bulwark.
                else s.Air--;
                s.At+=s.Speed*dt;
                if(s.At.X<sea)s.On=false;
                else if(s.Air==0){s.At=Inside(s.At);s.Speed*=.3f;}
                return;
            }
            F touch=default;float near=.45f; // The closest hand on the table, and how far a crab notices it.
            foreach(var h in hand)if(h!=null && (h.Value-s.At).Length()<near){touch=h.Value-s.At;near=touch.Length();}
            if(s.Crab && near<.45f) // A crab turns its claws toward a hand, so be quick or come from behind.
            {
                float turn=MathF.IEEERemainder(MathF.Atan2(touch.X,touch.Y)-s.Yaw,2*MathF.PI);
                s.Yaw=MathF.IEEERemainder(s.Yaw+Math.Clamp(turn,-1.1f*dt,1.1f*dt),2*MathF.PI);
            }
            if(s.Crab)
            {
                var way=new F(Math.Clamp(s.At.X,Left+room,Right),Math.Clamp(s.At.Y,Aft+room,Fore-room))-s.At; // Away from the rim.
                if(way.Length()>0)s.At+=way*MathF.Min(1,crawl*dt/way.Length());
            }
            if(!s.Crab && (clock+k*37)%90==0) // A fish flops.
            {
                s.Yaw=MathF.IEEERemainder(s.Yaw+1.9f,2*MathF.PI);s.Speed+=Way(s.Yaw)*.7f;
            }
            if(slope.Length()>1.2f)s.Speed+=slope*dt; // Holds on up to about seven degrees.
            float v=s.Speed.Length(),slow=1.2f*dt;    // Friction.
            s.Speed=v<=slow?F.Zero:s.Speed*(1-slow/v);
            s.At=Inside(s.At+s.Speed*dt);
        }
        static F Way(float yaw)=>new F(MathF.Sin(yaw),MathF.Cos(yaw));
        static F Inside(F p)=>new F(Math.Clamp(p.X,Left+.1f,Right-.1f),Math.Clamp(p.Y,Aft+.1f,Fore-.1f));

        // ---- Packet: 3 bytes, and 6 for each stray still aboard. ----
        internal void Write(BinaryWriter w)
        {
            int hurt=0; // One bit for each pinched crew slot.
            for(int i=0;i<6;i++)if(nip[i]>0)hurt|=1<<i;
            w.Write((byte)Scoops);w.Write((byte)hurt);w.Write((byte)Count);
            for(int k=0;k<Most;k++)
            {
                var s=Strays[k];
                if(!s.On)continue;
                w.Write((byte)(k|(s.Crab?4:0)|(s.Air>0?8:0)|(s.Seat+1)<<4));
                w.Write((short)MathF.Round(s.At.X*1000));w.Write((short)MathF.Round(s.At.Y*1000));w.Write((sbyte)MathF.Round(s.Yaw*40));
            }
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            Scoops=r.ReadByte();int hurt=r.ReadByte(),left=r.ReadByte();
            if(Scoops>HeronShip.PerBox || hurt>63 || left>Most)throw new InvalidDataException();
            for(int i=0;i<6;i++)nip[i]=hurt>>i&1;
            for(int n=0;n<left;n++)
            {
                int head=r.ReadByte(),k=head&3,seat=(head>>4)-1;
                if(seat>5 || Strays[k].On)throw new InvalidDataException();
                Strays[k]=new Stray{On=true,Crab=(head&4)!=0,Air=(head&8)>>3,Seat=seat,
                    At=new F(r.ReadInt16()*.001f,r.ReadInt16()*.001f),Yaw=r.ReadSByte()/40f};
            }
        }
    }
}
