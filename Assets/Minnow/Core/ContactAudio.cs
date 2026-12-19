using System;
using static System.MathF;

namespace Minnow
{
    public enum FootCue { Plate, Grate, Cabin, Landing, Splash, Paddle, Rung, Breath, Drip }

    // Bake once. Same surface resonances on each take, independent heel, fabric and spray detail.
    public static class ContactAudio
    {
        public const int Rate=24000;
        public static float[] Bake(FootCue sound,int take=0)
        {
            var random=new Random(903+41*take+(int)sound);
            float duration=sound==FootCue.Splash ? 1.24f:sound==FootCue.Breath ? .83f:
                sound==FootCue.Paddle ? .59f:.47f;
            var data=new float[(int)(Rate*duration)];
            float bass=0,low=0,mid=0,last=0;
            float roll=.061f+.017f*(float)random.NextDouble();
            for(int i=0;i<data.Length;i++)
            {
                float t=i/(float)Rate;
                float n=(float)random.NextDouble()*2-1;
                mid+=.48f*(n-mid);low+=.14f*(n-low);bass+=.032f*(low-bass);
                float Tone(float hz)=>Sin(t*6.283185f*hz);
                float Decay(float rate)=>Exp(-rate*t);
                float Swell(float at,float width)
                {
                    float u=(t-at)/width;
                    return Exp(-u*u);
                }
                float sample;
                if(sound==FootCue.Splash || sound==FootCue.Paddle)
                {
                    bool big=sound==FootCue.Splash;
                    float hiss=mid-low,body=low-bass;
                    float rush=big ? .72f*Decay(3.5f)+.51f*Swell(.225f,.14f):
                        .57f*Swell(.084f,.072f)+.34f*Swell(.24f,.119f);
                    float spray=big ? .32f*Swell(.185f,.136f)+.17f*Swell(.51f,.21f):.19f*Swell(.137f,.12f);
                    sample=bass*(big ? 3.1f*Decay(3.2f):1.9f*Swell(.154f,.134f))+
                        body*rush+hiss*spray*(.82f+.12f*Tone(16)+.065f*Tone(37));
                    if(big) sample+=.33f*Tone(84-97*t)*Decay(19)+.22f*n*Decay(15);
                }
                else if(sound==FootCue.Rung)
                {
                    // A damp rubber slap, then jacket strain as weight transfers.
                    float grip=(.28f*mid+.7f*low+1.9f*bass)*Decay(38);
                    float ring=(.077f*Tone(349+16*take)+.03f*Tone(817))*Decay(21);
                    float rub=(.31f*(mid-low)+.61f*low)*Swell(.071f+.015f*take,.044f);
                    sample=grip+ring+rub+(.18f*mid+.62f*bass)*Swell(.161f,.071f);
                }
                else if(sound==FootCue.Breath)
                    sample=(.68f*(mid-low)+.74f*(low-bass))*(.68f*Swell(.17f,.095f)+.29f*Swell(.49f,.166f));
                else if(sound==FootCue.Drip)
                    sample=.14f*Tone(857+1790*t)*Decay(77)+.39f*mid*Decay(48)+.27f*low*Swell(.047f,.018f);
                else
                {
                    bool grate=sound==FootCue.Grate,cabin=sound==FootCue.Cabin;
                    bool land=sound==FootCue.Landing;
                    float hz=grate ? 312:cabin ? 133:217;
                    float metal=(.091f*Tone(hz)+.047f*Tone(hz*2.37f)+.025f*Tone(hz*4.19f))*
                        Decay(cabin ? 45:26);
                    float boot=(.27f*Tone((land ? 88:107)-205*t)+2.1f*bass)*Decay(land ? 15:23);
                    float toe=(.84f*low+.82f*bass+.115f*Tone(hz*.61f))*Swell(roll,land ? .036f:.023f);
                    float fabric=(mid-low)*Swell(.164f,.070f)*.094f;
                    sample=metal+boot+toe+(.44f*mid+.61f*low)*Decay(43)+fabric;
                    if(grate) sample+=.29f*mid*Swell(.039f,.014f);
                    if(land) sample+=.61f*low*Swell(.104f,.031f);
                }
                last+=.85f*(sample-last);
                data[i]=last;
            }
            // Short, overlapping bubble resonances follow the broad impact.
            int bubbles=sound==FootCue.Splash ? 180:sound==FootCue.Paddle ? 46:0;
            for(int j=0;j<bubbles;j++)
            {
                int at=(int)(random.NextDouble()*data.Length*.86);
                float f=380+2650*(float)random.NextDouble();
                float gain=.046f*(1-(float)at/data.Length);
                for(int n=0;n<1200 && at+n<data.Length;n++)
                {
                    float t=n/(float)Rate;
                    data[at+n]+=gain*Sin(2*PI*f*t*(1+1.6f*t))*Exp(-t*(65+f*.03f));
                }
            }
            for(int i=0;i<data.Length;i++)
                data[i]=Math.Clamp(data[i],-.98f,.98f)*Math.Clamp(Min(i,data.Length-1-i)*510f/Rate,0,1);
            return data;
        }
    }
}
