using UnityEngine;

namespace Minnow
{
    // References are baked by TrialBuilder. No per-frame object searches or new birds.
    public sealed class InletGulls : MonoBehaviour
    {
        public Transform[] birds;
        public AudioClip[] calls;
        public AudioSource voice;
        readonly GullCalls timing=new GullCalls();

        public void Silence()
        {
            timing.Silence();
            if(voice && voice.isPlaying)voice.Stop();
        }
        void OnDisable()=>Silence();

        public void Present(float now,Vector3 ear,float gain,bool quiet)
        {
            if(quiet || gain<=.001f || !isActiveAndEnabled){Silence();return;}
            int mask=0;
            for(int i=0;i<birds.Length;i++)
            {
                var bird=birds[i];
                if(bird && bird.gameObject.activeInHierarchy &&
                    (bird.position-ear).sqrMagnitude<GullCalls.Range*GullCalls.Range)mask|=1<<i;
            }
            bool playing=voice.isPlaying;
            if(mask==0 || (playing && (mask & (1<<timing.Bird))==0)){Silence();return;}
            bool start=timing.Start(now,mask,playing);
            if(!start && !playing)return;
            transform.position=birds[timing.Bird].position;
            voice.volume=gain*timing.Gain;
            if(!start)return;
            voice.clip=calls[(int)timing.Clip];
            voice.Play();
        }
    }
}
