using V=System.Numerics.Vector3;
namespace Minnow
{
    // Hull-local metres. The outboard edge is occupied by the hinge.
    public static class IceStation
    {
        public const float X=-1.64f, Z=-.35f, Rim=.708f, Width=.69f, Length=1.09f,
            Corner=.046f, OpenAngle=87, Seat=.5035f; // Seat: top of the runners that the tray stands on.
        public static readonly V Opening=new V(X,Rim,Z);
        public static readonly V Hinge=new V(X-.405f,.735f,Z);
        public static readonly V Tray=new V(X,Seat+.0605f,Z);
        public const float Inside=.60f;         // Clear width of the tray, metres. The fish lie side by side across it.
        const float floor=-.0415f,deep=.80f;    // Top of the tray's bottom above its own origin, and its clear length, metres.
        const float wide=.325f,thick=.1165f;     // Width of a fish on its side, and half its thickness, as shares of its length. Measured on the models.
        public static readonly V Inboard=Opening+V.UnitX*(Width/2);
        public static readonly V Fore=Opening+V.UnitZ*(Length/2);
        public static readonly V Aft=Opening-V.UnitZ*(Length/2);
        public static readonly V UsePoint=new V(X+.37f,0,Z);
        public static readonly V DepositPoint=new V(X+.41f,0,Z);
        /// <summary>
        /// Where the mouth of fish i goes in the tray, from the tray's origin. The nose points along +Z. a, b, c, d: lengths of the four fish, metres.
        /// Four of any size up to 1.5 of the usual one lie inside the tray and under its cover. Several very large ones overlap a little.
        /// </summary>
        public static V Fish(int i,float a,float b,float c,float d)
        {
            float mine=i==0?a:i==1?b:i==2?c:d,before=i==0?0:i==1?a:i==2?a+b:a+b+c; // Length of this fish, and of those to its left together.
            float spare=Inside-wide*(a+b+c+d);             // Width left over. Below 0 the fish overlap.
            float x=wide*(before+mine/2)-Inside/2+(spare>0?spare*(i+.5f)/4:spare*i/3);
            float stagger=System.MathF.Min(.015f,System.MathF.Max(0,(deep-mine)/2-.01f))*(i%2*2-1); // Every other fish lies a little further forward.
            x-=.011f*mine;                                 // The back fin reaches further out than the belly.
            return new V(x,floor+thick*mine,mine/2+stagger);
        }
        /// <summary>
        /// Where the middle of net fish i goes in the tray, from the tray's origin. It lies on its side along Z, and every other one head to tail.
        /// kind: of all of them. longest: length of the longest one, metres. size: of this one against its usual length. iced: the crew has added ice, and small fish lie on top of it.
        /// grow: how much larger than life it is drawn, below 1 for fish that are longer than the tray.
        /// </summary>
        public static V NetFish(int i,MarketFish kind,float longest,float size,bool iced,out float grow)
        {
            grow=System.MathF.Min(1,deep/longest);
            float half=WellPile.Half(kind)*size*grow;                                 // Half its thickness, metres.
            float gap=System.MathF.Min(Inside/4,(Inside-tall*longest*grow)/3);        // Between two fish. Large ones overlap.
            return new V((i-1.5f)*gap,System.MathF.Max(floor+half,iced?Flakes:floor),0);
        }
        const float tall=.29f;                 // Height of a net fish from back to belly as a share of its length, fins included. See WellPile.
        public const float Flakes=.04f;        // Top of the ice in the tray above its origin, metres. Measured on the model.
    }
}
