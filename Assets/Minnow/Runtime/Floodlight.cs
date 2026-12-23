using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // Lamps strong enough to show under the sea's fixed exposure, for boats and docks. Presentation only.
    public static class Floodlight
    {
        public const float DeckLux=6000,DockLux=4000; // Light where a lamp points, lux. The clear noon sun gives 72,000.
        static readonly Color Warm=new Color(1,.86f,.67f);
        // parent: what the lamp hangs on. from: the lamp. at: the middle of what it lights. Both in the parent's metres. lux: light there.
        // shortcut: no shadows, so light also reaches under decks and roofs. Add them if that shows, at a cost in frame time.
        public static void Hang(Transform parent,Vector3 from,Vector3 at,float lux)
        {
            var lamp=new GameObject("Floodlight").AddComponent<Light>();
            lamp.transform.SetParent(parent,false);
            lamp.transform.localPosition=from;
            var way=at-from;                                    // From the lamp to the lit place.
            lamp.transform.localRotation=Quaternion.LookRotation(way,Mathf.Abs(way.normalized.y)>.99f?Vector3.forward:Vector3.up);
            if(!lamp.TryGetComponent(out HDAdditionalLightData data))data=lamp.gameObject.AddComponent<HDAdditionalLightData>(); // HDRP's own light settings.
            lamp.type=LightType.Spot;lamp.spotAngle=110;lamp.innerSpotAngle=40; // Degrees across, at the edge and where it starts to fade.
            lamp.lightUnit=LightUnit.Candela;lamp.intensity=lux*way.sqrMagnitude; // Light falls with the square of the distance.
            lamp.range=way.magnitude*2.2f;                      // Fades to nothing here, metres.
            lamp.color=Warm;lamp.shadows=LightShadows.None;
            data.fadeDistance=250;                              // Costs nothing for a camera farther away, metres.
            data.volumetricDimmer=0;                            // No glowing cones in haze.
        }
        // The aft or work deck lamps of the boat that sails: a housing, a glowing glass and the light of each. hull: her drawn hull.
        // made: gets the materials, for the caller to destroy.
        public static GameObject Boat(Transform hull,List<Object> made)
        {
            var root=NetRigView.Group(hull,"Deck floods",Vector3.zero);
            Material Paint(Color color,float glow)              // glow: light it gives off, nits.
            {
                var paint=new Material(Shader.Find("HDRP/Lit"));made.Add(paint);
                paint.SetColor("_BaseColor",color);
                if(glow>0)paint.SetColor("_EmissiveColor",color*glow);
                return paint;
            }
            Material dark=Paint(new Color(.03f,.035f,.04f),0),glass=Paint(Warm,20000);
            foreach(int side in new[]{-1,1})
            {
                // Tin Minnow's hang in her modelled mast lamps, the Heron's on the aft edge of her roof, the Northbound's over her bridge windows.
                var from=Deck.Pick(new Vector3(1.03f*side,4.55f,.76f),new Vector3(1.8f*side,3.78f,3.12f),new Vector3(2.4f*side+.4f,6.4f,-6.3f));
                var at=Deck.Pick(new Vector3(.4f*side,0,-3),new Vector3(.8f*side,0,-3),new Vector3(1.2f*side,0,2.5f));
                var turn=Quaternion.LookRotation(at-from);
                void Box(string name,float back,Vector3 size,Material paint) // back: metres behind the light.
                {
                    var box=GameObject.CreatePrimitive(PrimitiveType.Cube);box.name=name;
                    Object.Destroy(box.GetComponent<Collider>());
                    box.transform.SetParent(root,false);
                    box.transform.SetLocalPositionAndRotation(from+turn*(Vector3.back*back),turn);
                    box.transform.localScale=size;
                    var skin=box.GetComponent<Renderer>();skin.sharedMaterial=paint;skin.shadowCastingMode=ShadowCastingMode.Off;
                }
                if(Deck.Big)Box("Lamp housing",.13f,new Vector3(.4f,.28f,.16f),dark);
                Box("Lamp glass",.04f,new Vector3(.32f,.2f,.02f),glass);
                Hang(root,from,at,DeckLux);
            }
            return root.gameObject;
        }
    }
}
