using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Hull-local fallback for Loft.Chest, Loft.Personal and the smaller removable tray.
    public static class IceAccess
    {
        public const float X=IceStation.X,Z=IceStation.Z,HalfX=.425f,HalfZ=.625f;
        public const float ClearX=.255f,ClearZ=.315f;
        public const byte Travel=23;
        public static readonly V Gloves=new V(-1.087f,.89f,.71f);
        public static V Handle(int end)=>new V(X,.455f,Z+end*.637f);
        public static Block Body=>new Block("Ice chest",X,.4f,Z,HalfX*2,.8f,HalfZ*2);

        public static bool Reach(V feet,int cargo)
        {
            if(Deck.Big || !Deck.Supported(feet) || feet.X<X-HalfX || Deck.Blocked(feet,1.16f,cargo,.02f)) return false;
            V edge=new V(Math.Clamp(feet.X,X-HalfX,X+HalfX),0,Math.Clamp(feet.Z,Z-HalfZ,Z+HalfZ));
            if(V.DistanceSquared(feet,edge)>.91f*.91f) return false;
            for(int i=1;i<12;i++)
                if(Deck.Blocked(V.Lerp(feet,edge,i/12f),1.15f,cargo,0)) return false;
            return true;
        }
        public static bool AtRack(Sailor s,int cargo)
        {
            V eye=s.Pos+V.UnitY*(s.Duck==0 ? 1.57f:1.03f);
            V d=Gloves-eye;
            if(Deck.Big || s.Mode!=Mode.Deck || s.Pos.Z>=Gloves.Z || d.LengthSquared()>1.55f*1.55f) return false;
            float a=s.Pitch*.017453293f;
            V forward=Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(a)-V.UnitY*MathF.Sin(a);
            if(V.Dot(forward,d)<.93f*d.Length()) return false;
            for(int j=1;j<16;j++)
                if(Deck.Blocked(eye+d*(j/16f),.02f,cargo,.02f)) return false;
            return true;
        }
    }
}
