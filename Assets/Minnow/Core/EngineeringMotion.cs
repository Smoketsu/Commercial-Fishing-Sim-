using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Local arm geometry shared with swimming and ladder grips. Targets are
    // relative to the yaw-only eye frame. No camera, input or hitbox changes.
    public static class EngineeringMotion
    {
        // target: where the right hand goes, metres from the eyes. progress: how far the reach has gone, 0 to 1.
        // seal: at the repair plate, with the right hand on the wrench. intake: at the hook, with one arm in from the side and
        // the other out of sight, so that nothing covers the weed. left: that is the left arm, because the engine is on the right. lean: both palms on the plate.
        // twist: how far the hook is turned, -1 left to 1 right.
        public static void Reach(Oilskins suit,V target,float progress,bool seal,bool intake,bool lean=false,float twist=0,bool left=false)
        {
            suit.Begin();
            float press=SeaMotion.Ease(progress/.24f);
            if(!seal&&!intake)press*=1-SeaMotion.Ease((progress-.62f)/.38f);
            int worker=left?-1:1;                              // The arm at the hook, as in sign.
            for(int sign=-1;sign<=1;sign+=2)
            {
                var rest=SeaMotion.Swing(sign,0,0,0,0);
                var end=target+new V(lean?sign*.12f:sign<0&&!intake?-.158f:0,0,0);
                var dir=V.Normalize(end-(intake?new V(.5f*worker,-.2f,.1f):new V(.21f*sign,-.26f,-.05f)));
                var wrist=end-dir*.14f;
                var up=Abs(dir.Y)>.86f?V.UnitZ:V.UnitY;
                var grip=new SeaMotion.Palm(wrist,dir,up+V.UnitX*(intake?.7f*twist:.08f*sign),
                    lean?.14f:intake||seal?.67f:.44f);
                var hand=SeaMotion.Palm.Blend(rest,grip,sign<0&&!seal&&!intake?0:press);
                var elbow=SeaMotion.Bend(sign,hand.Wrist,.1f,out var shoulder);
                // Lean into low fittings without pushing the view.
                shoulder=intake?new V(.52f*worker,-.12f,-.05f):new V(.225f*sign,-.32f,-.09f);
                elbow=V.Lerp(elbow,V.Lerp(shoulder,hand.Wrist,.52f)+(intake?new V(0,-.05f,-.03f):new V(.085f*sign,-.16f,0)),press);
                if(intake&&sign!=worker)                              // Behind the eyes.
                {
                    var back=V.UnitZ*-1.2f;
                    shoulder=new V(.225f*sign,-.32f,-.09f)+back;elbow=new V(.3f*sign,-.55f,0)+back;
                    hand=new SeaMotion.Palm(rest.Wrist+back,rest.Forward,rest.Up,rest.Curl);
                }
                suit.Arm(sign,shoulder,elbow,hand);
            }
            suit.FinishPair();
        }
    }
}
