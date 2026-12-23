using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // White water of the rescue scenes, as strips that lie on the drawn sea. Display only.
    // Hull: 0 is the crew's boat, 1 the tug. Each has two arms along its sides and one strip astern.
    public sealed class ReturnFoam
    {
        public const int Strips=6,Rows=12,Across=5;     // Strips of both hulls, rows along one strip, points in a row.
        public readonly StrikeWave.Point[] Points=new StrikeWave.Point[Strips*Rows*Across];
        public readonly bool[] Valid=new bool[Strips*Rows]; // False where nothing is drawn: no such strip now, or no known sea height.

        // Share of the half beam at z metres ahead of the middle. The bow narrows to nothing.
        static float Outline(float z,float stem)=>1-Pow(Math.Clamp(z/stem,0,1),3);

        // One strip row. at: its middle in world metres. half: half its width. along: age of the foam in seconds.
        void Row(int strip,int row,V at,float half,float along,float foam,ISea sea)
        {
            int n=strip*Rows+row;
            float left=sea.Height(at-V.UnitX*half),right=sea.Height(at+V.UnitX*half); // The scenes run along +Z, so across is X.
            Valid[n]=!float.IsNaN(left) && !float.IsNaN(right);
            for(int k=0;k<Across;k++)
            {
                float u=2*k/(Across-1f)-1;              // -1 at the left edge, 1 at the right.
                Points[n*Across+k]=new StrikeWave.Point{At=new V(at.X+u*half,left+(right-left)*(u+1)*.5f+.05f,at.Z),
                    Across=u,Along=along,Foam=foam,Kind=2};
            }
        }
        // beam, stem, stern: metres from the boat's middle to its side, bow and stern.
        public void Step(in Recovery shot,float beam,float stem,float stern,ISea sea)
        {
            Array.Clear(Valid,0,Valid.Length);
            if(shot.Sinking)
            {
                if(shot.Wash<=.015f)return;
                float under=Recovery.Ease(.5f,5,-shot.Boat.Y); // 0 while she floats, 1 once the sea has closed over her.
                for(int side=0;side<2;side++)
                for(int row=0;row<Rows;row++)
                {
                    float t=2*row/(Rows-1f)-1,z=t<0 ? t*(stern+.8f):t*(stem+.5f);
                    float reach=beam*Outline(z,stem)*(1-.6f*under)+.35f;  // Metres from the keel line to the middle of the strip.
                    float half=.75f+.25f*Sin(z*1.9f+side*2)+.5f*beam*under;
                    var at=shot.Boat+new V((side*2-1)*(reach+half*.5f),0,z);
                    Row(side,row,at,half,.4f,1.35f*shot.Wash*Recovery.Ease(1,.55f,Abs(t)),sea);
                }
                return;
            }
            if(shot.Wake<=.015f)return;
            Wake(0,shot.Boat,beam,stem,stern,shot.Wake,sea);
            if(!shot.Home)Wake(3,shot.Tug+V.UnitZ*.4f,2.35f,5.2f,4.7f,shot.Wake,sea); // Size of the harbor tug in Loft.Tug.cs.
        }
        // first: the hull's first strip. at: its middle. size: 0 to 1.
        void Wake(int first,V at,float beam,float stem,float stern,float size,ISea sea)
        {
            float tail=stern+2.2f*stem+4;               // Where the wake ends, metres behind the middle.
            for(int row=0;row<Rows;row++)
            {
                float t=row/(Rows-1f);                  // 0 at the bow, 1 at the end of the wake.
                float z=stem*.93f-(stem*.93f+tail)*t,back=stem*.93f-z;
                float half=.28f+.055f*back;
                float foam=.85f*size*Recovery.Ease(0,.12f,t)*(1-Recovery.Ease(.35f,1,t));
                for(int side=0;side<2;side++)           // Two arms that peel off the bow and spread.
                    Row(first+side,row,at+new V((side*2-1)*(beam*Outline(z,stem)+half+.05f+.09f*back),0,z),half,back*.2f,foam,sea);
                z=-stern-.3f-(tail-stern)*t;            // Churned water behind the propeller.
                Row(first+2,row,at+V.UnitZ*z,beam*(.55f+.35f*t),(-stern-z)*.2f,1.05f*size*(1-Recovery.Ease(.15f,1,t)),sea);
            }
        }
    }
}
