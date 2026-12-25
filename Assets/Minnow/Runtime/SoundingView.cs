using System.Collections;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // The Sounding's coast in the main game: SoundingArt's harbor and SoundingLand's shore and mountains as meshes, and walls that stop hulls and swimmers.
    public sealed class SoundingView : CoastView
    {
        public const float Sight=16000; // How far the camera must see to show the mountains, metres.
        public const int Models=35;      // Detailed models that SoundingBuilder puts on the docks.
        const float Slice=.004f;         // Longest to work on a coast ahead of time in one frame, seconds. One big piece can take longer.
        static SoundingView ready;       // The coast from the moment somebody asked for it. Hidden until the first visit.
        static Task<List<Shard>> drawing; // The shapes being worked out on another thread. Null until asked for, and again once a coast has them.
        Task<List<Shard>> shapes;        // The same, once this coast has taken them. Null again when they are all built.
        IEnumerator<bool> steps;         // Builds one mesh or wall for each step.
        bool built;                      // All steps are done.
        public static bool Ready=>ready && ready.built; // The coast is complete, so sailing there does not wait for it.
        // Whether a prefab of the detailed models, or its copy on show, has them all with their shapes. gear: that object.
        public static bool Whole(GameObject gear)
        {
            if(!gear || gear.transform.childCount!=Models)return false;
            foreach(Transform model in gear.transform)
                if(!System.Array.Exists(model.GetComponentsInChildren<MeshFilter>(true),shape=>shape.sharedMesh && shape.GetComponent<MeshRenderer>()))return false;
            return true;
        }
        // Starts working the shapes out, which needs no textures. Safe to call again.
        public static void Prepare(){if(!ready)drawing??=Task.Run(Draw);}
        // Drops whatever was made ready or shown, so that the next game starts afresh.
        public static void Forget()
        {
            drawing=null;var coast=ready;ready=null;
            if(coast){coast.gameObject.SetActive(false);Destroy(coast.gameObject);}
        }
        // Starts building the coast out of sight, a little each frame, so a crew likely to come here does not wait for it. Safe to call again.
        // surfaces, gear: as in Visit.
        public static void Prepare(Material[] surfaces,GameObject gear)
        {
            if(!ready)ready=Raise<SoundingView>("The Sounding",view=>view.Begin(surfaces,gear));
        }
        // surfaces: one material for each of SoundingArt.Surfaces and then SoundingLand.Surfaces. Null in scenes generated before there were any.
        // gear: the detailed models on the docks, a prefab in world metres. Null as well.
        public static SoundingView Visit(Material[] surfaces,GameObject gear)
        {
            Prepare(surfaces,gear);var view=ready;
            float from=Time.realtimeSinceStartup;int left=0; // When the wait began, seconds, and the steps nobody had done yet.
            while(view.Next())left++; // Waits here if nobody asked early enough.
            float done=Time.realtimeSinceStartup;            // When the coast was complete, seconds.
            view.under.gameObject.SetActive(true);
            if(Debug.isDebugBuild)Debug.Log($"[SOUNDING] {left} steps left at arrival took {done-from:0.00} s, showing the coast {Time.realtimeSinceStartup-done:0.00} s");
            return view;
        }
        void Begin(Material[] surfaces,GameObject gear)
        {
            under=new GameObject("Scenery").transform;under.SetParent(transform,false);under.gameObject.SetActive(false);
            Paint(SoundingArt.Lamp);
            Prepare();shapes=drawing;drawing=null;steps=Build(surfaces,gear);
            StartCoroutine(Ahead());
        }
        IEnumerator Ahead()
        {
            do yield return null;while(shapes!=null && !shapes.IsCompleted); // A crew that sails before the shapes are done has the coast finished by Visit.
            while(true)
            {
                float stop=Time.realtimeSinceStartup+Slice; // When this frame's share is used up, seconds.
                do{if(!Next())yield break;}while(Time.realtimeSinceStartup<stop);
                yield return null;
            }
        }
        // Does the next step. False when the coast is complete. After an error nothing stays behind, and the next visit tries again.
        bool Next()
        {
            try{return !(built=!steps.MoveNext());}
            catch{Forget();throw;}
        }
        // Runs on another thread, so it touches no Unity objects.
        static List<Shard> Draw()
        {
            const float block=400; // Pieces of one surface in the same square of this many metres become one mesh.
            var parts=new Dictionary<(string Surface,int X,int Z),(List<V> Points,List<V> Normals,List<UV> Uv)>();
            void Add(string surface,List<V> points,List<V> normals,List<UV> uv)
            {
                if(points.Count==0)return;
                var key=(surface,Mathf.FloorToInt(points[0].X/block),Mathf.FloorToInt(points[0].Z/block));
                if(surface==SoundingArt.Lamp)key=(surface,0,0); // All lit windows and lamps are one small mesh.
                if(!parts.TryGetValue(key,out var part))parts[key]=part=(new List<V>(),new List<V>(),new List<UV>());
                part.Points.AddRange(points);part.Normals.AddRange(normals);part.Uv.AddRange(uv);
            }
            foreach(var p in new SoundingArt().Pieces)Add(p.Surface,p.Points,p.Normals,p.Uv);
            foreach(var p in new SoundingLand().Pieces)Add(p.Surface,p.Points,p.Normals,p.Uv);
            var made=new List<Shard>();
            foreach(var part in parts)
            {
                var (points,normals,uv)=part.Value;
                made.Add(new Shard(part.Key.Surface,points,normals,uv));
            }
            return made;
        }
        IEnumerator<bool> Build(Material[] surfaces,GameObject gear)
        {
            var names=new List<string>(SoundingArt.Surfaces);names.AddRange(SoundingLand.Surfaces); // In the order of surfaces.
            foreach(var part in shapes.Result)
            {
                Part(part,names.IndexOf(part.Surface),surfaces).UploadMeshData(true); // -1 for a lamp. True frees the copy in main memory.
                yield return true;
            }
            shapes=null;
            if(gear){Instantiate(gear,under,false).name="Detailed models";yield return true;}
            foreach(var shore in SoundingWater.Land){Wall(shore,2.6f);yield return true;}
            foreach(var dock in SoundingWater.Docks){Wall(dock,.55f);yield return true;} // Just under the planks.
            foreach(var row in SoundingWater.Floats){Wall(row,.55f);yield return true;}
            foreach(var thing in SoundingWater.Others){Wall(thing,2.6f);yield return true;}
            foreach(var pile in SoundingWater.Piles)
            {
                var rim=new V[24]; // The round outline that the rules know.
                for(int i=0;i<rim.Length;i++)rim[i]=pile.Point+Soundings.Unit(i*360f/rim.Length)*pile.Radius;
                Wall(rim,5);yield return true;
            }
            // Real light under SoundingArt's yard lamps. lamp: chart metres east and north of each post.
            foreach(var lamp in new[]{(137.3f,284.46f),(178.65f,315.55f),(200.1f,284.44f),(123.9f,348.5f),(179.2f,348.5f)})
            {
                var post=SoundingWater.P(lamp.Item1,lamp.Item2).U();
                Floodlight.Hang(under,post+Vector3.up*(SoundingArt.Deck+6.8f),post+Vector3.up*SoundingArt.Deck,Floodlight.DockLux);
            }
        }
    }
}
