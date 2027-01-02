using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom.

namespace Minnow
{
    // Something on a sorting table that has to go back into the sea.
    public struct Stray
    {
        public bool On;          // Still aboard.
        public bool Crab;        // It has claws. Otherwise a small fish.
        public F At,Speed;       // Its middle, and metres a second. Guests do not know the speed.
        public float Yaw;        // Way its claws or nose point, radians from forward.
        public int Seat;         // Crew slot of whoever holds it, -1 when nobody does.
        public int Air;          // Ticks it still flies after a flick. Only then does it clear the rim.
        public int Held;         // Ticks in somebody's hand. Host only.
    }

    // A table where the crew grabs strays with the mouse and flicks them over the side. ShrimpTable, FishTable and CrabTable say what is on it.
    // ShuckTable and GutBench use the same hands for a knife, and IceBench for a scoop.
    // The hand is where the player looks, so this needs no messages of its own. Only the host moves anything.
    // Every number marked "trial" is an assumption.
    public abstract class SortTable
    {
        public const float Eye=1.63f;                  // Eyes above the feet, metres.
        public const float Over=.06f;                  // Height of the hand and the strays above the table, metres. What the crosshair is on is what you grab.
        const float reach=2.3f;                        // Farthest the hand goes from the feet, metres.
        const float grab=.17f;                         // A stray this close to the hand can be taken, metres. Trial.
        const float flick=1.1f;                        // Slowest hand that throws, metres a second. Trial.
        const float room=.3f,crawl=.5f;                // A loose crab keeps this far from the rim on every side but the players', so a hand fits behind it. Metres, and metres a second. Trial.
        const int nipTicks=60,patience=125;            // How long a pinched hand hurts, and how long a crab stays quiet in it. Trial.
        const int flight=22;                           // Ticks a flicked stray flies.
        const float ahead=.45f;                        // A keeper this far past the fore rim has landed on the next bench, metres. Trial.
        const float dt=.02f;                           // One tick, seconds.

        readonly float left,right,aft,fore;            // Rim of the table.
        readonly float sea;                            // Outside the bulwark on the side that strays are thrown to.
        readonly int side;                             // That side: -1 port, 1 starboard.
        public readonly Stray[] Strays;
        public int Count{get{int n=0;foreach(var s in Strays)if(s.On)n++;return n;}}
        readonly int[] nip=new int[6];                 // Ticks each crew slot's hand still hurts.
        readonly F?[] hand=new F?[6];                  // Where each hand was in the last tick.
        // Ticks over which a hand's speed is measured. A slow computer sends the same place for a few ticks and then a jump, and that jump alone
        // must not look like a flick. Six ticks hold a whole number of frames at 50, 25 and 17 a second.
        const int span=6;
        // Yaw (X) and pitch (Y) each player looked at in the last span ticks, by the clock, degrees without the correction. Only turning the look
        // is a flick: a rolling boat or a step moves the hand as well, but throws nothing.
        readonly F?[,] trail=new F?[6,span];
        // Seconds each player's screen took to draw the turn in trail, by the same clock. A frame longer than the span brings all of its turn
        // at once, so the speed is measured over the longer of the two.
        readonly float[,] drawn=new float[6,span];
        readonly float[] slide=new float[6];           // Metres that each hand's turn counts for in this tick, see HandSlide.
        readonly ushort[] told=new ushort[6];          // Running total each player last sent, milliseconds.
        readonly F[] speed=new F[6];                   // Speed of each hand over those ticks, metres a second.
        readonly bool[] pressed=new bool[6];           // The button was down in the last tick, so holding it does not grab again.
        int clock;                                     // Ticks since the trip began.

        // most: strays it can hold, at most 8. left, right, aft, fore: its rim. sea: see above, past the left or the right rim.
        protected SortTable(int most,float left,float right,float aft,float fore,float sea)
        {
            Strays=new Stray[most];
            this.left=left;this.right=right;this.aft=aft;this.fore=fore;this.sea=sea;side=sea<left?-1:1;
        }
        // Height of the table above the deck, metres.
        protected abstract float Height {get;}
        // Whether stray k is a keeper, which goes forward to the next bench. Everything else goes over the side.
        protected virtual bool Onward(int k)=>false;
        // Whether stray k flops about by itself.
        protected virtual bool Flops(int k)=>!Strays[k].Crab;
        // Metres that stray k lies beyond the rim it has to cross. Negative on the table.
        float Past(int k)=>Onward(k)?Strays[k].At.Y-fore:side<0?left-Strays[k].At.X:Strays[k].At.X-right;

