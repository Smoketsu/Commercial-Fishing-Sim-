using System;
using System.Diagnostics;
using Minnow;

// Presentation math only. Excludes IMGUI, audio DSP and engine allocations.
static class PresentationBench
{
    public static void Run()
    {
        var layout=new DeckLayout();var mix=new DeckMix();
        int total=0;
        void Frame(int n)
        {
            mix.Step(1f/60,.72f,false,n%600<300?0:1,false,n%300<60);
            layout.Begin(1511,850);
            for(int i=0;i<6;i++)layout.Place(1196,16+i*39,298,34,out _);
            for(int i=0;i<5;i++)layout.Place(480,30,320,33,out _);
            total+=layout.Count;
        }
        for(int i=0;i<5000;i++)Frame(i);
        var sw=new Stopwatch();long before=GC.GetAllocatedBytesForCurrentThread();
        sw.Start();
        for(int i=0;i<100000;i++)Frame(i);
        sw.Stop();long bytes=GC.GetAllocatedBytesForCurrentThread()-before;
        if(total!=1155000 || bytes!=0)throw new Exception($"Deck placement or allocation: {total}, {bytes}");
        Console.WriteLine($"PASS  Deck math 100000 frames: {sw.Elapsed.TotalMilliseconds:F2} ms, {bytes} bytes");
    }
}
