using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum Order : byte { Look, Help, Brace, Repair, Return }
    public enum Anchor : byte
    {
        Helm, Chart, Pump, Ice, Ring, Ladder, Port, Starboard, Buoy, Buyer,
        Rail1, Rail2, Rail3, Rail4, Rail5, Rail6, School1, School2, School3
    }

    public static class Callouts
    {
        public static readonly string[] Names={"Helm","Chart","Service hatch","Ice chest","Life ring","Stern ladder",
            "Port seam","Starboard seam","Buoy","Buyer","Rail 1","Rail 2","Rail 3","Rail 4","Rail 5","Rail 6",
            "Port school","Starboard school","Outer school"};
        public static V Point(Anchor a,Frame hull,Fishery fish)
        {
            int index=(int)a;
            if(a>=Anchor.School1 && a<=Anchor.School3) return fish.Centre(index-(int)Anchor.School1);
            if(index>=(int)Anchor.Rail1) return hull.World(Deck.Socket(index-(int)Anchor.Rail1));
            if(a==Anchor.Buyer) return Harbor.Berth+V.UnitY*3;
            if(a==Anchor.Buoy) return Instruments.FloatPoint;
            return hull.World(a switch
            {
                Anchor.Helm=>Deck.Pilot+V.UnitY,Anchor.Chart=>Deck.Stations[1].Point+V.UnitY,
                Anchor.Pump=>Deck.Hatch,Anchor.Ice=>IceStation.Opening+V.UnitY*.072f,
                Anchor.Ring=>Deck.Rack,Anchor.Ladder=>Deck.Ladder,
                Anchor.Port=>Danger.Seam(1)+V.UnitY*.37f,_=>Danger.Seam(2)+V.UnitY*.37f
            });
        }
        public static bool Valid(Anchor a,Order order,int slot,Instruments panel,int schools)
        {
            int index=(int)a;
            if(slot<0 || slot>=6 || index>=Names.Length || (int)order>4) return false;
            if(a==Anchor.Buoy && panel.Buoy!=0) return false;
            int k=index-(int)Anchor.School1;
            return k<0 || (k<schools && panel.Navigator==slot+1 && panel.Contact==k+1 && panel.Confidence==100);
        }
    }

    public sealed partial class Watch
    {
        Duty markedBy;
        int markedSchool,markUntil;
        public bool Call(ulong sender,Anchor target,Order order)
        {
            int i=Find(sender);
            if((Mate!=null && target>=Anchor.School1) || sender==0 || !Callouts.Valid(target,order,i,Readings,Fishing.SchoolCount) || Crew[i].Mode==Mode.Ghost)
                return false;
            if((int)target>=(int)Anchor.School1)
            {
                markedBy=Duties[i];
                markedSchool=(int)target-(int)Anchor.School1;
                markUntil=Fishing.Hold.Clock+1500;
            }
            return true;
        }
    }

    public static class Speech
    {
        public const int Rate=16000, Samples=320;
        public const float Range=18;
        public static bool CanHear(Sailor talker,Sailor listener,Frame hull,bool radio)
        {
            if(talker.Id==0 || listener.Id==0 || talker.Id==listener.Id || listener.Id==ulong.MaxValue) return false;
            return radio || (talker.Mode!=Mode.Ghost &&
                V.DistanceSquared(talker.World(hull),listener.World(hull))<Range*Range);
        }

        // 20 ms of logarithmically companded mono audio. No continuous silence traffic.
        public static byte Encode(float sample)
        {
            float x=Math.Clamp(sample,-1,1);
            int magnitude=(int)MathF.Round(127*MathF.Log(1+255*MathF.Abs(x))/MathF.Log(256));
            return (byte)(128+Math.Sign(x)*magnitude);
        }
        public static float Decode(byte value)
        {
            int x=value-128;
            return Math.Sign(x)*(MathF.Pow(256,Math.Abs(x)/127f)-1)/255;
        }
    }

    // One producer on the network thread and a single Unity audio consumer.
    // Bound latency, discard late packets and conceal a short gap with silence.
    public sealed class SpeechQueue
    {
        readonly float[] buffer=new float[Speech.Samples*10];
        int cursor,count,last;
        bool playing;
        public bool Push(int sequence,byte[] data,bool restart=false)
        {
            if(data==null || data.Length!=Speech.Samples) return false;
            lock(buffer)
            {
                if(sequence<=last) return false;
                // A late frame from the other route must not erase queued audio.
                if(restart) {count=0;playing=false;}
                int gap=last==0 || restart ? 0:Math.Min(2,sequence-last-1);
                if(count+(gap+1)*Speech.Samples>buffer.Length) {count=0;playing=false;}
                if(count>0)
                    for(int j=0;j<gap*Speech.Samples;j++) buffer[(cursor+count++)%buffer.Length]=0;
                for(int j=0;j<data.Length;j++) buffer[(cursor+count++)%buffer.Length]=Speech.Decode(data[j]);
                last=sequence;
                return true;
            }
        }
        public void Read(float[] output)
        {
            lock(buffer)
            {
                if(!playing) playing=count>=Speech.Samples*3;
                int n=playing ? Math.Min(output.Length,count):0;
                for(int j=0;j<n;j++) output[j]=buffer[(cursor+j)%buffer.Length];
                cursor=(cursor+n)%buffer.Length;
                count-=n;
                if(n<output.Length) {playing=false;Array.Clear(output,n,output.Length-n);}
            }
        }
    }
}
