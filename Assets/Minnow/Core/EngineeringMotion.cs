using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Local arm geometry shared with swimming and ladder grips. Targets are
    // relative to the yaw-only eye frame. No camera, input or hitbox changes.
    public static class EngineeringMotion
    {
        public static void Reach(Oilskins suit,V target,float progress,bool seal,bool intake)
        {
            suit.Begin();
            float press=SeaMotion.Ease(progress/.24f);
            if(!seal&&!intake)press*=1-SeaMotion.Ease((progress-.62f)/.38f);
            float turn=Sin(6*PI*progress);
            for(int sign=-1;sign<=1;sign+=2)
            {
                var rest=SeaMotion.Swing(sign,0,0,0,0);
                var end=target+new V(seal?sign*.079f:sign<0?-.158f:0,
                    intake&&sign>0?.05f*turn:0,seal?.022f*Sin(3*PI*progress):0);
                var dir=V.Normalize(end-new V(.21f*sign,-.26f,-.05f));
                var wrist=end-dir*.14f;
                var up=Abs(dir.Y)>.86f?V.UnitZ:V.UnitY;
                var grip=new SeaMotion.Palm(wrist,dir,up+V.UnitX*(intake?.42f*turn:.08f*sign),
                    seal?.14f:intake?.67f:.44f);
                var hand=SeaMotion.Palm.Blend(rest,grip,sign<0&&!seal&&!intake?0:press);
                var elbow=SeaMotion.Bend(sign,hand.Wrist,.1f,out var shoulder);
                // Lean into low fittings without pushing the view.
                shoulder=new V(.225f*sign,-.32f,-.09f);
                elbow=V.Lerp(elbow,V.Lerp(shoulder,hand.Wrist,.52f)+new V(.085f*sign,-.16f,0),press);
                suit.Arm(sign,shoulder,elbow,hand);
            }
            suit.FinishPair();
        }
    }
}
