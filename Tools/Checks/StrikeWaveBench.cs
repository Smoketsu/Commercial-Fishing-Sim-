using System;
using System.IO;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

// The drawn storm wave: it must grow from nothing, stand up, stay off the deck and never tear.
static class StrikeWaveBench
{
    sealed class Swell : ISea { public float Time; public float Height(V p)=>.6f*MathF.Sin(p.X*.13f+Time)+.3f*MathF.Sin(p.Z*.31f-Time); }
    sealed class Lost : ISea { public float Height(V p)=>float.NaN; }
    // Half beam, bow and stern of the three boats, metres. Same figures as OceanSettings and Vessel.cs.
    static readonly float[][] boats={new[]{2.3f,6.18f,5.5f},new[]{3.35f,9.2f,9},new[]{4.4f,16.6f,16.9f}};

    public static void Run()
    {
        var wave=new StrikeWave();
        foreach(var b in boats)
        foreach(float way in new[]{-1f,1})
        foreach(float heading in new[]{0f,.8f,1.57f})
        {
            float best=0,last=0; // Tallest water seen, and the tallest at the step before.
            for(float offset=-25;offset<=25;offset+=.18f)
            {
                var turn=Quaternion.CreateFromAxisAngle(V.UnitY,heading);
                var hull=new Frame(new V(41,.4f,-63),turn,V.Zero,V.Zero,V.Zero);
                var sea=new Swell{Time=offset*.11f};
                wave.Step(hull,b[0],b[1],b[2],way*offset,way,1,offset/9,sea);
                float top=0;
                foreach(var w in wave.Water)top=MathF.Max(top,w.Lift);
                if(MathF.Abs(offset)>=StrikeWave.Reach && top>0)throw new Exception("The storm wave pops in");
                if(MathF.Abs(top-last)>.12f)throw new Exception($"The storm wave jumps {top-last:F2} m in a frame");
                best=MathF.Max(best,top);last=top;
                foreach(var sheet in new[]{wave.White,wave.Lip})
                foreach(var p in sheet)
                {
                    if(!float.IsFinite(p.At.X+p.At.Y+p.At.Z+p.Foam) || p.Foam<0)throw new Exception("Broken storm wave foam");
                    var q=hull.Local(p.At);
                    bool aboard=MathF.Abs(q.X)<b[0] && q.Z<b[1] && q.Z>-b[2];
                    if(aboard && p.Foam>0)throw new Exception("Storm wave foam on the deck");
                    if(aboard && wave.Lift(p.At)>.12f)throw new Exception($"Storm wave floods the deck by {wave.Lift(p.At):F2} m");
                }
            }
            // Halfway along every edge of the flat foam pieces, the curved water must not poke through.
            wave.Step(new Frame(V.Zero,Quaternion.CreateFromAxisAngle(V.UnitY,heading),V.Zero,V.Zero,V.Zero),b[0],b[1],b[2],-10*way,way,1,2,new Flat());
            foreach(var (sheet,across) in new[]{(wave.White,StrikeWave.Foams),(wave.Lip,StrikeWave.Lips)})
            for(int n=0;n<sheet.Length;n++)
            foreach(int next in new[]{1,across,across-1}) // Across, along and diagonal, the three edges of a piece.
            {
                if(next!=across && n%across==(next==1 ? across-1:0) || n+next>=sheet.Length)continue;
                var mid=(sheet[n].At+sheet[n+next].At)*.5f;
                if(mid.Y<wave.Lift(mid)+.005f)throw new Exception($"Water pokes {wave.Lift(mid)-mid.Y:F3} m through the storm wave's foam");
            }
            if(best<.8f*StrikeWave.Peak)throw new Exception($"The storm wave is only {best:F2} m high");
        }
        wave.Step(new Frame(V.Zero,Quaternion.Identity,V.Zero,V.Zero,V.Zero),2.3f,6,5,8,-1,1,0,new Lost());
        if(Array.Exists(wave.Valid,v=>v))throw new Exception("Foam drawn where the sea is unknown");
        Console.WriteLine("PASS  Storm wave grows smoothly, stands up and stays off all three decks");
    }
    // Raw float32 for a picture made outside Unity: patches (x, z, long, lift), then both foam sheets (x, y, z and four values).
    public static void Export(string path,float offset)
    {
        var wave=new StrikeWave();
        wave.Step(new Frame(V.Zero,Quaternion.Identity,V.Zero,V.Zero,V.Zero),2.3f,6.18f,5.5f,offset,-1,1,0,new Flat());
        using var f=new BinaryWriter(File.Create(path));
        foreach(var w in wave.Water)foreach(float v in new[]{w.At.X,w.At.Z,w.Long,w.Lift})f.Write(v);
        foreach(var sheet in new[]{wave.White,wave.Lip})foreach(var p in sheet)
            foreach(float v in new[]{p.At.X,p.At.Y,p.At.Z,p.Across,p.Along,p.Foam,p.Kind})f.Write(v);
    }
    sealed class Flat : ISea { public float Height(V p)=>0; }
}
