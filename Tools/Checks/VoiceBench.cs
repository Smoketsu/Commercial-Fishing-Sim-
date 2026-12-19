using System;
using System.Collections.Generic;
using Minnow;

// Constant nonzero signal makes empty playback samples observable. This checks
// continuity, not intelligibility. Times below are in 16 kHz samples.
static class VoiceBench
{
    public static void Run()
    {
        Console.WriteLine("samples,profile,lost,late,empty_percent,longest_empty_ms");
        foreach(int block in new[]{320,512,1024,2048,4096})
        foreach(bool jitter in new[]{false,true})
        {
            var queue=new SpeechQueue();
            var audio=new float[block];
            var data=new byte[Speech.Samples];
            Array.Fill(data,Speech.Encode(.12f));
            var arrivals=new List<(int At,int Seq)>();
            var random=new Random(314);
            int lost=0,late=0,total=0,empty=0,gap=0,longest=0,head=0;
            const int duration=Speech.Rate*60;
            for(int t=0;t<duration;t+=Speech.Samples)
            {
                int delay=jitter?random.Next(28)*16:0;
                if(jitter && random.Next(100)<2){lost++;continue;}
                arrivals.Add((t+800+delay,1+t/Speech.Samples));
            }
            arrivals.Sort();
            for(int t=0;t+block<=duration;t+=block)
            {
                while(head<arrivals.Count && arrivals[head].At<=t)
                    if(!queue.Push(arrivals[head++].Seq,data))late++;
                queue.Read(audio);
                if(t<Speech.Rate)continue;
                foreach(float x in audio)
                {
                    total++;
                    if(x==0){empty++;longest=Math.Max(longest,++gap);}
                    else gap=0;
                }
            }
            Console.WriteLine(FormattableString.Invariant(
                $"{block},{(jitter?"jitter":"clean")},{lost},{late},{100.0*empty/total:F3},{longest/16.0:F1}"));
        }
    }
}
