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
        static bool shaded;                                      // The lamps that may throw shadows do so now.
        static float sight=2100;                                 // Metres until two thirds is lost in haze now.
        static float white=7450;                                 // Brightness that the camera shows as white now, nits.
        float full;                                              // The lamp's strength that its beam is worked out from, candela.
        Light bulb;                                              // Unity's own part of the lamp.
        public bool casts;                                       // Throws shadows. Each such lamp draws the boat once more every frame, so only the deck lamps do.
        HDAdditionalLightData data;                              // HDRP's own light settings.

        // drawn: whether beams are drawn from now on. shadows: whether shadows are, too. Only a test asks for beams alone.
        public static void Draw(bool drawn,bool shadows=true){on=drawn;shaded=drawn && shadows;Refresh();}
        // metres: how far one sees now. ev: the camera's exposure. Ocean tells both whenever the weather or the time of day changes.
        public static void Air(float metres,float ev)
        {
            float shown=1.2f*Mathf.Pow(2,ev);                    // HDRP's own rule for the brightness it shows as white, nits.
            if(metres==sight && shown==white)return;
            sight=metres;white=shown;
            if(on)Refresh();
        }
        static void Refresh(){foreach(var lamp in lit)lamp.Apply();}
        /// <summary>Lets this lamp throw shadows while High graphics are on.</summary>
        public void Cast(){casts=true;Apply();}
        /// <summary>For a lamp whose light pulses: the strength at its brightest, candela, so that the beam pulses along.</summary>
        public void Full(float candela){if(candela==full)return;full=candela;Apply();}
        void OnEnable(){lit.Add(this);Apply();}
        void OnDisable()=>lit.Remove(this);
        void Apply()
        {
            if(!data && !TryGetComponent(out data))return;
            if(!bulb)bulb=GetComponent<Light>();                 // Here, because Cast and Full may come before OnEnable on a hidden boat.
            if(full==0)full=bulb.intensity;
            data.volumetricDimmer=on && bulb.type!=LightType.Point?StormLight.LampHaze(sight,full,white):0; // Lamps that shine all round hang in the two rooms of Lantern Row, where a veil would only dull the picture.
            data.volumetricFadeDistance=Beams;
            if(!casts)return;
            data.shadowNearPlane=Near;data.shadowFadeDistance=Far;
            data.SetShadowResolution(512);                       // Pixels across its shadow picture.
            data.EnableShadows(shaded);
        }
    }
}
