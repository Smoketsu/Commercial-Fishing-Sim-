using static System.MathF;
using static Minnow.InletMotionSet;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        void Worker(int id,int dock)
        {
            bool sol=id==0;
            V p=sol?P(-13.8f,.703f,1.3f):P(-13,.703f,10.85f);
            int bib=sol?0xf5ad27:0x2f5363,coat=sol?0x374954:0x345b72;
            int hat=sol?0xbc4321:0xe4a326,skin=sol?0xd19468:0xa46544,hair=sol?0x613926:0x302525;
            int root=Begin(sol?"Sol • weigh-in":"Mac • line tender",p,InletMotion.Worker,id,dock,100);
            void Piece(Joint j,int offset=0)=>Begin(j.ToString(),default,InletMotion.Joint,Slot(id,j,offset),root);
            if(!sol)
            {
                Put(root,"QuayFairlead",Fairlead.X,0,Fairlead.Z);
                Pole(iron,Fairlead-Y*.51f,Fairlead,.072f);
                Pole(iron,Fairlead-X*.2f,Fairlead+X*.2f,.048f);
            }
            Piece(Joint.Boots);
            for(int s=-1;s<=1;s+=2)
            {
                V ankle=Boot(s);
                Box(0x191f23,ankle+P(0,-.106f,.065f),P(.18f,.058f,.35f));
                Ball(iron,ankle+P(0,-.056f,.078f),P(.096f,.085f,.175f),10);
                Pole(iron,ankle-Y*.052f,ankle+Y*.144f,.088f,10,.103f);
                Pole(0x131e23,ankle+Y*.12f,ankle+Y*.15f,.106f,10);
            }
            Piece(Joint.Chest);
            Ball(bib,Y*.021f,P(.26f,.178f,.186f),12);
            Pole(bib,Y*.04f,Y*.38f,.234f,12,.219f);
            Pole(coat,Y*.36f,Y*.498f,.228f,12,.26f);
            Ball(coat,Y*.47f,P(.3f,.117f,.224f),12);
            Pole(iron,Y*.525f,Y*.615f,.166f,12,.178f);
            Pole(bib,Y*.34f,Y*.376f,.239f,12);
            for(int s=-1;s<=1;s+=2)
            {
                Pole(bib,P(s*.141f,.35f,.169f),P(s*.173f,.565f,.094f),.035f,6);
                Pole(bib,P(s*.173f,.565f,.094f),P(s*.131f,.344f,-.18f),.034f,6);
                B(iron,s*.148f,.42f,.152f,.085f,.057f,.068f);
            }
            B(Shade(bib,.89f),0,.278f,.222f,.19f,.13f,.023f);
            B(white,0,.318f,.236f,.157f,.023f,.012f);
            Piece(Joint.Head);
            Ball(skin,P(0,.128f,.031f),P(.173f,.203f,.165f),12,9);
            Ball(hair,P(0,.059f,.07f),P(.169f,sol?.148f:.112f,.152f),12,8);
            Ball(skin,P(0,.139f,.199f),P(.041f,.047f,.049f));
            Ball(0x442822,P(0,.057f,.219f),P(.048f,.012f,.006f));
            for(int s=-1;s<=1;s+=2)
            {
                Ball(skin,P(s*.164f,.13f,.026f),P(.031f,.055f,.039f));
                Ball(skin,P(s*.079f,.124f,.155f),P(.063f,.041f,.039f));
                Ball(0x241e1c,P(s*.073f,.174f,.181f),P(.015f,.018f,.011f));
                Ball(white,P(s*.073f+.004f,.18f,.19f),new V(.0042f),5,4);
                Box(hair,P(s*.077f,.209f,.174f),P(.074f,.017f,.023f),Q.CreateFromAxisAngle(Z,s*.09f));
                Pole(hair,P(s*.009f,.102f,.218f),P(s*.072f,.081f,.202f),.022f);
            }
            Ball(hat,P(0,.281f,.023f),P(.188f,.132f,.182f),14,8);
            Pole(hat,P(0,.231f,.019f),P(0,.311f,.019f),.196f,18);
            for(int i=0;i<36;i++)
            {
                V v=P(.194f*Cos(i*PI/18),.232f,.019f+.194f*Sin(i*PI/18));
                Pole(Shade(hat,.86f),v,v+Y*.079f,.006f,4);
            }
            B(white,.064f,.273f,.208f,.059f,.045f,.026f);
            for(int s=-1;s<=1;s+=2)
            {
                int k=s<0?0:5;
                Piece(Joint.Thigh,k);
                Pole(bib,V.Zero,Z,.125f,9,.11f);
                Ball(bib,Z*.98f,P(.113f,.113f,.26f));
                Piece(Joint.Calf,k);
                Pole(bib,V.Zero,Z*.76f,.107f,9,.121f);
                Pole(Shade(bib,.81f),Z*.65f,Z*.77f,.123f,9);
                Piece(Joint.Arm,k);
                Ball(coat,Z*.053f,P(.113f,.113f,.304f));
                Pole(coat,V.Zero,Z,.118f,9,.096f);
                Ball(coat,Z*.986f,P(.095f,.095f,.252f));
                Piece(Joint.Cuff,k);
                Pole(coat,V.Zero,Z*.743f,.091f,9,.08f);
                Pole(iron,Z*.67f,Z,.084f,9,.062f);
                Pole(sol?ochre:red,Z*.706f,Z*.766f,.086f);
                Piece(Joint.Glove,k);
                Ball(iron,V.Zero,P(.072f,.076f,.098f));
                Ball(0x41505a,P(-s*.048f,.044f,.021f),P(.039f,.034f,.065f));
                for(int j=-1;j<=1;j++)
                    Ball(0x232e36,P(-s*.032f,-.04f,j*.042f),P(.052f,.034f,.026f));
            }
            if(sol)
            {
                Piece(Joint.Tote);Tote(V.Zero);Put(Parts.Count-1,"QuayBoxFull",0,0,0);
                for(int i=0;i<20;i++)
                {
                    V fish=P((i%4-1.5f)*.108f,.37f+.014f*Sin(i),(i/4-2)*.122f);
                    Ball(i%3==1?0x82a7a1:0xc2d1ca,fish,P(.067f,.044f,.091f),6,4);
                }
            }
            else foreach(Joint j in new[]{Joint.Hawser,Joint.Lead,Joint.Slack,Joint.Spill})
            {
                Piece(j);
                Pole(0xc7ac7d,V.Zero,Z,.023f,8);
                for(int i=0;i<13;i++)Pole(wood,Z*(i/13f),Z*((i+.19f)/13f),.0236f,7);
            }
        }
    }
}
