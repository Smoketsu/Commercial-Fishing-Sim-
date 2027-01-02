using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // Lets a lamp light up the haze around it, and lets a deck lamp cast shadows. Both only on High graphics.
    // Floodlight.Hang puts it on every lamp it makes. Presentation only. Guide: Docs/Light-In-Fog.md.
    public sealed class LampGlow : MonoBehaviour
    {
        const float Near=.4f;                                    // Metres from the lamp to the first thing that throws a shadow, past its own housing.
        const float Far=60;                                      // A camera farther away than this sees no shadows of it, metres.
        const float Beams=120;                                   // The same for its beam in the haze. The haze ends nearer, see Reach in SeaTrial.Graphics.
        static readonly List<LampGlow> lit=new List<LampGlow>(); // Every lamp that is switched on.
        static bool on;                                          // This player's graphics level draws light in the haze.
        static float sight=2100;                                 // Metres until two thirds is lost in haze now.
        public bool casts;                                       // Throws shadows. Each such lamp draws the boat once more every frame, so only the deck lamps do.
        HDAdditionalLightData data;                              // HDRP's own light settings.

        // drawn: whether beams and shadows are drawn from now on.
        public static void Draw(bool drawn){on=drawn;Refresh();}
        // metres: how far one sees now. Ocean tells it whenever the weather changes.
        public static void Sight(float metres)
        {
            if(metres==sight)return;
            sight=metres;
            if(on)Refresh();
        }
        static void Refresh(){foreach(var lamp in lit)lamp.Apply();}
        /// <summary>Lets this lamp throw shadows while High graphics are on.</summary>
        public void Cast(){casts=true;Apply();}
        void OnEnable(){lit.Add(this);Apply();}
        void OnDisable()=>lit.Remove(this);
        void Apply()
        {
            if(!data && !TryGetComponent(out data))return;
            data.volumetricDimmer=on?StormLight.LampHaze(sight):0;
            data.volumetricFadeDistance=Beams;
            if(!casts)return;
            data.shadowNearPlane=Near;data.shadowFadeDistance=Far;
            data.SetShadowResolution(1024);                      // Pixels across its shadow picture.
            data.EnableShadows(on);
        }
    }
}
