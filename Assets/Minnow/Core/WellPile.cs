using System;
using System.Collections.Generic;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The fish in Tin Minnow's receiving well: they fall in, land on each other, slide down to the outlets and come to rest.
    // The fish pen of the gillnet kit works the same, with a flat floor and more room, see Pen.
    // Each screen works this out for itself, only for the picture. How many fish there are, and which, comes from HaulState and is the same for everyone.
    // Each fish is a stiff rod with a thickness. Places are deck metres: +X starboard, +Y up, +Z forward.
    public sealed class WellPile
    {
        const float Dt=.005f;               // One step, seconds.
        const float G=9.81f;                // Gravity, m/s2.
        const float Fastest=5;              // Most a fish moves, m/s.
        const float Rub=.4f;                // Friction of wet fish on steel and on each other. A slope of 22 degrees makes them slide.
        const float Calm=.02f;              // Slower than this, m/s, counts as lying still,
        const float Rest=.4f;               // and after this many seconds of it the pile sleeps and costs nothing.
        const float Wake=.09f;              // Change in the direction of gravity that wakes it, about 5 degrees of roll.
        const int Rounds=6;                 // How often each step pushes everything apart.
        const float Falls=.5f;              // Time a fish gets to fall in before one that sticks out is tipped over, seconds.
        const float Tilt=.002f;             // Most that each push tips it, metres.
        const float Longest=6;              // After this many seconds the pile sleeps even if a fish still wriggles.
        const float Front=.283f,Back=-.327f,Side=.34f; // Insides of the well's walls from its middle: toward the crew, toward the sea, and fore and aft, metres.
        const float Wide=.33f,Long=.53f;    // The same for the fish pen: across the boat, and fore and aft.

        // The insides of the well, measured from Tools/Astra/Models/LandingWell.py. Fish stay on the side that Out points to.
        readonly struct Plate
        {
            public readonly V Out;public readonly float Off; // Out: unit direction into the well. Off: how far along it the plate lies, metres.
            public Plate(V at,V outward,V? from=null){Out=V.Normalize(outward);Off=V.Dot((from??NetHaul.Well)+at,Out);} // at: a point of it, from the middle of the well, or from another place.
        }
        const float Deep=.85f;              // Height of NetHaul.Well above the deck, taken off below.
        static readonly Plate[] steel={
            new Plate(new V(Front,.438f-Deep,0),new V(.163f,1,0)),  // Floor, sloping down toward the crew,
            new Plate(new V(-.235f,.53f-Deep,0),new V(.6f,1,0)),    // and its curl up the back.
            new Plate(new V(Front,0,0),-V.UnitX),new Plate(new V(Back,0,0),V.UnitX), // Front and back,
            new Plate(new V(0,0,Side),-V.UnitZ),new Plate(new V(0,0,-Side),V.UnitZ)};  // and the two sides.
        // The insides of the fish pen: a flat floor and four boards.
        static readonly V boxed=new V(GillGear.Pen.Centre.X,GillGear.Floor+.25f,GillGear.Pen.Centre.Z); // Where a fish that this screen did not see fall is laid in.
        static readonly Plate[] boards={new Plate(new V(0,-.25f,0),V.UnitY,boxed),new Plate(new V(Wide,0,0),-V.UnitX,boxed),new Plate(new V(-Wide,0,0),V.UnitX,boxed),
            new Plate(new V(0,0,Long),-V.UnitZ,boxed),new Plate(new V(0,0,-Long),V.UnitZ,boxed)};
        readonly Plate[] plates=steel;      // Those of this pile.
        readonly V well=NetHaul.Well,hang=new V(NetHaul.Well.X,1.45f,NetHaul.Well.Z); // Middle of what it lies in, and where fish fall from. Deck metres.
        readonly float rim=.87f,front=Front,back=Back,side=Side; // Height of its top, metres, and its walls.
        public WellPile(){}
        // pen: the fish pen of the gillnet instead of the well.
        public WellPile(bool pen){if(!pen)return;plates=boards;well=boxed;hang=GillGear.Mesh;rim=GillGear.Pen.Size.Y;front=Wide;back=-Wide;side=Long;}

        /// <summary>Half the thickness of a fish of the usual size, metres. The models' own.</summary>
        public static float Half(MarketFish kind)=>kind switch{MarketFish.Herring=>.013f,MarketFish.Salmon=>.045f,MarketFish.Cod=>.068f,MarketFish.Pollock=>.036f,_=>.0235f};

        public struct Fish
        {
            public MarketFish Kind;public FishMark Mark;
            public V Nose,Tail;             // Ends of the rod, one thickness short of the fish's own ends.
            public Q Turn;                  // How the fish is turned: nose to +X and back to +Y before it.
            internal V WasNose,WasTail;     // The same one step ago.
            internal float Thin,Tall,Rod;   // Half its thickness, half its height from back to belly, and the length of the rod, metres.
            internal float Back,Belly,Fork; // From its middle line to the tip of the fins on its back, of those below, and of its tail, metres.
            internal float Age;             // Seconds since it left the scoop.
            public V Middle=>(Nose+Tail)/2;
            internal bool Is(MarketFish kind,FishMark mark)=>Kind==kind && Mark.Size==mark.Size;
        }
        readonly Fish[] pile=new Fish[NetHaul.WellFish];
        public int Count{get;private set;}
        public Fish this[int i]=>pile[i];
        public bool Asleep=>still>=Rest || awake>=Longest;
        float still;                        // Seconds that nothing has moved.
        float awake;                        // Seconds since something last disturbed the pile.
        float late;                         // Time not stepped yet, seconds.
        V down;                             // Direction of gravity when the pile last moved.

        bool Out(in Fish f)=>Max(f.Nose.Y,f.Tail.Y)>rim; // It sticks out at the top.
        // Middle of the scoop's hoop when it hangs over the well. sway: how far to starboard it has swung, metres.
        public static V Hang(float sway)=>new V(NetHaul.Well.X+sway,1.45f,NetHaul.Well.Z);

        // Makes the pile hold just these fish. now: kind and mark of each. from: how each fish lay in the emptied scoop, its middle from Hang and its Turn. sway: as in Hang.
        // The fish always fall from over the well, even if this screen last drew the scoop on its way up because updates were lost.
        // A fish found in neither list, as when a player joins, is laid in at rest. Returns whether any fell from the scoop.
        public bool Hold(IReadOnlyList<(MarketFish Kind,FishMark Mark)> now,IReadOnlyList<(MarketFish Kind,FishMark Mark,V Middle,Q Turn)> from,float sway)
        {
            int keep=0;                     // Fish of the pile that are still in the well. They move to the front of it.
            Span<bool> known=stackalloc bool[now.Count],used=stackalloc bool[from.Count]; // Fish of now that are in the pile, and fish of from that have fallen.
            known.Clear();used.Clear();
            for(int i=0;i<Count;i++)
                for(int k=0;k<now.Count;k++)
                    if(!known[k] && pile[i].Is(now[k].Kind,now[k].Mark)){known[k]=true;var f=pile[i];f.Mark=now[k].Mark;pile[keep++]=f;break;}
            bool settle=false,fell=false;   // Some fish did not come from the scoop, and some did.
            if(keep<Count)still=awake=0;
            Count=keep;
            for(int k=0;k<now.Count && Count<pile.Length;k++)
            {
                if(known[k])continue;
                float length=FishMark.Length(now[k].Kind)*.01f*now[k].Mark.Scale;
                var f=new Fish{Kind=now[k].Kind,Mark=now[k].Mark,Turn=Q.Identity,Tall=length*.095f,
                    Thin=Half(now[k].Kind)*now[k].Mark.Scale};
                f.Rod=length-2*f.Thin;
                // Measured from the models. The fins of the smaller fish hardly stand out.
                (float high,float low,float tail)=f.Kind switch{MarketFish.Salmon=>(.192f,.133f,.117f),MarketFish.Cod=>(.144f,.144f,.078f),MarketFish.Pollock=>(.171f,.149f,.113f),_=>(.095f,.095f,.095f)}; // Shares of its length.
                f.Back=length*high;f.Belly=length*low;f.Fork=length*tail;
                int n=0;while(n<from.Count && (used[n] || from[n].Kind!=f.Kind || from[n].Mark.Size!=f.Mark.Size))n++; // Its place in from.
                V middle,way;               // Its middle, and the direction of its nose.
                if(n<from.Count){used[n]=fell=true;middle=hang+V.UnitX*sway+from[n].Middle;f.Turn=from[n].Turn;way=V.Transform(V.UnitX,f.Turn);}
                else{settle=true;middle=well+V.UnitY*(.1f*Count);way=new V(Sin(Count*2.4f),0,Cos(Count*2.4f));}
                f.Nose=middle+way*(f.Rod/2);f.Tail=middle-way*(f.Rod/2);
                // The bag opens under them, so they leave it a little apart and turning.
                V push=new V(Sin(k*2.4f),0,Cos(k*2.4f))*(.35f*Dt);
                f.WasNose=f.Nose-push;f.WasTail=f.Tail+push;
                pile[Count++]=f;still=awake=0;
            }
            if(settle)for(int n=0;n<400;n++)Step(-V.UnitY);
            return fell;
        }
        // pull: direction of gravity in deck axes. dt: seconds since the last frame.
        public void Move(V pull,float dt)
        {
            if(Count==0)return;
            if(V.Distance(pull,down)>Wake)still=awake=0;
            if(Asleep)return;
            late=Min(late+dt,.05f);         // A very slow frame falls behind instead of taking longer still.
            for(;late>=Dt;late-=Dt)Step(pull);
        }
        void Step(V pull)
        {
            if(still==0)down=pull;
            awake+=Dt;
            float most=0;                   // Farthest that an end moves in this step, metres.
            for(int i=0;i<Count;i++)
            {
                ref var f=ref pile[i];f.Age+=Dt;
                Glide(ref f.Nose,ref f.WasNose,pull);Glide(ref f.Tail,ref f.WasTail,pull);
            }
            for(int n=0;n<Rounds;n++)
            {
                for(int i=0;i<Count;i++)
                    for(int j=i+1;j<Count;j++)Part(ref pile[i],ref pile[j]);
                for(int i=0;i<Count;i++)
                {
                    ref var f=ref pile[i];
                    V rod=f.Nose-f.Tail;float length=rod.Length();
                    rod*=length<1e-5f?0:.5f*(f.Rod/length-1);
                    f.Nose+=rod;f.Tail-=rod;
                    foreach(var p in plates)
                    {
                        Keep(p,ref f.Nose,f.WasNose,f.Thin,Out(f));
                        float past=f.Thin*Max(0,V.Dot(f.Nose-f.Tail,p.Out)/f.Rod); // How far the tail fin reaches past the end of the rod, toward the plate.
                        Keep(p,ref f.Tail,f.WasTail,Room(f,p.Out,f.Fork,f.Fork)+past,Out(f));
                        float into=p.Off+Room(f,p.Out,f.Back,f.Belly)-V.Dot(f.Middle,p.Out); // How deep the fins in the middle are in the plate.
                        if(into>0 && f.Middle.Y<rim){f.Nose+=p.Out*into;f.Tail+=p.Out*into;}
                    }
                    if(f.Age<Falls || !Out(f))continue;
                    if(f.Nose.Y>f.Tail.Y)Tip(ref f.Nose,ref f.Tail);else Tip(ref f.Tail,ref f.Nose);
                }
            }
            for(int i=0;i<Count;i++)
            {
                ref var f=ref pile[i];
                most=Max(most,Max(V.Distance(f.Nose,f.WasNose),V.Distance(f.Tail,f.WasTail)));
                Roll(ref f,-pull);
            }
            still=most<Calm*Dt?still+Dt:0;
        }
        static void Glide(ref V p,ref V was,V pull)
        {
            V go=(p-was)*.998f+pull*(G*Dt*Dt);float far=go.Length(); // The way it goes in this step, metres.
            if(far>Fastest*Dt)go*=Fastest*Dt/far;
            was=p;p+=go;
        }
        // A long fish can only lie from corner to corner. This brings the end that sticks out down, and its other end toward the corner farthest from it.
        void Tip(ref V high,ref V low)
        {
            float step=Min(Tilt,high.Y-rim); // Less and less as it goes in, metres.
            V way=well-low;                 // From the low end to that corner.
            way+=new V(high.X-well.X>(front+back)/2?back:front,0,high.Z>well.Z?-side:side);way.Y=0;
            float far=way.Length();
            high.Y-=step;
            if(far>step)low+=way*(step/far);
        }
        // How far the rod of a fish must stay off a plate so that no part of the fish shows through it, metres: its thickness while it lies flat on the plate, more
        // while it turns its back or its belly to it. face: direction from the plate to the fish. back, belly: how far it reaches from its middle line there, metres.
        static float Room(in Fish f,V face,float back,float belly)
        {
            float side=f.Thin*V.Dot(V.Transform(V.UnitZ,f.Turn),face),high=V.Dot(V.Transform(V.UnitY,f.Turn),face);
            high*=high<0?back:belly;        // Its back is toward the plate, or its belly.
            return Sqrt(side*side+high*high);
        }
        // Holds one end on the inside of a plate, and lets it rub there. room: how far off it stays, metres. loose: the fish sticks out. There is nothing up there to lean on, so it slips.
        void Keep(in Plate plate,ref V p,V was,float room,bool loose)
        {
            float into=plate.Off+room-V.Dot(p,plate.Out); // How deep it is in the plate, metres.
            if(into<=0)return;
            if(p.Y>rim)into=Min(into,.004f);// A fish that hung a little to one side is led in.
            p+=plate.Out*into;
            if(!loose)p-=Drag(p-was,plate.Out,into);
        }
        // The part of a sideways move that friction takes away. go: the move. face: direction of the contact. press: how far it was pushed there.
        static V Drag(V go,V face,float press)
        {
            V side=go-face*V.Dot(go,face);float far=side.Length();
            return far<1e-7f?V.Zero:side*Min(1,Rub*press/far);
        }
        // Pushes two fish apart where they are closest. Fish lie on their sides, so next to each other they need more room than on top of each other.
        void Part(ref Fish a,ref Fish b)
        {
            Closest(a,b,out float s,out float t); // Shares of the way from tail to nose.
            V p=V.Lerp(a.Tail,a.Nose,s),q=V.Lerp(b.Tail,b.Nose,t),gap=p-q;
            float far=gap.Length();
            V face=far<1e-5f?V.UnitY:gap/far;
            bool loose=Out(a) || Out(b);    // One of them sticks out, so it slips past the other.
            float flat=loose?1:Abs(face.Y); // 1 when one lies on the other, 0 side by side.
            float room=flat*(a.Thin+b.Thin)+(1-flat)*(a.Tall+b.Tall),into=room-far; // Space they need, and how much is missing, metres.
            if(into<=0)return;
            into=Min(into,.004f);           // Gently, so that a fish that starts inside another is not shot out.
            float wa=(1-s)*(1-s)+s*s,wb=(1-t)*(1-t)+t*t; // How easily each gives way at that point.
            V push=face*(into/(wa+wb));
            if(!loose)push-=Drag(p-V.Lerp(a.WasTail,a.WasNose,s)-q+V.Lerp(b.WasTail,b.WasNose,t),face,into)/(wa+wb);
            a.Tail+=push*(1-s);a.Nose+=push*s;b.Tail-=push*(1-t);b.Nose-=push*t;
        }
        static void Closest(in Fish a,in Fish b,out float s,out float t)
        {
            V u=a.Nose-a.Tail,v=b.Nose-b.Tail,w=a.Tail-b.Tail;
            float uu=u.LengthSquared(),vv=v.LengthSquared(),uv=V.Dot(u,v),uw=V.Dot(u,w),vw=V.Dot(v,w),k=uu*vv-uv*uv;
            s=k<1e-6f*uu*vv?.5f:Math.Clamp((uv*vw-vv*uw)/k,0,1);
            t=(uv*s+vw)/vv;
            if(t<0 || t>1){t=Math.Clamp(t,0,1);s=Math.Clamp((uv*t-uw)/uu,0,1);}
        }
        // Turns the drawn fish along with its rod, and over onto its nearer side. up: against gravity.
        static void Roll(ref Fish f,V up)
        {
            V way=V.Normalize(f.Nose-f.Tail),old=V.Transform(V.UnitX,f.Turn),axis=V.Cross(old,way);
            float sine=axis.Length(),angle=Atan2(sine,V.Dot(old,way));
            if(sine>1e-6f)f.Turn=Q.CreateFromAxisAngle(axis/sine,angle)*f.Turn;
            else if(angle>1)f.Turn=Q.CreateFromAxisAngle(V.Transform(V.UnitY,f.Turn),PI)*f.Turn;
            V side=V.Transform(V.UnitZ,f.Turn),flat=up-way*V.Dot(up,way); // The side it shows, and where that points when the fish lies flat.
            if(flat.LengthSquared()>.04f)
            {
                if(V.Dot(side,flat)<0)flat=-flat;
                float over=Atan2(V.Dot(V.Cross(side,flat),way),V.Dot(side,flat)); // Left to roll, radians.
                f.Turn=Q.CreateFromAxisAngle(way,Math.Clamp(over,-6*Dt,6*Dt))*f.Turn;
            }
            f.Turn=Q.Normalize(f.Turn);
        }
    }
}
