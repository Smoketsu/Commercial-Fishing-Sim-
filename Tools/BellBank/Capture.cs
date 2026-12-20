using System;
using Minnow;
using System.IO;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
partial class Bench
{
    static void Film(string path)
    {
        var font=File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes");
        var display=Plotter.Bank(font);
        using var file=File.Create(path);
        var t=new BellTrip(83);
        void Draw(Frame f,string text=null)
        {
            display.Trace(f.Origin);
            display.Draw(f,t.Nav.Display,(t.Left+49)/50,false,0,t.OnBoard,text);
            file.Write(display.Pixels);
        }
        var way=Routes[1];t.Route(1,false,Harbor.Berth);
        t.Nav.Display.Cone=64;t.Nav.Display.Reach=120;
        for(int j=0;j<20;j++)Draw(F(Harbor.Berth,48),"OFFLINE   /   OUTBOUND");
        for(int k=1;k<4;k++)
        {
            V d=way[k]-way[k-1];int n=(int)MathF.Round(d.Length()/19);
            for(int j=1;j<=n;j++)
            {
                var f=F(way[k-1]+d*j/n,Soundings.Bearing(d),4.6f);
                for(int l=0;l<MathF.Round(50*d.Length()/n/4.6f);l++)t.Step(f,0);
                Draw(f,"OFFLINE   /   FAST TRANSIT");
            }
        }
        t=new BellTrip(83);display=Plotter.Bank(font);display.Center=Routes[1][3];display.Zoom=1.6f;
        var c=t.Sea.Groups[2].Center;
        for(int j=0;j<750;j++)
        {
            var f=F(c-V.UnitZ*(43-j*.03f),0,1.5f);t.Step(f,2);
            if(j==170)t.PlotAt(Plot.Mark,f);
            if(j==630)Check(t.PlotAt(Plot.Lead,f),"film lead");
            if(j%5==0)Draw(f,"OFFLINE   /   FIX DRILL");
        }
        display=Plotter.Bank(font);
        var p=F(Routes[0][3],82);t=new BellTrip(83);t.Step(p,2);t.PlotAt(Plot.Add,p,way[3]);
        for(int j=0;j<30;j++)Draw(p);
        t=new BellTrip(83);t.Route(3,true,Routes[3][4]);
        for(int j=0;j<40;j++)Draw(F(Routes[3][4],310,4.6f),"OFFLINE   /   WEST LIP HOME");
    }
}
