using System;
using System.Collections.Generic;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Mugs, plates and other small things that slide and fall when the boat lurches.
    // The host works this out from the motion of the boat it draws, and tells the guests, who only show it: see LooseProps.Share.cs.
    // So everybody sees the same mug in the same place. Nothing in the game may depend on where they lie.
    // A mug or plate that reaches the floor breaks and is gone. Anything else lies there for a few seconds and is gone too.
    // Places are deck metres: +X starboard, +Y up, +Z forward.
    public sealed partial class LooseProps
    {
        const float G=9.81f;                 // Gravity, m/s2.
        const float Longest=.02f;            // Longest step, seconds. A slow frame is cut into several.
        const float Moving=.75f;             // Friction of a thing that slides, as a share of what holds it still.
        const float Tip=.36f;                // Sideways pull, as a share of the weight, that throws a thing over any raised edge. Trial.
        const float Drop=.1f;                // A fall higher than this turns a mug over, metres.
        const float Lies=4;                  // How long a thing that does not break lies on the floor before it is gone, seconds. Trial.
        const float Clear=1.5f;              // How fast a thing is pushed out of something solid, m/s.

        // One kind of thing. Part: its mesh in LooseGear, or its own object on Tin Minnow. Radius, Height: its size, metres.
        // Grip: the slope it holds on to, as sideways pull over weight. Flat: it never lies on its side. Nest: how high the next thing stands on it, metres, or 0.
        // Breaks: it breaks on the floor.
        public readonly struct Kind
        {
            public readonly string Part;public readonly float Radius,Height,Grip,Nest;public readonly bool Flat,Breaks;
            public Kind(string part,float radius,float height,float grip,bool flat=false,float nest=0,bool breaks=false)
            {Part=part;Radius=radius;Height=height;Grip=grip;Flat=flat;Nest=nest;Breaks=breaks;}
        }
        // Something solid, such as a table top or a cupboard. Left to Fore: its edges. Low, Top: its underside and its top.
        // Lip: height of the raised edge round the top.
        readonly struct Slab
        {
            public readonly float Left,Right,Aft,Fore,Low,Top,Lip;
            public Slab(float left,float right,float aft,float fore,float low,float top,float lip=0)
            {Left=left;Right=right;Aft=aft;Fore=fore;Low=low;Top=top;Lip=lip;}
            public bool Under(V p)=>p.X>Left && p.X<Right && p.Z>Aft && p.Z<Fore;
        }
        // One thing now. Kind: what it is. Home, Turned: its place, the middle of its foot, and heading in radians when all is tidy.
        // At: its middle. Speed: m/s. Way: heading it falls toward. Lean: 0 upright, a quarter turn on its side. Spin: turn about its own axis.
        // Fallen: it goes to its side. Over: it is crossing a raised edge.
        // Down: seconds since it reached the floor, or 0. Gone: it broke or was cleared away, and is back in its place in port.
        public struct Prop
        {
            public Kind Kind;public V Home,At,Speed;public float Turned,Way,Lean,Spin,Down;public bool Fallen,Over,Gone;
            public Q Turn=>Q.CreateFromYawPitchRoll(Way,Lean,0)*Q.CreateFromAxisAngle(V.UnitY,Spin);
            public V Foot=>At-V.Transform(V.UnitY*(Kind.Height/2),Turn);          // Where its mesh has its origin.
            internal float Reach=>Kind.Flat?Kind.Height/2:Kind.Height/2*Cos(Lean)+Kind.Radius*Sin(Lean); // From its middle down to what it stands on.
            internal void Tidy(){At=Home+V.UnitY*(Kind.Height/2);Speed=V.Zero;Way=Turned;Lean=Spin=Down=0;Fallen=Over=Gone=false;}
        }
        // A closed room with its things. Walls: its floor and the four walls, as a slab whose top is the floor. Solids: furniture.
        public sealed class Room
        {
            readonly Slab walls;readonly Slab[] solids;
            public readonly Prop[] Props;
            readonly float least=float.MaxValue;     // Grip of the loosest thing here.
            bool still=true;                         // Nothing moved in the last step.
            bool known;V last,pull;                  // Motion of the room: whether there was a frame before, its smoothed speed, and its smoothed acceleration, world axes.
            internal Room(float left,float right,float aft,float fore,float floor,float[][] solid,List<Prop> props)
            {
                walls=new Slab(left,right,aft,fore,floor-1,floor);
                solids=Array.ConvertAll(solid,s=>new Slab(s[0],s[1],s[2],s[3],s[4],s[5],s.Length>6?s[6]:0));
                Props=props.ToArray();
                foreach(var p in Props)least=Min(least,p.Kind.Grip);
                Tidy();
            }
            public float Floor=>walls.Top;           // Height of the floor, metres.
            // Whether p is between the walls and above the floor.
            public bool Holds(in Prop p)=>walls.Under(p.At) && p.At.Y-p.Reach>walls.Top-.01f;
            public void Tidy(){for(int i=0;i<Props.Length;i++)Props[i].Tidy();still=true;known=false;}

            // hull: the boat as drawn, with its speeds. dt: seconds since the last frame.
            // Returns whether anything moved.
            public bool Step(Frame hull,float dt)
            {
                if(dt<=0)return false;
                V speed=hull.At(hull.World(new V((walls.Left+walls.Right)/2,walls.Top+1,(walls.Aft+walls.Fore)/2)));
                if(!known){known=true;last=speed;pull=V.Zero;}
                float near=1-Exp(-dt/.1f);           // Share of the way in this frame. It hides the steps between two network updates.
                V now=last+(speed-last)*near;
                V rush=(now-last)/dt;last=now;       // Acceleration of the room.
                pull+=(rush-pull)*near;
                float most=pull.Length();if(most>6)pull*=6/most;
                return Slide(V.Transform(-V.UnitY*G-pull,Q.Conjugate(hull.Rotation)),dt);
            }
            // felt: what the things feel as gravity, m/s2, deck axes. The rest: see Step.
            public bool Slide(V felt,float dt)
            {
                float weight=Max(1,-felt.Y),side=Sqrt(felt.X*felt.X+felt.Z*felt.Z); // Pull down on the deck and along it.
                if(still && side<=least*weight)return false;                        // The usual case. It costs nothing.
                dt=Min(dt,.1f);
                int steps=(int)Ceiling(dt/Longest);
                still=true;
                for(int n=0;n<steps;n++)
                    for(int i=0;i<Props.Length;i++)
                        if(!Props[i].Gone && Move(ref Props[i],i,felt,weight,dt/steps))still=false;
                return true;
            }
            // Highest thing under p that it can stand on, its foot at height foot. on: the piece of furniture, or -1.
            float Ground(in Prop p,int self,float foot,out int on)
            {
                float best=walls.Top;on=-1;
                for(int k=0;k<solids.Length;k++)
                    if(solids[k].Top>best && solids[k].Top<=foot+.012f && solids[k].Under(p.At)){best=solids[k].Top;on=k;}
                for(int k=0;k<Props.Length;k++)
                {
                    ref var q=ref Props[k];
                    if(k==self || q.Gone || q.Kind.Nest==0 || !On(p,q))continue;
                    float top=q.At.Y-q.Reach+q.Kind.Nest;
                    if(top>best && top<=foot+.006f){best=top;on=-1;}
                }
                return best;
            }
            static bool On(in Prop p,in Prop q)=>Square(p.At.X-q.At.X)+Square(p.At.Z-q.At.Z)<Square(q.Kind.Radius*.6f); // Is p over the middle of q?
            static float Square(float x)=>x*x;
            bool Move(ref Prop p,int self,V felt,float weight,float dt)
            {
                bool turns=Settle(ref p,dt);
                float foot=p.At.Y-p.Reach,ground=Ground(p,self,foot,out int on);
                if(foot>ground+.002f)                                               // In the air.
                {
                    if(foot>ground+Drop && !p.Fallen)
                    {
                        p.Fallen=true;
                        float way=Atan2(p.Speed.X,p.Speed.Z);                         // It topples the way it goes.
                        p.Spin=IEEERemainder(p.Spin+p.Way-way,2*PI);p.Way=way;
                    }
                    p.Speed+=felt*dt;
                }
                else
                {
                    if(ground<walls.Top+.1f)                                         // The floor, or something flat on it.
                    {
                        p.Down+=dt;
                        if(p.Kind.Breaks || p.Down>Lies){p.At.Y+=ground-foot;p.Gone=true;return true;}
                    }
                    if(p.Speed.Y<0)
                    {
                        if(p.Speed.Y<-.7f)p.Speed*=new V(.7f,-.25f,.7f);
                        else p.Speed.Y=0;
                    }
                    p.At.Y+=ground-foot;
                    if(p.Kind.Flat)p.Fallen=false;
                    if(on<0 || p.Over && Inside(solids[on],p))p.Over=false;
                    if(p.Speed.Y==0)
                    {
                        V along=new V(felt.X,0,felt.Z);                              // Pull along the deck.
                        if(p.Speed.Length()<.02f && along.Length()<=p.Kind.Grip*weight)
                        {
                            p.Speed=V.Zero;
                            if(!turns)return p.Down>0;                               // On the floor its time still runs.
                        }
                        else
                        {
                            p.Speed+=along*dt;
                            float v=p.Speed.Length(),slow=p.Kind.Grip*Moving*weight*dt; // Friction takes this much speed.
                            p.Speed*=v>slow?1-slow/v:0;
                        }
                    }
                    if(on>=0 && !p.Over)Edge(ref p,solids[on],felt,weight);
                }
                p.At+=p.Speed*dt;
                Bump(ref p,self,dt);
                return true;
            }
            static bool Inside(in Slab s,in Prop p)=>p.At.X-p.Kind.Radius>=s.Left && p.At.X+p.Kind.Radius<=s.Right && p.At.Z-p.Kind.Radius>=s.Aft && p.At.Z+p.Kind.Radius<=s.Fore;
            // Turns a thing toward lying or upright. A mug ends with its handle, which is at its side, level. Returns whether it still turns.
            static bool Settle(ref Prop p,float dt)
            {
                float goal=!p.Fallen?0:p.Kind.Flat?.35f:PI/2,lean=p.Lean,spin=p.Spin; // A plate only tilts in the air.
                p.Lean+=Math.Clamp(goal-p.Lean,-7*dt,7*dt);
                if(p.Fallen && !p.Kind.Flat)
                {
                    float rest=Abs(p.Spin)<PI/2?0:p.Spin>0?PI:-PI;                    // Nearest turn with the handle level.
                    p.Spin+=Math.Clamp(rest-p.Spin,-7*dt,7*dt);
                }
                return Abs(lean-p.Lean)+Abs(spin-p.Spin)>1e-5f;
            }
            // Stops a thing at the raised edge of what it stands on, or lets it hop over when it comes fast enough or the lurch is hard enough.
            static void Edge(ref Prop p,in Slab s,V felt,float weight)
            {
                if(s.Lip==0)return;
                float r=p.Kind.Radius;
                // at, v, push: its place, speed and pull across this edge. edge: where the edge is. way: -1 or 1, toward the outside.
                bool Pass(ref float at,float edge,ref float v,float push,int way,float lip)
                {
                    if((at-edge)*way<-r || v*way<=0)return false;
                    if(v*v>=G*lip || push*way>Tip*weight)return true;
                    at=edge-way*r;v*=-.2f;
                    return false;
                }
                bool over=Pass(ref p.At.X,s.Left,ref p.Speed.X,felt.X,-1,s.Lip)|Pass(ref p.At.X,s.Right,ref p.Speed.X,felt.X,1,s.Lip)|
                    Pass(ref p.At.Z,s.Aft,ref p.Speed.Z,felt.Z,-1,s.Lip)|Pass(ref p.At.Z,s.Fore,ref p.Speed.Z,felt.Z,1,s.Lip);
                if(over){p.Over=true;p.Speed.Y=Sqrt(2*G*s.Lip);} // Just high enough to clear it.
            }
            // Keeps a thing out of the walls, the furniture and the other things.
            void Bump(ref Prop p,int self,float dt)
            {
                float r=p.Kind.Radius,foot=p.At.Y-p.Reach,head=p.At.Y+p.Reach;
                Wall(ref p.At.X,ref p.Speed.X,walls.Left+r,walls.Right-r);
                Wall(ref p.At.Z,ref p.Speed.Z,walls.Aft+r,walls.Fore-r);
                foreach(var s in solids)
                {
                    if(foot>=s.Top-.004f || head<=s.Low)continue;
                    // Depth inside each side, metres. The shallowest is the way out.
                    float left=p.At.X+r-s.Left,right=s.Right-p.At.X+r,aft=p.At.Z+r-s.Aft,fore=s.Fore-p.At.Z+r;
                    float least=Min(Min(left,right),Min(aft,fore));
                    if(least<=0)continue;
                    float move=Min(least,Clear*dt);
                    if(least==left)Out(ref p.At.X,ref p.Speed.X,-move);
                    else if(least==right)Out(ref p.At.X,ref p.Speed.X,move);
                    else if(least==aft)Out(ref p.At.Z,ref p.Speed.Z,-move);
                    else Out(ref p.At.Z,ref p.Speed.Z,move);
                }
                for(int k=0;k<Props.Length;k++)
                {
                    ref var q=ref Props[k];
                    if(k==self || q.Gone || q.At.Y-q.Reach>=head-.003f || q.At.Y+q.Reach<=foot+.003f || On(p,q) || On(q,p))continue;
                    var gap=new V(p.At.X-q.At.X,0,p.At.Z-q.At.Z);
                    float far=gap.Length(),deep=r+q.Kind.Radius-far;                 // How far apart, and how far into each other, metres.
                    if(deep<=0 || far<.001f)continue;
                    gap/=far;
                    p.At+=gap*Min(deep,Clear*dt);
                    float meet=V.Dot(p.Speed-q.Speed,gap);                          // Speed at which they part.
                    if(meet<0){p.Speed-=gap*(meet*.6f);q.Speed+=gap*(meet*.6f);}
                }
            }
            static void Wall(ref float at,ref float v,float low,float high)
            {
                if(at<low){at=low;v=Abs(v)*.3f;}
                else if(at>high){at=high;v=-Abs(v)*.3f;}
            }
            // move: metres out of a solid, with its sign.
            static void Out(ref float at,ref float v,float move){at+=move;if(v*move<0)v*=-.3f;}
        }

        public readonly Room[] Rooms;
        LooseProps(params Room[] rooms)=>Rooms=rooms;
        // Puts everything back in its place, as the crew does in port.
        public void Tidy(){foreach(var room in Rooms)room.Tidy();aims=null;Fresh=Quiet=false;}
        public bool Step(Frame hull,float dt)
        {
            bool moved=false;
            foreach(var room in Rooms)moved|=room.Step(hull,dt);
            Fresh|=moved;
            return moved;
        }

        // kind, then the middle of its foot, and its heading in degrees. A handle points to starboard at 0 and aft at 90.
        static Prop Put(Kind kind,float x,float y,float z,float yaw=0)=>new Prop{Kind=kind,Home=new V(x,y,z),Turned=yaw*PI/180};
        // The things aboard this boat, or null. The Blue Heron has none: what lies on her deck are crates and fish, which slide already.
        public static LooseProps Aboard(Boat boat)=>boat==Boat.Northbound?Northbound():boat==Boat.TinMinnow?Minnow():null;

        static LooseProps Northbound()
        {
            // Sizes of the models in LooseGear, Tools/Quay/models.py.
            Kind Mug(string colour)=>new Kind("Mug"+colour,.045f,.1f,.17f,breaks:true);
            Kind plate=new Kind("Plate",.111f,.018f,.15f,true,.011f,true),fork=new Kind("Fork",.012f,.003f,.19f,true),knife=new Kind("Knife",.012f,.003f,.18f,true),
                flask=new Kind("Flask",.046f,.29f,.18f),book=new Kind("LooseGear",.12f,.013f,.21f,true,.013f),pencil=new Kind("Pencil",.004f,.0072f,.16f,true);
            const float m=NorthboundHull.Mid,b=NorthboundHull.Bridge;                // Rooms are written in model metres, forward from the transom.
            // Left, right, aft, forward, underside, top, raised edge. Measured from Tools/Quay/models.py and the walking map.
            var bridge=new[]{
                new[]{2.71f,3.35f,6.69f-m,9.45f-m,b,b+.82f,.011f},                    // Wing console along the starboard wall,
                new[]{2.978f,3.35f,6.74f-m,9.09f-m,b+.82f,b+1.19f},                  // and its raised back.
                new[]{2.87f,2.99f,8.86f-m,9.04f-m,b+.82f,b+1.12f},                   // Charger of the hand radios.
                new[]{2.76f,2.96f,7-m,7.2f-m,b+.82f,b+.93f},                         // The button marked DO NOT PRESS.
                new[]{-.16f,.37f,7.94f-m,8.46f-m,b,b+1.5f},                          // Captain's chair,
                new[]{1.96f,3.14f,3.43f-m,5.93f-m,b,b+.955f},                        // chart table
                new[]{-2.6f,-1.8f,3.28f-m,5.22f-m,b,b+.62f}};                        // and settee.
            var helm=new List<Prop>{
                Put(Mug("Teal"),2.86f,b+.82f,9.11f-m,-36),Put(Mug("Red"),2.9f,b+.82f,6.9f-m,56),
                Put(flask,2.98f,b+.82f,9.21f-m),Put(book,2.885f,b+.82f,8.62f-m,84),Put(pencil,2.89f,b+.833f,8.66f-m,132)};
            var mess=new[]{
                new[]{1.23f,3.15f,6.533f-m,7.377f-m,.94f,1.014f,.023f},               // Table,
                new[]{1.275f,3.25f,5.8f-m,6.32f-m,0,.785f},                          // the two benches
                new[]{1.275f,3.25f,7.59f-m,8.11f-m,0,.785f},
                new[]{.74f,3.26f,9.205f-m,9.87f-m,0,1.019f},                          // Galley counter,
                new[]{.74f,2.88f,9.205f-m,9.87f-m,1.019f,1.4f}};                      // and the tap, sink and cooker on it.
            var laid=new List<Prop>();
            const float tx=2.23f,tz=6.955f-m,top=1.014f;                              // Middle of the table, and its top.
            foreach(float x in new[]{-.68f,-.07f,.54f})
                foreach(int s in new[]{-1,1})                                         // Which side of the table they are laid for.
                {
                    laid.Add(Put(plate,tx+x,top,tz+s*.2f));
                    laid.Add(Put(fork,tx+x-.135f,top,tz+s*.185f,s>0?180:0));
                    laid.Add(Put(knife,tx+x+.135f,top,tz+s*.185f,s>0?180:0));
                }
            laid.Add(Put(Mug("Slate"),tx-.47f,top,tz-.3f,-126));laid.Add(Put(Mug("Red"),tx-.3f,top,tz+.02f,-34));
            laid.Add(Put(Mug("Cream"),tx+.27f,top,tz+.3f,131));laid.Add(Put(Mug("Cream"),tx-.86f,top,tz+.3f,-57));
            laid.Add(Put(Mug("Teal"),tx+.76f,top,tz-.31f,74));
            laid.Add(Put(flask,tx+.62f,top,tz-.035f));
            for(int i=0;i<5;i++)laid.Add(Put(plate,3.05f,1.019f+.011f*i,9.52f-m));     // The stack beside the cooker.
            return new LooseProps(
                new Room(-.95f,3.3f,1.45f-m,9.45f-m,b,bridge,helm),
                new Room(-.9f,3.3f,5.8f-m,9.87f-m,0,mess,laid));
        }
        static LooseProps Minnow()
        {
            // Loft.Personal.cs draws these two and Loft.House.cs the console.
            var console=new[]{
                new[]{-1.27f,1.27f,3.32f,4.32f,0,1.06f},                              // Its top,
                new[]{-.632f,-.492f,3.497f,3.637f,1.06f,1.082f,.012f},                // the mug's pad and ring,
                new[]{-1.249f,-1.111f,3.705f,3.843f,1.06f,1.102f,.01f},               // the flask's socket,
                new[]{-1.25f,-.5f,4.02f,4.32f,1.06f,1.45f},                           // the chart board,
                new[]{-.44f,1.27f,3.33f,4.32f,1.06f,1.45f}};                          // and the gauges, throttle and radio.
            return new LooseProps(new Room(-1.3f,1.3f,.96f,4.32f,0,console,new List<Prop>{
                Put(new Kind("Coffee mug",.053f,.115f,.2f,breaks:true),-.562f,1.082f,3.567f),
                Put(new Kind("Vacuum flask",.061f,.334f,.24f),-1.18f,1.102f,3.774f)}));
        }
    }
}
