using System;

namespace Minnow
{
    public enum FootCue { Plate, Grate, Cabin, Landing, Splash, Paddle, Rung, Breath, Drip }

    // Mono one-shots. Synthesize once on scene load. No per-contact buffer allocation.
    public static class ContactAudio
    {
        public const int Rate=24000;
        public static float[] Bake(FootCue sound)
        {
            var random=new Random(903+(int)sound);
            float duration=sound==FootCue.Splash ? 1.05f:sound==FootCue.Breath ? .72f:.46f;
            var data=new float[(int)(Rate*duration)];
            float bass=0,low=0,mid=0,last=0;
            for(int i=0;i<data.Length;i++)
            {
                float t=i/(float)Rate;
                float n=(float)random.NextDouble()*2-1;
                mid+=.48f*(n-mid);low+=.14f*(n-low);bass+=.032f*(low-bass);
                float Tone(float hz)=>MathF.Sin(t*6.283185f*hz);
                float Decay(float rate)=>MathF.Exp(-rate*t);
                float Swell(float at,float width)=>MathF.Exp(-MathF.Pow((t-at)/width,2));
                float fabric=(mid-low)*Swell(.125f,.061f)*.095f;
                float wet=.95f*low+.29f*mid+1.3f*bass;
                float sample;
                if(sound==FootCue.Splash || sound==FootCue.Paddle)
                {
                    bool big=sound==FootCue.Splash;
                    sample=wet*(big ? .86f*Decay(3)+.34f*Swell(.26f,.12f):.91f*Swell(.14f,.098f))+
                        (big ? .42f*Tone(91-44*t)*Decay(13):.09f*Tone(205+223*t)*Decay(15));
                    sample+=.14f*(n-mid)*Swell(big ? .23f:.19f,.10f);
                }
                else if(sound==FootCue.Breath)
                    sample=(mid-low+.65f*bass)*(.75f*Swell(.19f,.11f)+.32f*Swell(.48f,.14f));
                else if(sound==FootCue.Drip)
                    sample=.48f*Tone(675+2800*t)*Decay(43)+.22f*mid*Decay(32);
                else
                {
                    bool grate=sound==FootCue.Grate, cabin=sound==FootCue.Cabin;
                    bool rung=sound==FootCue.Rung,land=sound==FootCue.Landing;
                    float hz=rung ? 594:grate ? 312:cabin ? 133:217;
                    float metal=(.19f*Tone(hz)+.08f*Tone(hz*2.37f)+.035f*Tone(hz*4.19f))*
                        Decay(cabin ? 37:rung ? 15:21);
                    float boot=(.36f*Tone((land ? 101:132)-195*t)+1.1f*bass)*Decay(land ? 16:27);
                    sample=metal+boot+(mid*.46f+low*.44f)*Decay(37)+fabric;
                    if(grate || land) sample+=.46f*low*Swell(.067f,.025f);
                }
                last+=.85f*(sample-last);
                data[i]=Math.Clamp(last,-.98f,.98f)*Math.Clamp(MathF.Min(t,duration-t)*510,0,1);
            }
            return data;
        }
    }
}
