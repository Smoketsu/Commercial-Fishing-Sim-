using UnityEngine;
using UnityEngine.Rendering;

namespace Minnow
{
    // Lamps and lasers of the rave on the Northbound. Presentation only. Core/Rave.cs holds the beat and the colours. Guide: Docs/Rave.md.
    sealed class RaveView
    {
        const int Washes=4,Lasers=10;                        // Coloured lamps over the deck, and laser beams.
        const float Long=70,Wide=.045f;                      // Length and width of a beam, metres.
        const float Bar=Mathf.PI/4;                          // Turn of the sweep in one beat, radians: there and back in two bars.
        const float Day=.6f,Dark=9000;                       // Light of a lamp on the deck: share of the daylight, and what it adds to that, lux.
        const float LaserDay=.5f,LaserDark=6000;             // The same for how bright a beam is, nits.
        readonly Transform root;                             // Everything here, in deck metres.
        readonly PartyView dots;                             // Spots of light on the walls of the bridge.
        readonly Light[] washes=new Light[Washes];
        readonly LampGlow[] hazes=new LampGlow[Washes];      // The beams of those lamps in the haze.
        readonly LineRenderer[] lasers=new LineRenderer[Lasers];
        readonly Material[] beams=new Material[Lasers];      // One for each beam. Destroyed with the view.

        // ship: the Northbound's own root, so that everything goes when another boat sails.
        public RaveView(Transform ship)
        {
            root=NetRigView.Group(ship,"Rave",Vector3.zero);
            dots=new PartyView(root);
            for(int i=0;i<Washes;i++)
            {
                // Two at each front corner of the bridge roof, beside her floodlights. Show aims them.
                Floodlight.Hang(root,new Vector3(i%2==0?-2.4f:3.1f,5.8f,-6.5f),new Vector3(0,0,8),1,55);
                washes[i]=root.GetChild(root.childCount-1).GetComponent<Light>();
                hazes[i]=washes[i].GetComponent<LampGlow>();
                washes[i].name="Rave lamp "+(i+1);
            }
            for(int i=0;i<Lasers;i++)
            {
                var beam=beams[i]=new Material(Shader.Find("HDRP/Lit")){name="Laser "+(i+1)};
                beam.SetColor("_BaseColor",Color.black);     // Only its own light.
                var line=lasers[i]=NetRigView.Group(root,"Laser "+(i+1),new Vector3(i%2==0?-2.3f:3,6.15f,-6.8f)).gameObject.AddComponent<LineRenderer>();
                line.useWorldSpace=false;line.positionCount=2;line.startWidth=line.endWidth=Wide;
                line.sharedMaterial=beam;line.shadowCastingMode=ShadowCastingMode.Off;line.receiveShadows=false;
            }
        }
        // time: seconds into the music. daylight: what the sun gives now, lux, 0 at night.
        // calm: this player wants fewer flashes. Then nothing moves or pulses, and only the colours drift.
        public void Show(float time,float daylight,bool calm)
        {
            root.gameObject.SetActive(true);
            float glow=Rave.Glow(time,calm);                 // Share of the full light now.
            float beat=calm?0:time/Disco.Beat;               // Beats of the sweep. It stands still when calm.
            Color Tint(float far)=>Color.HSVToRGB(Mathf.Repeat(Rave.Shade(time,calm)+far,1),1,1); // far: round the wheel of colours, 0 to 1.
            dots.Show(new Vector3(.35f,5.35f,-7.9f),daylight,0,calm,.3f*glow); // Under the ceiling in front of the captain.
            for(int i=0;i<Washes;i++)
            {
                var lamp=washes[i];
                float swing=Mathf.Sin(beat*Bar+i*1.7f);      // -1 to 1 across the deck.
                var way=new Vector3(3.2f*swing,0,i<2?1:9)-lamp.transform.localPosition; // To the pot deck, or toward the bow.
                lamp.transform.localRotation=Quaternion.LookRotation(way);
                float full=(daylight*Day+Dark)*way.sqrMagnitude; // At its brightest, candela. Light falls with the square of the distance.
                lamp.intensity=full*glow;hazes[i].Full(full);
                lamp.color=Tint(i*.27f);
            }
            for(int i=0;i<Lasers;i++)
            {
                int side=i%2==0?-1:1;                        // Port or starboard.
                float turn=side*(12+20*(i/2)+16*Mathf.Sin(beat*Bar+i/2)),up=14+12*Mathf.Sin(beat*Bar*2+i*.8f); // Degrees from the bow, and above level.
                lasers[i].SetPosition(1,Quaternion.Euler(-up,turn,0)*Vector3.forward*Long);
                Color tint=Tint(.5f+i/2*.13f).linear*((daylight*LaserDay+LaserDark)*glow);
                beams[i].SetVector("_EmissiveColor",tint);   // SetColor would convert the bright linear colour once more.
            }
        }
        public void Hide(){if(root)root.gameObject.SetActive(false);}
        public void Dispose()
        {
            dots.Dispose();
            if(root)Object.Destroy(root.gameObject);
            foreach(var beam in beams)Object.Destroy(beam);
        }
    }
}
