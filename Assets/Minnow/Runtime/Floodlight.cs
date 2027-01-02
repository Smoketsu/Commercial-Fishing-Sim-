using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // Lamps strong enough to show under the sea's fixed exposure, for boats and docks. Presentation only.
    public static class Floodlight
    {
        public const float DeckLux=9000,DockLux=20000,DimLux=500; // DimLux: the deck on a squid night, trial. Light where a lamp points, lux. The clear noon sun gives 72,000.
        static readonly Color Warm=new Color(1,.86f,.67f);
        // parent: what the lamp hangs on. from: the lamp. at: the middle of what it lights. Both in the parent's metres. lux: light there.
        // cone: degrees across. inner: share of the cone, in percent, that is lit in full before the light starts to fade toward the edge.
        // fade: a camera farther away than this does not draw it, metres. Returns the light, for a caller that wants another colour.
        // shortcut: no shadows except from a boat's deck lamps on High, so other light also reaches under decks and roofs. Use LampGlow.Cast if that shows, at a cost in frame time.
        public static Light Hang(Transform parent,Vector3 from,Vector3 at,float lux,float cone=110,float inner=0,float fade=250)
        {
            var lamp=new GameObject("Floodlight").AddComponent<Light>();
            lamp.transform.SetParent(parent,false);
            lamp.transform.localPosition=from;
            var way=at-from;                                    // From the lamp to the lit place.
            lamp.transform.localRotation=Quaternion.LookRotation(way,Mathf.Abs(way.normalized.y)>.99f?Vector3.forward:Vector3.up);
            if(!lamp.TryGetComponent(out HDAdditionalLightData data))data=lamp.gameObject.AddComponent<HDAdditionalLightData>(); // HDRP's own light settings.
            lamp.type=LightType.Spot;lamp.spotAngle=cone;
            data.innerSpotPercent=inner;                        // HDRP does not read Unity's own innerSpotAngle.
            lamp.lightUnit=LightUnit.Candela;lamp.intensity=lux*way.sqrMagnitude; // Light falls with the square of the distance.
            lamp.range=way.magnitude*3;                         // Fades to nothing here, metres.
            lamp.color=Warm;lamp.shadows=LightShadows.None;
            data.fadeDistance=fade;
            lamp.gameObject.AddComponent<LampGlow>();           // Its beam in the haze, on High graphics only.
            return lamp;
        }
        // A lantern on the harbor quay of a charted region. lamp: its underside, world metres. floor: height of the planks.
        // On the open yard at the water it also shines up to 3 m out from the wall behind it, or most of its light would fall on that wall.
        // yard: 0 for a yard with many lanterns. One with few gets this light, lux, up to 14 m out, in a wide cone, so that no dark is left between them.
        // A low lantern reaches only 2.5 times its height, or the planks close to it would be brighter than at noon.
        // off: level unit direction away from the wall behind it, zero for a lantern on a post. In the lanes between the sheds it aims that way just far
        // enough to keep its own wall from glaring. A low one aims less far out, or it would light the wall across the lane instead.
        public static void Quay(Transform parent,Vector3 lamp,float floor,float yard=0,Vector3 off=default)
        {
            var way=ChartedWater.P(200,300).U()-lamp;way.y=0;   // Toward the middle of the yard, which every region has in the same place.
            float tall=lamp.y-floor;                            // Height over the planks, metres.
            bool open=ChartedWater.EN(lamp.N()).X>186;          // Farther west the lanterns hang in the lanes.
            var at=lamp+(open?Vector3.ClampMagnitude(way,yard>0?Mathf.Min(14,2.5f*tall):3):off*(tall<3?.5f:1.5f));
            at.y=floor;
            if(open && yard>0)Hang(parent,lamp,at,yard,120,30);
            else Hang(parent,lamp,at,DockLux);
        }
        // The aft or work deck lamps of the boat that sails, hung in the lamps of her model. hull: her drawn hull.
        // made: gets the material, for the caller to destroy. lux: light of each lamp on the deck.
        public static GameObject Boat(Transform hull,List<Object> made,float lux)
        {
            var root=NetRigView.Group(hull,"Deck floods",Vector3.zero);
            Material glass=null;                                // Glowing glass of Tin Minnow's lamps. The other models have bright lenses.
            if(!Deck.Big)
            {
                glass=new Material(Shader.Find("HDRP/Lit"));made.Add(glass);
                glass.SetColor("_BaseColor",Warm);glass.SetColor("_EmissiveColor",Warm*20000*lux/DeckLux); // Nits.
            }
            foreach(int side in new[]{-1,1})
            {
                // Tin Minnow's hang on her mast, the Heron's under the aft edge of her roof, the Northbound's at the front corners of her
                // bridge roof. The pairs of the two big boats are not in the middle.
                var from=Deck.Pick(new Vector3(1.03f*side,4.55f,.76f),new Vector3(1.085f*side+.635f,3.08f,3.25f),new Vector3(2.75f*side+.36f,5.78f,-6.55f));
                var at=Deck.Pick(new Vector3(.4f*side,0,-3),new Vector3(.8f*side,0,-3),new Vector3(1.2f*side,0,2.5f));
                Hang(root,from,at,lux).GetComponent<LampGlow>().Cast(); // The crew and the gear throw shadows on deck.
                if(!glass)continue;
                var pane=GameObject.CreatePrimitive(PrimitiveType.Cube);pane.name="Lamp glass";
                Object.Destroy(pane.GetComponent<Collider>());
                pane.transform.SetParent(root,false);
                var turn=Quaternion.LookRotation(at-from);
                pane.transform.SetLocalPositionAndRotation(from+turn*(Vector3.back*.04f),turn); // Just behind the light, metres.
                pane.transform.localScale=new Vector3(.32f,.2f,.02f);
                var skin=pane.GetComponent<Renderer>();skin.sharedMaterial=glass;skin.shadowCastingMode=ShadowCastingMode.Off;
            }
            return root.gameObject;
        }
    }
}
