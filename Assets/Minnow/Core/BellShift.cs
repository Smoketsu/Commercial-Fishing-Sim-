using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The same rigid parts drive Unity, the portable shift test and the offline viewer.
    // Chart-space metres, +X east, +Y up, +Z north. Cosmetic only.
    public static class BellShift
    {
        public const float Period=24;
        public const int Limit=128;
        public struct Piece
        {
            public string Paint;
            public V Center,Right,Up,Forward;
            public bool Round;
            public int Who; // 0 is gear. 1 to 3 is a part of that worker, which hides while their crew model shows.
        }
        // Where one worker's joints are, for the crew models. Facing: unit, level. Left and right are the worker's own. LeftHolds, RightHolds: that hand goes to its point, and otherwise hangs.
        public struct Body
        {
            public V Facing,Waist,Chest,LeftFoot,RightFoot,LeftHand,RightHand;
            public bool LeftHolds,RightHolds;
        }
        public const int Workers=3;
        public const float Hip=.87f; // Height of a standing worker's waist, metres.
        const string Rubber="191E22",Jacket="FC702B",Shell="F9CC52",Stripe="E4E3CE",Bib="264050",
                     Glove="235979",Steel="536979";
        static readonly V X=V.UnitX,Y=V.UnitY,Z=V.UnitZ;
        static float Ease(float t)
        {
            t=Max(0,Min(1,t));return t*t*(3-2*t);
        }
        public static float Cart(float t)=>198+10*(Ease((t-2)/9)-Ease((t-13)/9));
        public static float Lift(float t)=>2.1f*(Ease((t-3)/5)-Ease((t-14)/5));
        // Fills dst with every part at this moment, and crew, if given, with the workers. Returns the number of parts.
        public static int Sample(float seconds,Piece[] dst,Body[] crew=null)
        {
            float t=seconds%Period;
            int count=0,who=0; // Parts so far, and whose parts are being added.
            void Add(string paint,V p,V a,V b,V c,bool round=false)
            {
                dst[count++]=new Piece{Paint=paint,Center=p,Right=a,Up=b,Forward=c,Round=round,Who=who};
            }
            void Box(string paint,V p,float x,float h,float z)=>Add(paint,p,x*X,h*Y,z*Z);
            void Rod(string paint,V p,V q,float diameter)
            {
                V v=q-p,u=V.Normalize(V.Cross(v,Abs(v.Z)>.96f*v.Length()?X:Z));
                Add(paint,(p+q)*.5f,u*diameter,v,V.Normalize(V.Cross(u,v))*diameter,true);
            }
            void Worker(V ground,V facing,float step,float lean,int role)
            {
                V side=V.Cross(facing,Y);
                float lift=.034f*Abs(step);
                V waist=ground+Y*(Hip+lift),chest=waist+Y*.49f+facing*lean;
                who=role+1;
                var body=new Body{Facing=facing,Waist=waist,Chest=chest,LeftHolds=true,RightHolds=role!=1}; // The signaller waves with the left hand.
                Rod(Bib,waist-Y*.12f,chest,.45f);
                Rod(role==1?Shell:Jacket,waist,chest+Y*.09f,.49f);
                Rod(Stripe,waist+Y*.09f+facing*lean*.2f,waist+Y*.145f+facing*lean*.3f,.505f);
                V head=chest+Y*.25f+facing*.06f;
                Rod(Bib,head-Y*.16f,head+Y*.11f,.284f);
                Rod("BD8460",head+facing*.09f-Y*.083f,head+facing*.09f+Y*.08f,.19f);
                Rod(role==1?Stripe:Shell,head+Y*.068f,head+Y*.19f,.32f);
                Rod(role==1?Stripe:Shell,head+Y*.061f,head+Y*.092f,.36f);
                for(int s=-1;s<=1;s+=2)
                {
                    float swing=s*step;
                    // Lock the planted boot against trolley travel. Ease the lifted boot forward.
                    float stride=0,clearance=0;
                    if(role==0)
                    {
                        float phase=(ground.X-196.18f)*.8f+(s>0?.5f:0);
                        phase-=Floor(phase);
                        stride=1.25f*(.25f-phase+Ease(2*phase-1));
                        if(phase>.5f)clearance=.115f*Sin(PI*(phase-.5f)*2);
                    }
                    V hip=waist+side*(s*.12f),foot=ground+side*(s*.15f)+facing*stride+Y*(.13f+clearance);
                    V knee=(hip+foot)*.5f+facing*(.08f+.09f*(1-Abs(step)));
                    Rod(Jacket,hip,knee,.214f);Rod(Bib,knee,foot,.183f);
                    Rod(Rubber,foot-Y*.034f,foot+Y*.21f,.194f);
                    Add(Rubber,foot-Y*.063f+facing*.057f,facing*.29f,Y*.135f,side*.185f);
                    V shoulder=chest+side*(s*.218f);
                    V hand=shoulder+facing*(.11f-.27f*swing)-Y*.535f;
                    if(role==0)hand=ground+facing*.53f+side*(s*.235f)+Y*1.04f;
                    if(role==1&&s>0)hand=shoulder+side*.24f+facing*.35f+Y*(.13f+.24f*Sin(t*2.3f)); // Out to the side, so the glove passes clear of the face.
                    if(role==2)hand=shoulder+facing*.32f-Y*(.25f+.095f*Cos(2*t+s));
                    if(s>0){body.LeftFoot=foot;body.LeftHand=hand;}else{body.RightFoot=foot;body.RightHand=hand;} // side points left.
                    V elbow=V.Lerp(shoulder,hand,.5f)-Y*.123f-facing*.105f;
                    Rod(role==1?Shell:Jacket,shoulder,elbow,.169f);
                    Rod(Bib,elbow,hand,.144f);Rod(Stripe,elbow,V.Lerp(elbow,hand,.19f),.154f);
                    Rod(Glove,hand-Y*.068f,hand+Y*.072f,.145f);
                }
                if(crew!=null)crew[role]=body;
                who=0;
            }
            float x=Cart(t),sweep=(x-198)*2*PI/1.25f;
            V cart=new V(x,.65f,306);
            Box(Steel,cart+Y*.45f,2.08f,.15f,1.52f);
            Box("387E84",cart+Y*.91f,1.94f,.82f,1.42f);
            Box(Stripe,cart+Y*1.33f,1.99f,.07f,1.5f);
            for(int s=-1;s<=1;s+=2)
            {
                for(int end=-1;end<=1;end+=2)
                {
                    V c=cart+X*(end*.71f)+Z*(s*.68f)+Y*.205f;
                    Rod(Rubber,c-Z*.098f,c+Z*.098f,.41f);
                    Rod(Steel,c-Z*.11f,c+Z*.11f,.16f);
                }
                Rod(Steel,cart-X*.9f+Z*(s*.32f)+Y*.44f,cart-X*1.29f+Z*(s*.32f)+Y*1.04f,.068f);
            }
            for(int i=0;i<6;i++)Box(Steel,cart+X*(i*.35f-.875f)+Y*.868f,.044f,.79f,1.445f);
            for(int i=0;i<4;i++)Box(Steel,cart+Z*(i*.4f-.6f)+Y*.868f,1.962f,.79f,.041f);
            for(int i=0;i<5;i++)Box(Stripe,cart+X*(i*.34f-.68f)+Y*1.37f+Z*(.16f*Sin(i*3.4f)),.345f,.105f+.05f*Cos(i*3),.85f);
            for(int side=-1;side<=1;side+=2)Box(Steel,loadGuide(side),.095f,.83f,1.31f);
            V loadGuide(int s)=>new V(206+s*.54f,1.26f+Lift(t),310);
            V grip=cart-X*1.29f+Y*1.04f;
            Rod(Rubber,grip-Z*.37f,grip+Z*.37f,.08f);
            Worker(cart-X*1.82f,X,Sin(sweep)*Min(1,Min(x-198,208-x)*3),.105f,0);
            Worker(new V(207.3f,.65f,312.6f),V.Normalize(-X-Z),0,.025f,1);
            Worker(new V(200.3f,.65f,290),-X,0,.17f+.066f*Sin(t*2),2); // Far enough back that the leaning face and the gloves stay out of the bins, which end at 199.6.
            V load=new V(206,1.26f+Lift(t),310);
            Box(BeamColour,new V(206,.72f,310),1.68f,.14f,1.48f);
            Box(Glove,load,1.49f,.92f,1.28f);
            Box(Stripe,load+Y*.41f,1.54f,.12f,1.32f);
            V ring=load+Y*1.61f;
            for(int i=-1;i<=1;i+=2)for(int j=-1;j<=1;j+=2)
                Rod(Shell,ring,load+X*(i*.69f)+Z*(j*.59f)+Y*.4f,.046f);
            Rod(Rubber,ring,new V(206,6,310),.049f);
            Rod(Jacket,ring-Y*.12f,ring+Y*.13f,.185f);
            return count;
        }
        const string BeamColour="594539";
    }
}
