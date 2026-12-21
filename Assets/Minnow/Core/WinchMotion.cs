using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Read-only presentation. The host alone decides drive, payout and clutch state.
    public struct WinchMotion
    {
        public float Angle,Strain,Motor,Slip;
        public void Step(float dt,float speed,float load,bool relief)
        {
            float Approach(float current,float goal,float rate)=>
                current+(goal-current)*(1-MathF.Exp(-rate*dt));
            float travel=Math.Clamp(speed/(speed>0 ? 2.55f:1.75f),-1,1);
            Angle=Approach(Angle,-27*travel,18);
            Strain=Approach(Strain,Math.Clamp(load/5200,0,1),12);
            Motor=Approach(Motor,MathF.Abs(travel),14);
            Slip=Approach(Slip,relief ? 1:0,relief ? 30:6);
        }

        // Express both grips in the operator's shoulder frame. Wrist pads stay on
        // the cylinders, including when looking away from the station.
        public static SeaMotion.Palm Grip(int side,V bar,V knob,V leverAxis,V towardBow,float reach)
        {
            bool right=side>0;
            V normal=right ? V.Normalize(V.Cross(leverAxis,towardBow)):V.UnitY;
            V fingers=-towardBow;
            V centre=right ? knob:bar;
            var planted=new SeaMotion.Palm(centre+normal*(right ? .051f:.043f)-fingers*.087f,
                fingers,normal,.98f);
            if(reach>=1)return planted;
            var rest=SeaMotion.Swing(side,0,0,0,0);
            float t=reach*reach*(3-2*reach);
            // Open the hand before closing on the handle.
            var swing=SeaMotion.Palm.Blend(rest,planted,t);
            float arc=MathF.Sin(MathF.PI*t);
            return new SeaMotion.Palm(swing.Wrist+V.UnitY*(arc*.09f),swing.Forward,swing.Up,
                MathF.Max(.12f,swing.Curl-arc*.55f));
        }
    }
}
