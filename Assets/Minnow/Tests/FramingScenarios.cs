using System;
using System.Numerics;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void FocusAndRelease()
        {
            foreach(int fps in new[]{30,60,144})
            {
                var focus=new FightFraming();
                var target=new V(2,-4,6);
                float before=78;
                for(int i=0;i<fps*2;i++)
                {
                    focus.Step(target,target,true,1f/fps);
                    float after=focus.VerticalFov(78);
                    Check(after<=before && after>=62 && before-after<50f/fps,"Zoom jumped");
                    Check(focus.VerticalFov(55)==55,"Narrow view over-zoomed");
                    before=after;
                }
                var centred=V.Transform(target,Q.Inverse(focus.Rotation));
                Check(Math.Abs(before-62)<.04f && centred.Z>0 && Math.Abs(centred.Y)<1.5f &&
                    centred.X>0 && centred.X<target.X,"View missed or locked to fish");
                // Free look, targets behind the camera and loss of ownership.
                for(int i=0;i<fps*4;i++) focus.Step(-target,-target,true,1f/fps);
                Check(Math.Abs(focus.VerticalFov(78)-78)<.001f && Q.Dot(focus.Rotation,Q.Identity)>.9999f,
                    "Turn-away held focus");
                for(int i=0;i<fps;i++) focus.Step(target,target,true,1f/fps);
                for(int i=0;i<fps*4;i++) focus.Step(target,target,false,1f/fps);
                Check(focus.VerticalFov(105)>104.999f && Q.Dot(focus.Rotation,Q.Identity)>.9999f,
                    "Focus survived release");
            }
            // Wherever the player looks, a fish level with their feet or behind them never turns the view. One 5 m ahead still does.
            for(int look=-80;look<=80;look+=5)              // How far down the player looks, degrees.
            for(float ahead=-12;ahead<=5;ahead+=.25f)       // Metres from the feet to the fish.
            {
                var level=new V(.1f,-2.9f,ahead);
                var local=V.Transform(level,Q.CreateFromAxisAngle(V.UnitX,-look*MathF.PI/180));
                var focus=new FightFraming();
                for(int i=0;i<60;i++) focus.Step(local,level,true,1f/60);
                float turn=2*MathF.Acos(Math.Min(1,Math.Abs(focus.Rotation.W)))*180/MathF.PI; // How far the view turned, degrees.
                Check(ahead>0 || turn<.1f,$"A fish {-ahead} m behind turned the view {turn} degrees at a look of {look}");
                Check(ahead<5 || look<0 || look>40 || turn>4,$"A fish ahead no longer turns the view at a look of {look}");
            }
        }

        static void RodInFrame()
        {
            foreach(float fov in new[]{55f,62,68,78,105})
            foreach(float aspect in new[]{4f/3,16f/9,21f/9})
            foreach(float side in new[]{-1f,0,1})
            foreach(float height in new[]{0f,1})
            foreach(float load in new[]{.03f,.54f,.98f,1.19f})
            foreach(float tug in new[]{0f,.25f,.5f,.75f,1}) // At .5 the rod is already all the way round, but not yet all the way down.
            for(int step=0;step<60;step++)
            {
                float time=step*.02f;
                var rod=new RodMotion(RodPhase.Fighting,time,time,load,time*1.4f,
                    load>.5f,side,0,height,false,tug);
                FightFraming.Rig(rod,fov,aspect,true,new V(9*side,-2,2),out var grip,out var aim);
                float half=MathF.Tan(fov*MathF.PI/360);
                void Visible(V pt,string part)
                {
                    float lim=pt.Z*half;
                    if(!(pt.Z>0 && Math.Abs(pt.X)<lim*aspect && Math.Abs(pt.Y)<lim))
                        throw new Exception($"Clipped {part} fov={fov} aspect={aspect} side={side} height={height} load={load} tug={tug} t={time} pos={pt}");
                }
                Visible(grip,"grip");
                Visible(grip+V.Transform(rod.Left,aim),"knob");
                var joint=Q.Identity;
                V p=V.UnitZ*RodMotion.Fore;
                for(int i=0;i<RodMotion.Sections;i++)
                {
                    joint*=rod.Joint(i);
                    p+=V.Transform(i==RodMotion.Sections-1 ? RodMotion.Eye(i):V.UnitZ*RodMotion.Section,joint);
                    Visible(grip+V.Transform(p,aim),"shaft");
                }
            }
        }

        static void FishRoll()
        {
            var rod=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=4,DepthMm=90,
                Point=new V(3,-.09f,5),CrossPull=65};
            var a=new RailPlayback();
            var b=new RailPlayback();
            int clear=0;
            for(ushort tick=1;tick<=100;tick++)
            {
                rod.Timer=tick;
                a.Sample(rod,1,tick,.02f,true,true);
                b.Sample(rod,1,tick,.02f,false,false);
                Check(a.Point==rod.Point && a.Point==b.Point && a.Swim==b.Swim &&
                    Math.Abs(a.Swim.Length()-1)<.0001f,"Swimmer detached or changed by observer");
                if((a.Point+V.Transform(-V.UnitZ*RodMotion.TailJoint,a.Swim)).Y>0) clear++;
                Check(a.ScaleLight>1 && a.ScaleLight<=3.9f,"Missing or excessive reflection");
            }
            Check(clear>0 && clear<100,"Tail should surface intermittently");
            rod.DepthMm=1800;
            rod.Point.Y=-1.8f;
            for(int t=101;t<=140;t++) a.Sample(rod,1,t,.02f,true,false);
            Check(a.ScaleLight==1 && a.Wake==0,"Deep swimmer still highlighted");
            rod.Phase=RodPhase.Alongside;
            rod.DepthMm=0;
            a.Sample(rod,1,141,.02f,true,false);
            Check(a.ScaleLight==1,"Highlight survived lift");
        }

        static void ScaledDial()
        {
            foreach(var (w,h) in new[]{(960,540),(1024,768),(1280,720),(1440,900),
                (1920,1080),(2560,1440),(3440,1440),(3840,2160)})
            foreach(float scale in new[]{Math.Min(w/1120f,Math.Clamp(h/850f,.65f,1.7f)),
                Math.Min(w/1120f,h/850f*.9f),Math.Min(w/1120f,h/850f),
                Math.Min(w/1120f,Math.Min(h/685f,h/850f*1.24f))})
            for(int i=0;i<=100;i++)
            {
                float u=i*.01f;
                var dial=new FightDial.Layout(w/scale,h/scale,u);
                var screen=Matrix3x2.CreateScale(scale);
                var toScreen=dial.NeedleToHud*screen;
                float a=FightDial.Angle(u)*MathF.PI/180;
                var outward=new Vector2(MathF.Cos(a),MathF.Sin(a));
                var pivot=new Vector2(dial.X,dial.Y)+new Vector2(FightDial.Pivot*FightDial.Scale);
                float radius=(FightDial.Outer+FightDial.Inner(u))*.5f;
                var expected=(pivot+outward*(FightDial.Scale*radius))*scale;
                var centre=Vector2.Transform(new Vector2(33,14),toScreen);
                Check(Vector2.Distance(centre,expected)<.01f,"Indicator drift at HUD scale");
                var axis=Vector2.TransformNormal(Vector2.UnitX,toScreen);
                Check(Vector2.Dot(Vector2.Normalize(axis),outward)>.99999f,"Pointer turned away from band");
                Check(dial.ArrowX(-1)>FightDial.ArrowWidth/2 &&
                    dial.ArrowX(1)+FightDial.ArrowWidth/2<dial.BadgeRight-120 &&
                    dial.X+FightDial.Size*FightDial.Scale<w/scale &&
                    Math.Abs(dial.ArrowX(-1)+dial.ArrowX(1)-w/scale)<.01f,"Arrows crowd dial or badge");
            }
        }

        static void DialSweep()
        {
            uint previous=0;
            for(int i=0;i<8;i++)
            {
                float u=(i+.5f)/8;
                float angle=FightDial.Angle(u)*MathF.PI/180;
                float radius=(FightDial.Outer+FightDial.Inner(u))*.5f;
                uint colour=FightDial.Meter(FightDial.Pivot+radius*MathF.Cos(angle),
                    FightDial.Pivot+radius*MathF.Sin(angle));
                Check((colour&255)==255 && colour!=previous,"Missing dial band");
                previous=colour;
            }
            Check(FightDial.Angle(-1)==FightDial.Low && FightDial.Angle(2)<0 &&
                FightDial.Meter(0,0)==0 && FightDial.Meter(27,27)==0,"Dial range or backing");
            Check((FightDial.Active(25,35)&255)==255 && (FightDial.Quiet(25,35)&255)<128 &&
                FightDial.Active(53,35)==0 && FightDial.Needle(30,14)!=0,"Missing arrow or indicator");
        }
    }
}
