using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // All joints are in a fixed boot frame, facing +Z. No solver history on join or skip.
    public sealed partial class InletMotionSet
    {
        public enum Joint { Chest,Head,Thigh,Calf,Arm,Cuff,Glove,ThighR,CalfR,ArmR,CuffR,GloveR,
                            Tote,Hawser,Lead,Slack,Spill,Boots,Count }
        // True for the straight pieces of Mac's rope, which hide while the round one is drawn.
        public static bool Line(int slot){var j=(Joint)(slot%(int)Joint.Count);return j>=Joint.Hawser && j<=Joint.Spill;}
        // True for the parts of the worker's own body, which hide while their crew model shows. The tote and the ropes stay.
        public static bool Flesh(int slot){var j=(Joint)(slot%(int)Joint.Count);return j<Joint.Tote || j==Joint.Boots;}
        public const float Hip=.91f;                         // Height of a standing worker's hips above the planks, metres.
        public static int Slot(int who,Joint j,int offset=0)=>who*(int)Joint.Count+(int)j+offset;
        public static V Boot(int s)=>new V(s*.187f,.135f,.024f*s);
        public static V Fairlead=>new V(-.39f,.52f,1.22f);
        public static V Coil=>new V(.85f,.31f,.4f);
        readonly InletPose[] joints=new InletPose[2*(int)Joint.Count];
        void JointAt(int k,V p,Q q,float scale=1)
        {
            joints[k]=new InletPose{Position=p,Rotation=q,Scale=new V(1,1,scale),Visible=true,Water=-1};
        }
        void Link(int k,V a,V b)
        {
            V d=b-a;
            JointAt(k,a,Turn(Atan2(d.X,d.Z),-Atan2(d.Y,Sqrt(d.X*d.X+d.Z*d.Z))),d.Length());
        }
        void Pair(int k,V a,V b,V hint,float length)
        {
            V axis=b-a;
            V fold=V.Normalize(hint-axis*(V.Dot(axis,hint)/axis.LengthSquared()));
            V hinge=(a+b)*.5f+fold*Sqrt(Max(0,length*length-axis.LengthSquared()*.25f));
            Link(k,a,hinge);Link(k+1,hinge,b);
        }
        void ShiftCrew(in InletFrame f)
        {
            float t=f.Shift;
            for(int id=0;id<2;id++)JointAt(Slot(id,Joint.Boots),V.Zero,Q.Identity); // The boots never move.
            // Reach, compress, lift, turn, settle on the scale. Open both hands before looking away.
            float u=t%13.4f;
            float focus=S(.42f,1.98f,u)*S(6.82f,5.12f,u)+S(7.56f,8.82f,u)*S(12.91f,11.64f,u);
            float grip=S(.82f,2.11f,u)*S(6.36f,5.16f,u)+S(7.85f,8.93f,u)*S(12.7f,11.62f,u);
            float lift=S(2.25f,3.46f,u)*S(5.1f,4.02f,u)+S(9.03f,9.98f,u)*S(11.53f,10.58f,u);
            float side=1-2*S(3.03f,4.38f,u)*S(10.93f,9.61f,u);
            V bin=new V(.435f*side,.30f+.474f*lift,.71f-.217f*lift);
            JointAt(Slot(0,Joint.Tote),bin,Q.Identity);
            float crouch=focus*(1-.94f*lift);
            V hip=new V(.121f*side*focus,.91f-.256f*crouch,-.118f*crouch);
            float yaw=.43f*side*focus-.29f*(1-focus)*Cos(t*1.4f);
            float bend=.065f+.959f*crouch+.194f*lift+.017f*Sin(t*3);
            Q body=Turn(yaw,bend,-.043f*side*focus);
            V gaze=new V(.57f*side*focus+.48f*(1-focus)*Sin(.94f*t),.16f+.69f*focus+.13f*lift,0);
            Torso(0,hip,body,gaze);
            for(int s=-1;s<=1;s+=2)
            {
                V rest=hip+V.Transform(new V(s*.322f,-.17f,.19f),body);
                V handle=bin+new V(s*.32f,.288f,-.085f);
                V hand=V.Lerp(rest,handle,grip)+Y*(.21f*Sin(grip*PI));
                Limbs(0,s,hip,body,hand,Turn(yaw*(1-grip),.33f));
            }

            // Hand over hand. Each glove releases on the forward stroke and closes to draw.
            float a=t*2*PI/3.85f;
            float draw=Sin(a*2-.68f);
            hip=new V(.061f*Sin(a),.847f+.04f*draw,-.066f+.045f*draw);
            body=Turn(-.34f*Cos(a),.55f+.097f*draw+(f.Storm?.09f:0),-.08f*Sin(a));
            Torso(1,hip,body,new V(-.18f+.36f*Sin(t*.86f),.48f+.21f*draw-.36f*S(.76f,1,Cos(.71f*t)),0));
            V Pull(int s)=>new V(s*.149f,.88f+.059f*draw+.112f*Max(0,s*Sin(a)),.506f+s*.189f*Cos(a));
            V left=Pull(-1),right=Pull(1);
            for(int s=-1;s<=1;s+=2)
                Limbs(1,s,hip,body,Pull(s),Turn(-.2f*s,.62f));
            // Smoothly exchange which hand takes the strain. The free span sags onto the flaked coil.
            float order=S(-.19f,.19f,Cos(a));
            V near=V.Lerp(left,right,1-order),far=V.Lerp(left,right,order);
            Link(Slot(1,Joint.Lead),Fairlead,far);
            Link(Slot(1,Joint.Hawser),left,right);
            V sag=(near+Coil)*.5f-Y*(.155f+.062f*draw);
            Link(Slot(1,Joint.Slack),near,sag);Link(Slot(1,Joint.Spill),sag,Coil);
        }
        const float Laid=4.64f;                              // The rope's usual length from the first point to the last, metres.
        public const int RopePoints=96;                      // Points along Mac's rope.
        static readonly V[] knots=new V[18];                 // The rope's corners before it is rounded off, from the sea to the coil.
        /// <summary>Lays Mac's rope for time t, after Sample: up from the water, over the fairlead, through the hands and round the coil.
        /// path: gets RopePoints points in Mac's own frame. along: gets the metres of rope from the first point to each. Returns how far the rope has run toward the coil, metres.</summary>
        public float Rope(float t,V[] path,float[] along)
        {
            float a=t*2*PI/3.85f,cos=Cos(a);                 // As in ShiftCrew.
            int offset=Sin(a)>0?5:0;                         // Which glove draws: 5 is the right, 0 the left. It moves toward the body.
            V holds=joints[Slot(1,Joint.Glove,offset)].Position,free=joints[Slot(1,Joint.Glove,5-offset)].Position;
            float near=S(.35f,.95f,Abs(cos));                // The other glove is on the rope too while they change over.
            bool ahead=free.Z>holds.Z;                       // It is about to take over, on the sea side. Otherwise it has just let go.
            const float ring=.4f;                            // Radius of the coil, metres.
            V On(float degrees,float r,float y)=>new V(Coil.X+r*Cos(degrees*PI/180),y,Coil.Z+r*Sin(degrees*PI/180)); // A spot on the coil.
            V landing=On(170,ring,.315f),last=ahead?holds:V.Lerp(holds,free,near),sag=V.Lerp(last,landing,.55f)-Y*.13f; // last: where the rope leaves the hands.
            int n=0;
            knots[n++]=Fairlead+new V(0,-1.6f,.72f);knots[n++]=Fairlead+new V(0,-.031f,.087f);
            knots[n++]=Fairlead+new V(0,.015f,.043f);        // Over the roller of QuayFairlead: axis .07 under Fairlead, radius .055.
            knots[n++]=V.Lerp(V.Lerp(Fairlead,holds,.5f),free,ahead?near:0);
            knots[n++]=holds;
            knots[n++]=V.Lerp(V.Lerp(holds,sag,.5f),free,ahead?0:near);
            knots[n++]=sag;
            for(;n<knots.Length;n++)knots[n]=On(170-(n-7)*16,ring-.004f*(n-7),.315f-.0035f*(n-7)); // Along the top turn, sinking in at the end.
            float length=0,leaves=0,coiled=0;                // The whole rope, the rope up to where it leaves the hands, and the rope on the coil, metres.
            for(int i=1;i<knots.Length;i++)
            {
                float piece=V.Distance(knots[i-1],knots[i]);
                length+=piece;
                if(i<5)leaves+=piece;else if(i==5 && !ahead)leaves+=piece*near;
                if(i>7)coiled+=piece;
            }
            float step=length/(path.Length-1),past=0;        // Metres between points, and from the sea to the last corner passed.
            for(int i=0,k=1;i<path.Length;i++)
            {
                float span=V.Distance(knots[k-1],knots[k]);
                while(i*step>past+span && k<knots.Length-1){past+=span;k++;span=V.Distance(knots[k-1],knots[k]);}
                path[i]=V.Lerp(knots[k-1],knots[k],Min(1,(i*step-past)/span));
            }
            for(int pass=0;pass<2;pass++)                    // Round the corners off.
            {
                V back=path[0];
                for(int i=1;i<path.Length-1;i++){V now=path[i];path[i]=(back+now*2+path[i+1])*.25f;back=now;}
            }
            along[0]=0;
            for(int i=1;i<path.Length;i++)along[i]=along[i-1]+V.Distance(path[i-1],path[i]);
            // The way to the coil grows and shrinks with the hands. The slack takes that up, so the rope on the coil only ever moves on.
            float all=along[path.Length-1],give=Laid-all,landed=all-coiled; // all: the rope as drawn. give: metres the slack takes up. landed: where the coil begins.
            for(int i=1;i<path.Length;i++)along[i]+=give*Max(0,Min(1,(along[i]-leaves)/(landed-leaves)));
            float half=Floor(a/PI);                          // Pulls finished. Each draws .378 m, twice the hands' swing.
            return .189f*(2*half+1-Cos(a-half*PI));
        }
        void Torso(int id,V hip,Q body,V gaze)
        {
            JointAt(Slot(id,Joint.Chest),hip,body);
            JointAt(Slot(id,Joint.Head),hip+V.Transform(Y*.594f,body),Turn(gaze.X,gaze.Y));
        }
        void Limbs(int id,int s,V hip,Q body,V hand,Q glove)
        {
            int offset=s<0?0:5;
            V shoulder=hip+V.Transform(new V(s*.241f,.468f,0),body);
            Pair(Slot(id,Joint.Thigh,offset),hip+X*(s*.128f),Boot(s),Z+X*(s*.29f),.399f);
            Pair(Slot(id,Joint.Arm,offset),shoulder,hand,new V(s*.39f,-.72f,-1),.353f);
            JointAt(Slot(id,Joint.Glove,offset),hand,glove);
        }
    }
}
