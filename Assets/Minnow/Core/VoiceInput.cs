using System;

namespace Minnow
{
    // Local 20 ms capture frames. The wire format remains 16 kHz mono.
    public sealed class VoiceInput
    {
        public const int DefaultThreshold=-49;
        const int Tail=18;
        readonly float[] mono=new float[Speech.Samples],lead=new float[Speech.Samples];
        int remaining;
        bool pending;
        public float LevelDb {get;private set;}=-80;
        // Device to open. preferred: the player's saved choice, where "" follows the system default.
        // Unity opens the default for "". Null means there is nothing to open. A missing choice is never replaced.
        public static string Resolve(string[] devices,string preferred)
        {
            if(devices==null || devices.Length==0)return null;
            if(string.IsNullOrEmpty(preferred))return "";
            return Array.IndexOf(devices,preferred)>=0 ? preferred : null;
        }
        public static int Backlog(int start,int end,int length,int frame)=>
            Math.Min((end-start+length)%length,frame*8);
        public void Reset()
        {
            remaining=0;pending=false;LevelDb=-80;
            Array.Clear(lead,0,lead.Length);
            Array.Clear(mono,0,mono.Length);
        }
        // Integrate the source interval for each output sample, including fractional
        // boundaries at 44.1 kHz. Use every channel for both the gate and transmission.
        public void Measure(float[] input,int channels)
        {
            int frames=input.Length/channels;
            float power=0;
            for(int i=0;i<mono.Length;i++)
            {
                int start=i*frames,end=start+frames;
                float sum=0;
                for(int k=start/mono.Length;k*mono.Length<end;k++)
                {
                    int weight=Math.Min(end,(k+1)*mono.Length)-Math.Max(start,k*mono.Length);
                    for(int ch=0;ch<channels;ch++)sum+=input[k*channels+ch]*weight;
                }
                float sample=sum/(frames*channels);
                mono[i]=sample;
                power+=sample*sample;
            }
            LevelDb=10*MathF.Log10(MathF.Max(1e-8f,power/mono.Length));
        }
        static byte[] Encode(float[] samples)
        {
            var data=new byte[Speech.Samples];
            for(int i=0;i<data.Length;i++)data[i]=Speech.Encode(samples[i]);
            return data;
        }
        public byte[] Packet(bool radio,int threshold,out byte[] onset)
        {
            onset=null;
            if(!radio)
            {
                if(LevelDb>=threshold || (remaining>0 && LevelDb>=threshold-5))remaining=Tail;
                else if(remaining>0)remaining--;
                else
                {
                    Array.Copy(mono,lead,mono.Length);pending=true;
                    return null;
                }
                if(pending)onset=Encode(lead);
            }
            pending=false;
            return Encode(mono);
        }
    }
}
