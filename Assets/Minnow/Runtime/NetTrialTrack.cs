using System;
using System.IO;
using UnityEngine;

namespace Minnow
{
    // Only attached to the listener in the opt-in scripted development player.
    public sealed class NetTrialTrack : MonoBehaviour
    {
#if DEVELOPMENT_BUILD || UNITY_EDITOR
        readonly byte[] ring=new byte[1<<20];
        volatile int read,write;
        volatile bool recording,overflow;
        FileStream file;

        public void Begin(string folder)
        {
            File.WriteAllText(Path.Combine(folder,"rate.txt"),AudioSettings.outputSampleRate.ToString());
            file=File.Create(Path.Combine(folder,"game.s16le"));
            recording=true;
        }

        // Never block the audio callback on the disk or allocate per sample.
        void OnAudioFilterRead(float[] data,int channels)
        {
            if(!recording || channels<1)return;
            int head=write;
            if(head-read+data.Length/channels*4>ring.Length){overflow=true;return;}
            for(int i=0;i<data.Length;i+=channels)
                for(int ear=0;ear<2;ear++)
                {
                    float level=data[i+(channels==1 ? 0:ear)];
                    short sample=(short)(Math.Min(1f,Math.Max(-1f,level))*32767);
                    ring[head++&(ring.Length-1)]=(byte)sample;
                    ring[head++&(ring.Length-1)]=(byte)(sample>>8);
                }
            write=head;
        }

        void LateUpdate()
        {
            if(file==null)return;
            int end=write;
            while(read<end)
            {
                int start=read&(ring.Length-1),count=Math.Min(end-read,ring.Length-start);
                file.Write(ring,start,count);
                read+=count;
            }
        }
        public void Close()
        {
            if(file==null)return;
            recording=false;
            LateUpdate();
            file.Dispose();
            file=null;
            if(overflow)Debug.LogWarning("NET111 audio buffer overrun");
        }
        void OnDestroy()=>Close();
#endif
    }
}
