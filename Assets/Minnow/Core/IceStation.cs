using V=System.Numerics.Vector3;
namespace Minnow
{
    // Hull-local metres. The outboard edge is occupied by the hinge.
    public static class IceStation
    {
        public const float X=-1.64f, Z=-.35f, Rim=.708f, Width=.69f, Length=1.09f,
            Corner=.046f, OpenAngle=87, Seat=.5815f;
        public static readonly V Opening=new V(X,Rim,Z);
        public static readonly V Hinge=new V(X-.405f,.735f,Z);
        public static readonly V Tray=new V(X,Seat+.0605f,Z);
        public static readonly V Inboard=Opening+V.UnitX*(Width/2);
        public static readonly V Fore=Opening+V.UnitZ*(Length/2);
        public static readonly V Aft=Opening-V.UnitZ*(Length/2);
        public static readonly V UsePoint=new V(X+.37f,0,Z);
        public static readonly V DepositPoint=new V(X+.41f,0,Z);
        public static V Fish(int i)=>new V((i-1.5f)*.121f,.004f,.195f+.015f*(i%2));
    }
}
