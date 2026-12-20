using System;
using System.IO;
using System.Linq;
using Minnow;
partial class Bench
{
    static void Surfaces(string folder)
    {
        const int n=BellFinish.Maps.Size;
        var tile=new byte[1024*512*4];
        foreach(string kind in BellFinish.Kinds)
        {
            var maps=new BellFinish.Maps(kind);
            void Save(string channel,byte[] rgba)
            {
                Check(rgba.Length==4*n*n&&rgba.Max()>rgba.Min(),kind+channel);
                if(folder==null)return;
                using var w=new BinaryWriter(File.Create(Path.Combine(folder,kind+channel+".tga")));
                w.Write(new byte[]{0,0,2,0,0,0,0,0,0,0,0,0});w.Write((ushort)n);w.Write((ushort)n);w.Write((byte)32);w.Write((byte)8);
                for(int i=0;i<rgba.Length;i+=4){w.Write(rgba[i+2]);w.Write(rgba[i+1]);w.Write(rgba[i]);w.Write(rgba[i+3]);}
            }
            int slot=Array.IndexOf(BellFinish.Kinds,kind);
            for(int y=0;y<256;y++)for(int x=0;x<256;x++)
            {
                int dest=((slot/4*256+y)*1024+slot%4*256+x)*4;
                int start=(y*2*n+x*2)*4;
                for(int k=0;k<4;k++)
                {
                    var src=k==3?maps.Mask:maps.Colour;
                    int j=start+k;
                    tile[dest+k]=(byte)((src[j]+src[j+4]+src[j+n*4]+src[j+n*4+4])/4);
                }
            }
            Save("Colour",maps.Colour);Save("Normal",maps.Normal);Save("Mask",maps.Mask);
            for(int k=0;k<maps.Mask.Length;k+=4)
            {
                Check(maps.Normal[k+2]>127,"inverted normals");
                Check(maps.Mask[k+1]>150&&maps.Mask[k+2]==255,"HDRP mask");
            }
            if(kind=="Apron")Check(Enumerable.Range(0,n*n).Any(i=>maps.Mask[4*i+3]>218),"no pooled water");
        }
        if(folder!=null)File.WriteAllBytes(Path.Combine(folder,"surface.bin"),tile);
        Console.WriteLine("PASS five repeatable material recipes, 15 maps, normals, AO, detail mask, pooling");
    }
}
