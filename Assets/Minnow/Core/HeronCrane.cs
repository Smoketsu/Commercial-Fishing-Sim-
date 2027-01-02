using System;
using System.Collections.Generic;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow.Heron
{
    // The Blue Heron's folding crane on the port side, which holds the nets and the dredge over the stern.
    // It turns on its post, both booms fold, a beam slides out of the outer one, and the two cylinders and the hanging block follow.
    // Only for the picture, like HeronNets, which tells it where to go. CraneView bends the model by it. Nobody bumps into it, and nothing of it is in the packet.
    // Model metres, Z from the transom.
    public sealed class HeronCrane
    {
        // The stiff parts of the model. Fixed: the post, the pipes to the wheelhouse, and the exhaust stack that is in the same model. Wheel: the sheave in the block.
        public enum Bone {Fixed,Crown,Inner,Outer,Tip,Block,Wheel,HeelBarrel,HeelRod,KneeBarrel,KneeRod}
        public const int Bones=11;
        // Where the model has its joints while the crane rests: foot of the inner boom, elbow, end of the outer boom, axle of the sheave.
        public static readonly V Foot=new V(-2.88f,3.48f,9.63f),Elbow=new V(-3,5.95f,5.1f),End=new V(-3.17f,5.21f,1.85f),Axle=new V(-3.17f,3.97f,1.85f);
        // The pins at both ends of the two cylinders: the one that lifts the inner boom, and the one over the elbow.
        static readonly V heelLow=new V(-2.88f,2.86f,9.52f),heelHigh=new V(-2.91f,3.76f,8.41f),kneeLow=new V(-3.01f,6.22f,4.97f),kneeHigh=new V(-3.08f,5.9f,3.6f);
        static readonly V mast=new V(.064f,6.552f,13.095f),cable=new V(-2.966f,6.165f,5.15f); // Both ends of the cable from the mast to the elbow.
        public const float Slide=2.75f;          // Most that the beam slides out, metres.
        public const float Groove=.36f;          // Radius at which ropes and nets run over the sheave, metres.
        const float straight=.985f;              // The booms stretch at most to this share of their length. Beyond that the beam slides out.
        static readonly float inner=(Elbow-Foot).Length(),outer=(End-Elbow).Length();
        static readonly V rest=Polar(End-Foot);  // The end at rest: angle round the post, metres from it, metres over the foot.
        static readonly V across=V.Normalize(V.Cross(new V(End.X-Foot.X,0,End.Z-Foot.Z),V.UnitY)); // Both booms fold round this axis. A positive turn lifts them.
        static readonly float innerUp=Rise(Elbow-Foot),outerUp=Rise(End-Elbow); // How steep the booms are at rest, radians.

        readonly (Q Turn,V Shift)[] pose=new (Q,V)[Bones]; // See Pose.
        V at=rest,speed;                         // The end as in rest, and how fast that changes.
        V down=-V.UnitY;                         // The way the block hangs.
        float bent;                              // How far a load presses it down now, metres.
        float twist;                             // How far the block is turned on its swivel, radians.
        float spin,fed;                          // Turn of the sheave, radians, and what Feed heard last.
        bool known;                              // Step has run.

        public float Out {get;private set;}      // How far the beam is out, metres.
        public V Hub {get;private set;}          // Middle of the sheave now.
        public V Tip {get;private set;}          // End of the boom now.
        public V Along {get;private set;}        // The way the outer boom points.
        public V Level {get;private set;}        // The level way in which ropes and nets run over the sheave.
        public readonly List<V> Cable=new List<V>(); // Points of the cable from the mast to the elbow.

        public HeronCrane()=>Place(0);
        /// <summary>Turn and shift of a stiff part: a point p of the resting model is now at Transform(p,Turn)+Shift.</summary>
        public (Q Turn,V Shift) Pose(Bone bone)=>pose[(int)bone];

        /// <summary>One frame. over: where the end of the boom should be, null to rest. quick: how eagerly it follows, 1/s. dip: metres that a load presses it down. pull: the way the block hangs. way: the level way that a net runs over the sheave, or zero. dt: seconds since the last one.</summary>
        public void Step(V? over,float quick,float dip,V pull,V way,float dt)
        {
            V goal=over.HasValue?Polar(over.Value-Foot):rest;
            if(!known){at=goal;speed=V.Zero;known=true;}
            const float h=.01f;                  // Seconds in one step at most.
            for(float left=MathF.Min(dt,.2f);left>1e-5f;left-=h)
            {
                float d=MathF.Min(left,h);
                speed+=((goal-at)*(quick*quick)-speed*(2*quick))*d;
                speed=V.Clamp(speed,-fastest,fastest);at+=speed*d;
            }
            down=V.Normalize(V.Lerp(down,V.Normalize(pull),1-MathF.Exp(-6*dt)));
            float turned=at.X-rest.X,to=0;       // to: where the swivel should be. Half a turn makes no difference to the sheave.
            if(way.X!=0 || way.Z!=0){to=MathF.Atan2(way.X,way.Z)-turned;to-=MathF.PI*MathF.Round(to/MathF.PI);}
            twist+=(to-twist)*(1-MathF.Exp(-3*dt));
            bent+=(dip-bent)*(1-MathF.Exp(-14*dt));
            Place(bent);
        }
        /// <summary>The next Step puts it straight where it belongs.</summary>
        public void Reset()=>known=false;
        static readonly V fastest=new V(.55f,1.9f,1.7f); // Radians a second round the post, and metres a second out and up.
        /// <summary>Turns the sheave. metres: how much rope or net has run over it in all.</summary>
        public void Feed(float metres)
        {
            if(MathF.Abs(metres-fed)<1.5f)spin=(spin+(metres-fed)/Groove)%(2*MathF.PI); // Anything more is another net.
            fed=metres;
        }
        // Puts every part where the end of the boom asks for it. dip: as in Step.
        void Place(float dip)
        {
            float far=MathF.Max(1.5f,at.Y),high=at.Z-dip,d=MathF.Sqrt(far*far+high*high); // The end, seen from the foot.
            Out=Math.Clamp(d/straight-inner-outer,0,Slide);
            float rod=outer+Out;d=MathF.Min(d,(inner+rod)*.999f); // rod: length of the outer boom with its beam.
            float up=MathF.Atan2(high,far)+MathF.Acos(Math.Clamp((inner*inner+d*d-rod*rod)/(2*inner*d),-1,1)); // How steep the inner boom is.
            float fall=MathF.Atan2(high-inner*MathF.Sin(up),far-inner*MathF.Cos(up)); // And the outer one.
            Q slew=Q.CreateFromAxisAngle(V.UnitY,at.X-rest.X);
            Q first=slew*Q.CreateFromAxisAngle(across,up-innerUp),second=slew*Q.CreateFromAxisAngle(across,fall-outerUp);
            V elbow=Foot+V.Transform(Elbow-Foot,first);
            Along=V.Normalize(V.Transform(End-Elbow,second));
            Tip=elbow+V.Transform(End-Elbow,second)+Along*Out;
            Set(Bone.Fixed,Q.Identity,V.Zero,V.Zero);
            Set(Bone.Crown,slew,Foot,Foot);Set(Bone.Inner,first,Foot,Foot);
            Set(Bone.Outer,second,Elbow,elbow);Set(Bone.Tip,second,End,Tip);
            Q hang=Between(-V.UnitY,down)*slew*Q.CreateFromAxisAngle(V.UnitY,twist);
            Set(Bone.Block,hang,End,Tip);
            Hub=Tip+V.Transform(Axle-End,hang);Set(Bone.Wheel,hang*Q.CreateFromAxisAngle(V.UnitX,spin),Axle,Hub);
            Level=V.Transform(V.UnitZ,slew*Q.CreateFromAxisAngle(V.UnitY,twist));
            Ram(Bone.HeelBarrel,Bone.HeelRod,heelLow,heelHigh,Bone.Crown,Bone.Inner);
            Ram(Bone.KneeBarrel,Bone.KneeRod,kneeLow,kneeHigh,Bone.Inner,Bone.Outer);
            Cable.Clear();
            V end=Move(Bone.Inner,cable);
            for(int i=0;i<=12;i++){float u=i/12f;Cable.Add(V.Lerp(mast,end,u)-V.UnitY*(.42f*4*u*(1-u)));} // It sags 42 cm.
        }
        // A cylinder between two pins, which aims from one to the other. barrel, piston: its halves. a, b: the pins at rest. low, high: the parts they sit on.
        void Ram(Bone barrel,Bone piston,V a,V b,Bone low,Bone high)
        {
            V from=Move(low,a),to=Move(high,b);
            Q turn=pose[(int)low].Turn;turn=Between(V.Normalize(V.Transform(b-a,turn)),V.Normalize(to-from))*turn;
            Set(barrel,turn,a,from);Set(piston,turn,b,to);
        }
        // pin: a point of the resting model that the part turns round. to: where that point is now.
        void Set(Bone bone,Q turn,V pin,V to)=>pose[(int)bone]=(turn,to-V.Transform(pin,turn));
        /// <summary>Where a point of the resting model is now when it belongs to that part.</summary>
        public V Move(Bone bone,V p)=>V.Transform(p,pose[(int)bone].Turn)+pose[(int)bone].Shift;
        static Q Between(V a,V b) // The shortest turn from one way to the other.
        {
            V axis=V.Cross(a,b);return Q.Normalize(new Q(axis,1+MathF.Max(-.99f,V.Dot(a,b))));
        }
        static V Polar(V p)=>new V(MathF.Atan2(p.X,-p.Z),MathF.Sqrt(p.X*p.X+p.Z*p.Z),p.Y)*new V(-1,1,1); // Angle from straight aft, growing the way that a turn about Y does.
        static float Rise(V p)=>MathF.Atan2(p.Y,MathF.Sqrt(p.X*p.X+p.Z*p.Z));

        // ---- Which point of the model belongs to which part. ----

        /// <summary>Whether a point of the mast's model is on its stiff cable to the crane's elbow, which has to go because Cable moves.</summary>
        public static bool OnCable(V p)
        {
            V line=cable-mast;float u=(p.Z-mast.Z)/line.Z; // u: share of the way from the mast.
            return u>.006f && u<1.01f && MathF.Abs(p.X-mast.X-line.X*u)<.12f && MathF.Abs(p.Y-6.25f)<.35f;
        }

        /// <summary>Gives every point of the crane's model its part. points: model metres, at rest. faces: three points each. first, second: the two parts of each point. share: how much of it follows the second one, 0 to 1.</summary>
        public static void Bind(IReadOnlyList<V> points,IReadOnlyList<int> faces,Bone[] first,Bone[] second,float[] share)
        {
            // The model is made of some hundred separate pieces. Points at the same place belong together, and so do the three of a face.
            var head=new int[points.Count];var place=new Dictionary<(int,int,int),int>(points.Count); // head: a point that stands for the piece, or one nearer to that.
            int Find(int i){while(head[i]!=i)i=head[i]=head[head[i]];return i;}
            for(int i=0;i<head.Length;i++)
            {
                const float fine=20000;          // Places closer than 0.05 mm are one.
                var key=((int)MathF.Round(points[i].X*fine),(int)MathF.Round(points[i].Y*fine),(int)MathF.Round(points[i].Z*fine));
                head[i]=place.TryGetValue(key,out int same)?same:place[key]=i;
            }
            for(int i=0;i<faces.Count;i+=3){head[Find(faces[i+1])]=Find(faces[i]);head[Find(faces[i+2])]=Find(faces[i]);}
            var size=new Dictionary<int,(V Low,V High)>(); // Corners of the box round each piece.
            for(int i=0;i<head.Length;i++)
            {
                int k=Find(i);V p=points[i];
                size[k]=size.TryGetValue(k,out var box)?(V.Min(box.Low,p),V.Max(box.High,p)):(p,p);
            }
            var part=new Dictionary<int,Bone>();foreach(var box in size)part[box.Key]=Part(box.Value.Low,box.Value.High);
            for(int i=0;i<head.Length;i++)
            {
                var (low,high)=size[Find(i)];
                first[i]=second[i]=part[Find(i)];share[i]=0;
                // The bright rod of a cylinder gets longer: one end stays with the barrel, the other with the eye.
                bool heel=first[i]==Bone.HeelRod,knee=first[i]==Bone.KneeRod;
                if(!heel && !knee || (high-low).Z<.35f)continue;
                V a=heel?heelLow:kneeLow,b=heel?heelHigh:kneeHigh;
                first[i]=heel?Bone.HeelBarrel:Bone.KneeBarrel;share[i]=Math.Clamp((V.Dot(points[i]-a,b-a)/(b-a).LengthSquared()-.66f)/.22f,0,1);
            }
        }
        // The part that a piece belongs to. low, high: corners of the box round it.
        static Bone Part(V low,V high)
        {
            V mid=(low+high)*.5f,size=high-low;
            if(mid.X>0 || low.Y<1 || high.Z>10.3f || high.Y<3.145f)return Bone.Fixed;
            // The plates that hold a cylinder's pins, and the clips of the hoses, are close to it but not part of it.
            bool plate=size.X<.06f && size.Y>.25f || size.Z<.06f && size.Y>.18f;
            if(!plate && size.Z<1)
                foreach(var (a,b,barrel,rod) in new[]{(heelLow,heelHigh,Bone.HeelBarrel,Bone.HeelRod),(kneeLow,kneeHigh,Bone.KneeBarrel,Bone.KneeRod)})
                {
                    float u=V.Dot(mid-a,b-a)/(b-a).LengthSquared();V off=mid-V.Lerp(a,b,u);off.X*=.6f; // Its hoses are beside it.
                    if(u>-.05f && u<1.05f && off.Length()<.18f)return u>.76f?rod:barrel;
                }
            if(mid.Z>9)
                return size.X<.07f && size.Z>.3f && high.Y>3.7f || mid.Z<9.5f && mid.Z>9.4f && mid.Y>3.44f && size.Z>.08f?Bone.Inner:Bone.Crown;
            if(mid.Z>4.5f && high.Z>5.09f)return Bone.Inner;
            if(mid.Z>2.15f || low.Y>5.28f)return Bone.Outer;
            if(low.Y>4.95f)return Bone.Tip;
            return size.Y>.8f && size.Z>.8f?Bone.Wheel:Bone.Block;
        }
    }
}
