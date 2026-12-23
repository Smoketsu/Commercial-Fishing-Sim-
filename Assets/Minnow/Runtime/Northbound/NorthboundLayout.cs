using System;
using UnityEngine;

namespace Minnow.Northbound
{
    // Mirrors Resources/Northbound/Walk.json. JsonUtility fills fields by name, so names must match the file.
    // Every point is [starboard, up, forward] metres from the transom centre at main deck height.
    [Serializable] public sealed class NorthboundLayout
    {
        [Serializable] public sealed class Body
        {
            public float radius;  // half the player's width, metres
            public float height;  // standing height, metres
            public float eye;     // camera height above the feet, metres
            public float step;    // tallest ledge the player walks up, metres
            public float slope;   // steepest walkable ramp, degrees
        }
        [Serializable] public sealed class Ramp
        {
            public string name;
            public float[] low;   // centre of the foot of the stair
            public float[] high;  // centre of the head of the stair
            public float width;   // metres, across the stair
        }
        [Serializable] public class Box
        {
            public string name;
            public string mesh;   // cuts and paint only: the ship mesh the box applies to
            public float[] min;   // lowest corner
            public float[] max;   // highest corner
        }
        // A painted marking that the model raises off the plating as a thin slab. The box is thinnest across the slab.
        [Serializable] public sealed class Paint:Box
        {
            public float at;      // where the flat paint lies on the box's thinnest axis, metres
        }
        [Serializable] public sealed class Lamp
        {
            public float[] at;    // lamp position
            public float range;   // reach of the light, metres
            public float power;   // brightness, candela
        }
        // JsonUtility cannot read nested arrays, so a ladder path is one flat list.
        [Serializable] public sealed class Ladder
        {
            public string name;
            public float[] path;  // x, y, z triples from the bottom standing point to the top one
            public int Count=>path.Length/3;
            public Vector3 Point(int i)=>new Vector3(path[3*i],path[3*i+1],path[3*i+2]);
        }
        [Serializable] public sealed class Post
        {
            public string name;
            public string duty;   // one line shown while standing the post
            public string figure; // static crew mesh hidden while the player has the post, or empty
            public float floor;   // height of the deck the post stands on
            public float[] eye;   // camera position at the post
            public float yaw;     // starting view, degrees to starboard of the bow
            public float pitch;   // starting view, degrees below level
        }
        [Serializable] public sealed class Leg
        {
            public float[] at;    // where this leg of the tour ends
            public bool ladder;   // true when the leg is a ladder climb
        }

        public float[] spawn;     // where the player starts and returns after going overboard
        public Body body;
        public string[] ignore;   // meshes whose names start with these get no collision
        public Ramp[] ramps;      // hidden slopes over the three stairs
        public Box[] treads;      // steps the model leaves out
        public Box[] cuts;        // parts of the model that block a stair and are removed
        public Paint[] paint;     // raised markings laid flat on the plating
        public Ladder[] ladders;
        public Lamp[] lamps;
        public Post[] posts;
        public Leg[] tour;        // the scripted walk round the whole ship

        public static Vector3 V(float[] p)=>new Vector3(p[0],p[1],p[2]);
        public static NorthboundLayout Load()
        {
            var file=Resources.Load<TextAsset>("Northbound/Walk");
            if(!file)throw new InvalidOperationException("Missing Resources/Northbound/Walk.json");
            var layout=JsonUtility.FromJson<NorthboundLayout>(file.text);
            foreach(var ladder in layout.ladders)
                if(ladder.path==null||ladder.path.Length<6||ladder.path.Length%3!=0)
                    throw new InvalidOperationException("Bad ladder path: "+ladder.name);
            return layout;
        }
    }
}
