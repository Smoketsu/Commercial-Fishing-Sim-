using System;
using System.Linq;
using System.IO;
using System.Text.Json;
using Minnow;
using V=System.Numerics.Vector3;
partial class Bench
{
    static void Shift(string file=null)
    {
        var parts=new BellShift.Piece[BellShift.Limit];
        var crew=new BellShift.Body[BellShift.Workers]; // Where the workers' joints are.
        int count=BellShift.Sample(0,parts);
        var reference=parts.Take(count).ToArray();
        var writer=file==null?null:new BinaryWriter(File.Create(file+".bin"));
        using(writer)
        {
            // Validate every 50 Hz simulation tick. Save the viewer track at 12.5 Hz.
            for(int j=0;j<=1200;j++)
            {
                float t=j/50f;
                Check(BellShift.Sample(t,parts,crew)==count,"rig changed");
                foreach(var hand in new[]{crew[2].LeftHand,crew[2].RightHand})
                    Check(hand.X<199.45f&&hand.X>198.3f&&hand.Y>1.33f&&hand.Y<1.6f,"sorter's hands outside the open tub "+hand); // Its inside ends at 199.5 and its fish lie at 1.32.
                Check(BellShift.Cart(t)>=198&&BellShift.Cart(t)<=208,"trolley bounds");
                Check(BellShift.Lift(t)>=0&&BellShift.Lift(t)<=2.11f,"hoist bounds");
                for(int i=0;i<count;i++)
                {
                    var p=parts[i];var r=reference[i];
                    Check(r.Paint==p.Paint&&r.Round==p.Round&&V.Dot(V.Cross(p.Right,p.Up),p.Forward)>1e-7f,"rig winding");
                    V extent=(V.Abs(p.Right)+V.Abs(p.Up)+V.Abs(p.Forward))*.5f;
                    Check(p.Center.X+extent.X<209.1f&&p.Center.Y-extent.Y>.622f&&p.Center.Z+extent.Z<316&&p.Center.Z-extent.Z>283,"moving part bounds "+i);
                    if(j==1200)Check(V.Distance(r.Center,p.Center)<.0001f,"loop seam");
                    if(writer!=null&&j%4==0&&j<1200)
                        foreach(var d in new[]{p.Center,p.Right,p.Up,p.Forward}){writer.Write(d.X);writer.Write(d.Y);writer.Write(d.Z);}
                }
            }
        }
        if(file!=null)File.WriteAllText(file+".json",JsonSerializer.Serialize(reference.Select(p=>new{p.Paint,p.Round})));
        Console.WriteLine($"PASS 24 s dock loop, {count} rigid pieces at 1201 samples, bounds, orientation, loop seam");
    }
}
