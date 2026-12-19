using System;
using System.Numerics;
using static System.MathF;

namespace Minnow
{
    // Vector shapes in logical, top-down GUI coordinates. Each shape is baked
    // once for IMGUI. The preview samples this same palette and geometry.
    public static class FightDial
    {
        public const int Size=152, Pivot=27, ArrowWidth=54, ArrowHeight=70;
        public const int NeedleWidth=68, NeedleHeight=28;
        public const float Low=94, Sweep=99;
        const float Rad=PI/180;
        const uint Edge=0x071923ff, Snow=0xfffdf0ff;
        static readonly uint[] colours={
            0x52beffff,0x39e4dcff,0x47e59aff,0x88e352ff,
            0xfadc46ff,0xffa531ff,0xff623aff,0xef394aff
        };
        public static float Angle(float load)=>Low-Sweep*Math.Clamp(load,0,1);
        public static float PointerScale(float load)=>.74f+.26f*Math.Clamp(load,0,1);
        // Scale the needle and its pivot with the arc. Keep the lower edge
        // above the cranking glove on narrow screens and outboard on wide ones.
        public const float Scale=1.36f;
        public static float Left(float width,float height)=>width-Min(width*.105f,height*.215f)-Size*Scale*.5f;
        public static float Top(float width,float height)=>height*(.45f+.13f*RodMotion.Ramp((width/height-1.74f)/.30f))-Size*Scale*.5f;

        // Coordinates are logical HUD units. Only the enclosing GUI matrix
        // (or the preview's output scale) converts them to screen pixels.
        public readonly struct Layout
        {
            public readonly float X,Y,BadgeRight,BadgeY,ArrowY;
            public readonly Matrix3x2 NeedleToHud;
            readonly float centre,offset;
            public float ArrowX(int side)=>centre+side*offset;

            public Layout(float width,float height,float load)
            {
                X=Left(width,height);
                Y=Top(width,height);
                BadgeRight=X+69*Scale;
                BadgeY=Y+39*Scale;
                centre=width*.5f;
                offset=Min(width*.225f,height*.34f);
                ArrowY=height*.4f;
                load=Math.Clamp(load,0,1);
                float radius=(Outer+Inner(load))*.5f*Scale;
                // (33,14) on the indicator crosses the middle of the band.
                // Rotate in dial space before translating to the HUD.
                NeedleToHud=Matrix3x2.CreateTranslation(-33,-NeedleHeight*.5f)
                    *Matrix3x2.CreateScale(PointerScale(load)*Scale,Scale)
                    *Matrix3x2.CreateTranslation(radius,0)
                    *Matrix3x2.CreateRotation(Angle(load)*Rad)
                    *Matrix3x2.CreateTranslation(X+Pivot*Scale,Y+Pivot*Scale);
            }
        }

        public static float Inner(float u)=>91-19*u;
        public const float Outer=110;
        public static uint Meter(float x,float y)
        {
            x-=Pivot;y-=Pivot;
            float r=Sqrt(x*x+y*y);
            float u=(Low-Atan2(y,x)/Rad)/Sweep;
            float end=Min(u,1-u)*r*Sweep*Rad;
            float radial=Min(Outer-r,r-Inner(u));
            float border=Min(end,radial);
            if(border< -3.5f) return 0;
            if(border< -.6f) return Edge;
            if(border<.55f) return 0xc1e0dcff;
            float slot=u*colours.Length;
            float gap=Abs(slot-Round(slot))*r*Sweep*Rad/colours.Length;
            if(gap<1.45f || radial<2.4f) return Edge;
            if(Outer-r<4.2f) return 0xffffffef;
            return colours[Math.Clamp((int)slot,0,colours.Length-1)];
        }

        // Point outwards through the band. A black keyline preserves the white
        // indicator against yellow, foam and glare.
        public static uint Needle(float x,float y)
        {
            float d=Abs(y-NeedleHeight*.5f);
            float half=x<18 ? 10-(x-4)*.48f:3.3f;
            float edge=Min(Min(x-4,62-x),half-d);
            return edge< -2 ? 0:edge<0 ? Edge:Snow;
        }

        // One filled swept triangle and one quiet outline. Mirror by UV for port.
        static uint Triangle(float x,float y,bool active)
        {
            float v=Abs(y-ArrowHeight*.5f);
            float inside=Min(x-8+v*.075f,(47-x-1.29f*v)*.61f);
            if(inside< -3) return 0;
            if(inside<0) return active ? Edge:0x071923ac;
            if(inside<2.1f) return active ? Snow:0xffffffb0;
            if(!active) return 0x0c253744;
            return y<ArrowHeight*.5f ? 0xffdb55ff:0xffad22ff;
        }
        public static uint Active(float x,float y)=>Triangle(x,y,true);
        public static uint Quiet(float x,float y)=>Triangle(x,y,false);
    }
}
