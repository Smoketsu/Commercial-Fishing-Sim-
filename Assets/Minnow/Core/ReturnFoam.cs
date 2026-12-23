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

        // Half width at z metres ahead of a hull's middle. The crew's boat has its real sides. The tug is 2.35 m and rounds off to her bow.
        static float Side(bool tug,float z)=>tug ? 2.35f*(1-Pow(Math.Clamp(z/5.2f,0,1),3)):TowLaunch.Side(z);

        // One strip row. hull: its middle in world metres. ahead: which way it points, flat. x, z: the row's middle, metres to
        // starboard and ahead of the hull's middle. half: half the row's width. along: age of the foam in seconds.
        void Row(int strip,int row,V hull,V ahead,float x,float z,float half,float along,float foam,ISea sea)
        {
            var starboard=new V(ahead.Z,0,-ahead.X);
            V at=hull+starboard*x+ahead*z;
            int n=strip*Rows+row;
            float left=sea.Height(at-starboard*half),right=sea.Height(at+starboard*half);
            Valid[n]=!float.IsNaN(left) && !float.IsNaN(right);
            for(int k=0;k<Across;k++)
            {
                float u=2*k/(Across-1f)-1;              // -1 at the left edge, 1 at the right.
                V p=at+starboard*(u*half);p.Y=left+(right-left)*(u+1)*.5f+.05f;
                Points[n*Across+k]=new StrikeWave.Point{At=p,
                    Across=u,Along=along,Foam=foam,Kind=2};
            }
        }
        static V Ahead(System.Numerics.Quaternion turn) // Heading of a hull without its pitch and roll.
        {
            V f=V.Transform(V.UnitZ,turn);
            return V.Normalize(new V(f.X,0,f.Z));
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
                    float t=1-2*Pow(1-row/(Rows-1f),1.6f);  // -1 at the stern, 1 at the bow, with more rows where the bow curves.
                    float z=t<0 ? t*(stern+.8f):t*(stem+.5f);
                    float half=.75f+.25f*Sin(z*1.9f+side*2)+.5f*beam*under;
                    Row(side,row,shot.Boat,Ahead(shot.BoatRotation),(side*2-1)*(Side(false,z)*(1-under)+half+.16f),z,half,.4f,1.35f*shot.Wash*Recovery.Ease(1,.55f,Abs(t)),sea);
                }
                return;
            }
            if(shot.Wake<=.015f)return;
            Wake(0,shot.Boat,Ahead(shot.BoatRotation),beam,stem,stern,shot.Wake,sea);
            if(!shot.Home)Wake(3,shot.Tug+Ahead(shot.TugRotation)*.4f,Ahead(shot.TugRotation),2.35f,5.2f,4.7f,shot.Wake,sea); // Size of the harbor tug in Loft.Tug.cs.
        }
        // first: the hull's first strip. at: its middle. ahead: which way it points, flat. size: 0 to 1.
        void Wake(int first,V at,V ahead,float beam,float stem,float stern,float size,ISea sea)
        {
            float tail=stern+2.2f*stem+4;               // Where the wake ends, metres behind the middle.
            for(int row=0;row<Rows;row++)
            {
                float t=Pow(row/(Rows-1f),1.7f);        // 0 at the bow, 1 at the end of the wake. More rows where the bow curves.
                float z=stem*.93f-(stem*.93f+tail)*t,back=stem*.93f-z;
                float half=.28f+.055f*back;
                float foam=.85f*size*Recovery.Ease(0,.12f,t)*(1-Recovery.Ease(.35f,1,t));
                for(int side=0;side<2;side++)           // Two arms that peel off the bow and spread.
                    Row(first+side,row,at,ahead,(side*2-1)*(Side(first>0,z)+half+.08f+.09f*back),z,half,back*.2f,foam,sea);
                z=-stern-.3f-(tail-stern)*t;            // Churned water behind the propeller.
                Row(first+2,row,at,ahead,0,z,beam*(.55f+.35f*t),(-stern-z)*.2f,1.05f*size*(1-Recovery.Ease(.15f,1,t)),sea);
            }
        }
    }
}
