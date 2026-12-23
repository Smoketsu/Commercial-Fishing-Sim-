using UnityEngine;

namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        // Prototype open-sided berth. Markers carry no collision or deck support.
        public static Transform BuildHarbor()
        {
            var t=new GameObject("Gull Inlet buyer").transform;
            t.position=Harbor.Berth.U();
            // Dark filling under the planks. InletArt draws the planks, posts, fenders and bollards.
            Box(t,"Quay","2E2A26",-14.35f,.12f,0,4.5f,.82f,33);
            // One continuous fender face avoids catching the hull between rubber blocks.
            Solid(t,new Vector3(-13.91f,-.85f,0),new Vector3(5.18f,3.5f,34));
            foreach(int s in new[]{-1,1})
            foreach(int end in new[]{-1,1})
            {
                float x=8*s,z=12*end;
                var p=Part(t,"Berth marker",s<0 ? "DF432A":"158E6E",
                    new Vector3(x,.33f,z),new Vector3(.77f,1.07f,.77f),PrimitiveType.Cylinder);
                Part(p,"Reflector",White,new Vector3(0,.62f,0),new Vector3(1.04f,.11f,1.04f),PrimitiveType.Cylinder);
                Part(p,"Lamp",Yellow,new Vector3(0,1.05f,0),Vector3.one*.46f,PrimitiveType.Sphere);
                var lamp=Root(t,"Beacon",new Vector3(x,1.92f,z)).gameObject.AddComponent<Light>();
                lamp.type=LightType.Point;lamp.intensity=820;lamp.range=6;
                lamp.color=s<0 ? new Color(1,.28f,.12f):new Color(.15f,1,.58f);
            }
            t.gameObject.SetActive(false);
            return t;
        }
        // Simple fenders and bollards for a quay without the detailed ones. t: the harbor.
        public static void PlainFenders(Transform t)
        {
            Box(t,"Quay face","48585E",-14,.19f,0,5,.96f,34);
            for(int i=-4;i<=4;i++)
                Box(t,"Quay fender",Black,-11.46f,.28f,i*3.65f,.28f,1.28f,.45f);
            foreach(int end in new[]{-1,1})
            {
                Part(t,"Bollard",Black,new Vector3(-11.77f,.91f,end*14),new Vector3(.32f,.25f,.32f),PrimitiveType.Cylinder);
                Part(t,"Bollard cap",Yellow,new Vector3(-11.77f,1.17f,end*14),new Vector3(.43f,.04f,.43f),PrimitiveType.Cylinder);
            }
        }
    }
}
