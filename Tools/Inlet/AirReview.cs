using System.IO;
using System.Numerics;
using Minnow;
using Minnow.Editor;

static class AirReview
{
    public static void Export(string folder,InletArt art)
    {
        File.WriteAllBytes(Path.Combine(folder,"air.r8"),InletAir.Density());
        using var output=new BinaryWriter(File.Create(Path.Combine(folder,"air.bin")));
        for(int j=0;j<36*24;j++)
        {
            float t=j/24f;
            // Four normal-speed shots, with interrupted trip time only at the cuts.
            float elapsed=t<16?37+t:t<26?334+t:1176+t;
            var air=new InletAir(elapsed,elapsed,1,t<16?0:t<26?2:0,0,0);
            output.Write(elapsed);output.Write(air.Direction);output.Write(air.Clouds);
            output.Write(air.Mist);output.Write(air.Warmth);
            for(int m=0;m<8;m++)
            {
                var v=air.Ripple(m);
                output.Write(v.X);output.Write(v.Y);output.Write(v.Z);
            }
            foreach(var tree in art.Forest)
            {
                var p=air.Lean(tree.root,tree.yaw,tree.height,tree.model);
                output.Write(p.X);output.Write(p.Y);
            }
        }
    }
}
