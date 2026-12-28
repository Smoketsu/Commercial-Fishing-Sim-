using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws how the fish in a net move while it is still in the water: they circle with their backs out, leap in turn and break the surface.
    // Tin Minnow's net and the Blue Heron's trawl and ring net share it. Each owner places its own fish models where Swim says.
    sealed class NettedFish
    {
        const int Rings=4,Showers=2;         // Broken white rings that spread from one splash, and clouds of drops over it.
        const float Never=99;
        readonly Transform[] froth,drops;    // Those of each fish. Copies of the ones round a hooked fish.
        readonly Vector3[] broke;            // Where each fish last broke the surface, in the world. Its height is of no use.
        readonly float[] since;              // Seconds since then in the last frame, or Never.
        readonly System.Func<Vector3,float> sea; // Height of the drawn sea at a world point.
        readonly MaterialPropertyBlock silver=new MaterialPropertyBlock(); // Makes the fish bright enough to see from the winch.
        readonly HashSet<Transform> shining=new HashSet<Transform>(); // The fish models that wear it now.
        float swum;                          // Seconds the fish have circled, counted slower in a wide net so that they never race.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;

        // root: parent of the white water. rod: the rig whose splashes are copied. paints: list that owns the new material. lit: its shader.
        // most: fish that can be drawn. sea: see the field.
        public NettedFish(Transform root,FishView.Rig rod,List<Material> paints,Shader lit,int most,System.Func<Vector3,float> sea)
        {
            this.sea=sea;
            var white=NetRigView.Paint(paints,lit,"White water",new Color(.86f,.93f,.92f),0);
            white.SetFloat("_EmissiveExposureWeight",0);white.SetVector("_EmissiveColor",new Vector4(.22f,.25f,.25f,1)); // Always this bright, so that it shows at night too.
            Transform White(Transform from) // Copies a part of the rods' splashes.
            {
                var t=Object.Instantiate(from,root,false);
                foreach(var part in t.GetComponentsInChildren<Renderer>(true)){part.sharedMaterial=white;part.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;}
                return t;
            }
            froth=new Transform[most*Rings];drops=new Transform[most*Showers];broke=new Vector3[most];since=new float[most];
            for(int i=0;i<froth.Length;i++)froth[i]=White(rod.foam);
            for(int i=0;i<drops.Length;i++)drops[i]=White(rod.spray);
            silver.SetColor("_BaseColor",new Color(1.8f,1.9f,1.9f)); // Times the colours of the model.
            silver.SetFloat("_EmissiveExposureWeight",0);silver.SetVector("_EmissiveColor",new Vector4(.08f,.1f,.105f,1)); // Under half of the white water's.
            Rest(0);
        }
        // Moves fish i, call once a frame for each. net, room: middle of the net in the world, and the radius of the ball of fish, metres. See NetBall.
        // spread: size of the leaps and splashes, 0 alongside, 1 at 15 m, more for a net farther off. Gives back the middle of the fish in the world, and how it is turned: nose +X, back up.
        public void Swim(int i,Vector3 net,float room,float spread,out Vector3 at,out Quaternion way)
        {
            if(i==0)swum+=Time.deltaTime*NetBall.Tight/room;
            float turn=swum*(70+i%3*22)+i*137;   // Its way round the net, degrees.
            var leap=NetBall.Leap(i,Time.time,spread);
            var here=Sea(net+NetBall.Place(i,turn,room).U());
            if(leap.Splash<since[i])broke[i]=here; // The white water stays there, while the net and the fish move on.
            since[i]=leap.Splash;
            // The nose swings a little with each beat of the tail, and the fish rolls so that its silver side flashes.
            way=Quaternion.Euler(0,turn+7*Mathf.Sin(Time.time*13+i*2),0)*Quaternion.AngleAxis(leap.Nose,Z)*Quaternion.AngleAxis(55*Mathf.Sin(Time.time*4+i*2),X);
            at=here+Y*leap.Height;
            Splash(i,Sea(broke[i])+Y*.035f,leap.Splash,spread);
        }
        // How many times larger than life a fish of this kind is drawn. Even a salmon is small to see from 15 m away.
        public static float Grow(MarketFish kind,float spread)=>FishMark.Length(kind)>45?1.1f+.5f*spread:1.25f+1.05f*spread;
        // Clears the white water of fish number from and all after it.
        public void Rest(int from){for(int i=from;i<since.Length;i++)Splash(i,default,since[i]=Never,0);}
        // Gives a fish model the bright silver, or takes it off again.
        public void Shine(Transform t,bool on)
        {
            if(on?shining.Add(t):shining.Remove(t)) // The same model may lie in the well a moment later.
                foreach(var part in t.GetComponentsInChildren<Renderer>(true))part.SetPropertyBlock(on?silver:null);
        }
        // These models are about to be destroyed or replaced.
        public void Forget(IEnumerable<Transform> models)=>shining.ExceptWith(models);
        Vector3 Sea(Vector3 p){p.y=sea(p);return p;} // The surface at p.
        // Splash of fish i. at: where it broke the surface, in the world. age: seconds ago. spread: see Swim. The gillnet's markers and seal use it too.
        // drip: false leaves out the drops and draws only the rings of foam.
        public void Splash(int i,Vector3 at,float age,float spread,bool drip=true)
        {
            for(int k=0;k<Rings;k++) // Each one starts later and stays smaller, so that together they look like broken water.
                FishView.Effect(froth[i*Rings+k],at,Quaternion.Euler(0,57*i+80*k,0),new Disturbance(default,age-.1f*k,(.3f+.25f*spread)*(1-.2f*k)).Foam.U());
            for(int k=0;drip && k<Showers;k++) // Slower than round a rod's fish, because these fish are larger and farther off.
                FishView.Effect(drops[i*Showers+k],at,Quaternion.Euler(0,57*i+115*k,0),new Disturbance(default,age*(.62f-.12f*k),(.6f+.9f*spread)*(1-.25f*k)).Spray.U());
        }
    }
}