        public bool Hurt(int seat)=>nip[seat]>0;
        // The pitch that aims from Eye at what a camera at another height has in its crosshair. pitch: of the camera, degrees down.
        // eye: height of the camera above the feet, metres. top: height of the table. Squatting eyes too close to the table keep their own pitch.
        public static float Level(float pitch,float eye,float top)
        {
            float above=eye-top-Over; // Camera above the hand, metres.
            return pitch<=0 || pitch>=89 || above<.2f?pitch:MathF.Atan(MathF.Tan(pitch*.017453293f)*(Eye-top-Over)/above)*57.29578f;
        }
        // The way a camera looks, in deck directions, because it leans less with the boat than the table does.
        // yaw, pitch: of the camera against its own horizon, degrees, pitch down. lean: turns the camera's horizon into the deck's. d: the way it looks.
        public static (float Yaw,float Pitch) Turn(float yaw,float pitch,System.Numerics.Quaternion lean)
        {
            float down=pitch*.017453293f,way=yaw*.017453293f; // The same angles in radians.
            var d=V.Transform(new V(MathF.Cos(down)*MathF.Sin(way),-MathF.Sin(down),MathF.Cos(down)*MathF.Cos(way)),lean);
            return (MathF.Atan2(d.X,d.Z)*57.29578f,-MathF.Asin(Math.Clamp(d.Y,-1,1))*57.29578f);
        }
        // The spot on a table that somebody looks at, or null when they look past it. feet: model metres. yaw, pitch: degrees, pitch down. top: height of the table.
        public static F? Aim(V feet,float yaw,float pitch,float top)
        {
            float down=pitch*.017453293f,way=yaw*.017453293f;
            if(down<.12f)return null;
            float far=MathF.Min((feet.Y+Eye-top-Over)/MathF.Tan(down),reach);
            return new F(feet.X+far*MathF.Sin(way),feet.Z+far*MathF.Cos(way));
        }
        // Somebody else takes this crew slot, so its hand starts afresh and lets go.
        internal virtual void Leave(int seat)
        {
            nip[seat]=0;hand[seat]=null;speed[seat]=F.Zero;slide[seat]=0;pressed[seat]=false;
            for(int n=0;n<span;n++)trail[seat,n]=null;
            for(int k=0;k<Strays.Length;k++)if(Strays[k].On && Strays[k].Seat==seat){Strays[k].Seat=-1;Strays[k].At=Inside(Strays[k].At);}
        }
        // Starts a tick of 1/50 s. Work for every crew slot and then Settle must follow.
        protected void Begin()=>clock++;
        // The hand of crew slot i. here: they stand at a busy table with free hands. feet: model metres. yaw, pitch: way they look, degrees. input: their keys.
        protected void Work(int i,bool here,V feet,float yaw,float pitch,Command input)
        {
            if(nip[i]>0)nip[i]--;
            F? now=here?Aim(feet,yaw+input.HandYaw,pitch+input.HandPitch,Height):null; // Where the hand is.
            var look=new F(yaw,pitch);                     // The way they look now, as in trail.
            bool down=now!=null && nip[i]==0 && input.Has(Buttons.Reel);
            if(!here)for(int n=0;n<span;n++)trail[i,n]=null; // A hand that comes back starts afresh.
            ref var old=ref trail[i,clock%span];           // The way they looked span ticks ago.
            // Where that look would put the hand now, from the same feet and with the same correction.
            F? from=old!=null?Aim(feet,old.Value.X+input.HandYaw,old.Value.Y+input.HandPitch,Height):null;
            drawn[i,clock%span]=(ushort)(input.Drawn-told[i])*.001f;told[i]=input.Drawn; // Right across the start-over too.
            float took=0;for(int n=0;n<span;n++)took+=drawn[i,n]; // Seconds the turn since then really took.
            var way=now!=null && from!=null?now.Value-from.Value:F.Zero; // How far the turn moved the hand since then, metres.
            speed[i]=way/MathF.Max(span*dt,took);slide[i]=way.Length()/span;
            old=here?look:null;
            hand[i]=now;
            if(Act(i,down,down && !pressed[i]))for(int n=0;n<span;n++){trail[i,n]=look;drawn[i,n]=0;} // Reaching for it is no part of a flick.
            pressed[i]=input.Has(Buttons.Reel);
        }
        // What the hand of crew slot i does in this tick. down: the button is held, over the table. fresh: since this tick. True when it has just taken something.
        protected virtual bool Act(int i,bool down,bool fresh)
        {
            int mine=Array.FindIndex(Strays,s=>s.On && s.Seat==i);
            if(mine>=0){Carry(mine,i,down);return false;}
            if(!fresh)return false;
            Grab(i,hand[i].Value);
            return Array.Exists(Strays,s=>s.On && s.Seat==i);
        }
        protected F? HandAt(int seat)=>hand[seat];               // Where that hand is, or null away from the table.
        protected float HandSpeed(int seat)=>speed[seat].Length(); // How fast it turns, metres a second.
        protected float HandSlide(int seat)=>slide[seat]; // Metres it slid, spread over span ticks, so a turn that arrives in one long frame still counts in full.
        protected void Sting(int seat,int ticks)=>nip[seat]=ticks; // That hand hurts for so long.
        // Moves what nobody holds. slope: pull of the roll and pitch along the table, metres a second squared.
        protected void Settle(F slope){for(int k=0;k<Strays.Length;k++)if(Strays[k].On && Strays[k].Seat<0)Slide(ref Strays[k],k,slope);}
        void Grab(int seat,F at)
        {
            int best=-1;float near=grab;
            for(int k=0;k<Strays.Length;k++)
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
        void Carry(int k,int seat,bool down)
        {
            ref var s=ref Strays[k];
            if(down)
            {
                s.At=hand[seat].Value;
                if(++s.Held>patience && s.Crab)Pinch(ref s,seat);
                return;
            }
            // Let go. A quick hand throws it. Past the rim it goes over in any case.
            s.Seat=-1;
            s.Speed=speed[seat].Length()>4?F.Normalize(speed[seat])*4:speed[seat];
            if(Past(k)>0 || s.Speed.Length()>=flick)s.Air=flight;
            else {s.At=Inside(s.At);s.Speed=F.Zero;}
        }
        void Slide(ref Stray s,int k,F slope)
        {
            if(s.Air>0)
            {
                bool on=Onward(k);
                if(Past(k)>0){if(on)s.Speed.Y=MathF.Max(s.Speed.Y,1.5f);else s.Speed.X=side*MathF.Max(side*s.Speed.X,1.5f);} // Clears the gap to the next bench, or to the bulwark.
                s.At+=s.Speed*dt;
                if(on)s.At.X=Inside(s.At).X;           // Nobody loses a keeper over the side.
                if(on?Past(k)>ahead:(s.At.X-sea)*side>0)s.On=false;
                else if(Past(k)<=0 && --s.Air==0){s.At=Inside(s.At);s.Speed*=.3f;}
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
                var way=new F(Math.Clamp(s.At.X,side<0?left+room:left,side<0?right:right-room),Math.Clamp(s.At.Y,aft+room,fore-room))-s.At; // Away from the rim.
                if(way.Length()>0)s.At+=way*MathF.Min(1,crawl*dt/way.Length());
            }
            if(Flops(k) && (clock+k*37)%90==0) // A fish flops.
            {
                s.Yaw=MathF.IEEERemainder(s.Yaw+1.9f,2*MathF.PI);s.Speed+=Way(s.Yaw)*.7f;
            }
            if(slope.Length()>1.2f)s.Speed+=slope*dt; // Holds on up to about seven degrees.
            float v=s.Speed.Length(),slow=1.2f*dt;    // Friction.
            s.Speed=v<=slow?F.Zero:s.Speed*(1-slow/v);
            s.At=Inside(s.At+s.Speed*dt);
        }
        internal static F Way(float yaw)=>new F(MathF.Sin(yaw),MathF.Cos(yaw));
        F Inside(F p)=>new F(Math.Clamp(p.X,left+.1f,right-.1f),Math.Clamp(p.Y,aft+.1f,fore-.1f));

        // ---- Packet: 2 bytes, and 6 for each stray still aboard. ----
        protected void Put(BinaryWriter w)
        {
            int hurt=0; // One bit for each pinched crew slot.
            for(int i=0;i<6;i++)if(nip[i]>0)hurt|=1<<i;
            w.Write((byte)hurt);w.Write((byte)Count);
            for(int k=0;k<Strays.Length;k++)
            {
                var s=Strays[k];
                if(!s.On)continue;
                w.Write((byte)(k|(s.Crab?8:0)|(s.Air>0?16:0)|(s.Seat+1)<<5));
                w.Write((short)MathF.Round(s.At.X*1000));w.Write((short)MathF.Round(s.At.Y*1000));w.Write((sbyte)MathF.Round(s.Yaw*40));
            }
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        protected void Take(BinaryReader r)
        {
            int hurt=r.ReadByte(),count=r.ReadByte();
            if(hurt>63 || count>Strays.Length)throw new InvalidDataException();
            for(int i=0;i<6;i++)nip[i]=hurt>>i&1;
            for(int n=0;n<count;n++)
            {
                int head=r.ReadByte(),k=head&7,seat=(head>>5)-1;
                if(seat>5 || k>=Strays.Length || Strays[k].On)throw new InvalidDataException();
                Strays[k]=new Stray{On=true,Crab=(head&8)!=0,Air=(head&16)>>4,Seat=seat,
                    At=new F(r.ReadInt16()*.001f,r.ReadInt16()*.001f),Yaw=r.ReadSByte()/40f};
            }
        }
    }

    // King crab that must go back, among the keepers on the Northbound's pot table. Only big males may be kept.
    // Nobody can throw a keeper away by mistake: the hand takes only what has to go. So a pot is always worth the same.
    public sealed class CrabTable : SortTable
    {
        public const int Most=6;                       // Throwbacks from a full pot. A real pot has more of them than keepers. Trial.
        public const float Top=.96f;                   // Height above the deck of the layer of keepers they lie on, metres. The table is at .9.
        public const float Left=2,Right=3.35f,Aft=19.3f,Fore=20.95f; // Part of the table that a hand can reach. What crosses Right goes over the starboard side.
        const float sea=5.6f;                          // Outside the starboard rail.
        readonly ulong[] ids=new ulong[6];             // Who had each crew slot in the last tick.
        public CrabTable():base(Most,Left,Right,Aft,Fore,sea){}
        protected override float Height=>Top;
        public static bool Female(int k)=>k%2==1;      // Every second throwback is a female. The others are males that are too small.
        // Whether feet (deck metres) are at the table and away from the pot controls, which use the same mouse button.
        public static bool At(V feet)=>V.DistanceSquared(feet,NorthboundHull.Sorting)<=1.3f*1.3f && !NorthboundShip.AtPots(feet);
        // The spot on the table that somebody looks at. feet: deck metres. yaw, pitch: degrees in deck directions, pitch down.
        public static F? Aim(V feet,float yaw,float pitch)=>Aim(feet+V.UnitZ*NorthboundHull.Mid,yaw,pitch,Top);
        // Puts the throwbacks of a new pot on the table, Most for a full pot and fewer for less. keepers: 0 to NorthboundShip.PerBasket. mix: any number, spreads them differently.
        public void Load(int keepers,int mix)
        {
            int count=Math.Min(Most,(keepers*Most+NorthboundShip.PerBasket-1)/NorthboundShip.PerBasket);
            for(int i=0;i<Most;i++)
            {
                float turn=(mix*.37f+i*.61f)%1*2*MathF.PI; // Any direction.
                Strays[i]=i>=count?new Stray{Seat=-1}:new Stray{On=true,Crab=true,Seat=-1,Yaw=MathF.IEEERemainder(turn,2*MathF.PI),
                    At=new F(2.3f+i%3*.36f+.07f*MathF.Cos(turn),19.85f+i/3*.6f+.07f*MathF.Sin(turn))};
            }
        }
        // One tick after the crew has moved. crew, inputs: by slot. tote, ring: ids of whoever has the tote and the life ring. hull: the boat.
        internal void Step(Sailor[] crew,Command[] inputs,ulong tote,ulong ring,Frame hull)
        {
            Begin();
            bool busy=Count>0;
            for(int i=0;i<6;i++)
            {
                var s=crew[i];
                if(ids[i]!=s.Id){Leave(i);ids[i]=s.Id;}
                Work(i,busy && s.Patch==0 && CrewRules.Available(s,tote,ring) && At(s.Pos),s.Pos+V.UnitZ*NorthboundHull.Mid,s.Yaw,s.Pitch,inputs[i]);
            }
            if(!busy)return;
            var pull=V.Transform(new V(0,-9.81f,0),System.Numerics.Quaternion.Conjugate(hull.Rotation)); // Gravity as the deck feels it.
            Settle(new F(pull.X,pull.Z));
        }
        internal void Write(BinaryWriter w)=>Put(w);
        internal void Read(BinaryReader r)=>Take(r);
    }
}
