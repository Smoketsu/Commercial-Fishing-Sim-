using System;
using V=System.Numerics.Vector2;

namespace Minnow
{
    // World XZ in metres. HDRP's inverse displacement search only takes
    // downhill steps. At a folded crest nearby starts can all stall on the
    // same side of the fold. Change the starting guess, never the target.
    public static class WakeSearch
    {
        public const int Local=5,Wide=16;
        public static bool Accept(float height,float residual)=>
            MathF.Abs(height)<20 && residual>=0 && residual<.35f;

        public static V LocalOffset(int i)=>i switch {
            1=>new V(.85f,0),2=>new V(-.85f,0),
            3=>new V(0,.85f),4=>new V(0,-.85f),_=>V.Zero
        };

        // Two staggered sets around the best native candidate. Try both
        // directions along its displacement first, then across and diagonally.
        public static V WideStart(V target,V candidate,int index)
        {
            V delta=candidate-target;
            float distance=delta.Length();
            if(!(distance<12)){candidate=target;distance=0;}
            V axis=distance>.001f ? delta/distance:V.UnitX;
            int spoke=index%8;
            float angle=((spoke/2)*2+(spoke%2)*8+(index>=8?1:0))*MathF.PI/8;
            float radius=index<8 ? 1.65f:3.5f;
            V across=new V(-axis.Y,axis.X);
            return candidate+radius*(axis*MathF.Cos(angle)+across*MathF.Sin(angle));
        }
    }
}
