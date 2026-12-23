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
        // One mesh to be.
        sealed class Shard
        {
            public string Surface;                // One of SoundingArt.Surfaces or SoundingLand.Surfaces, or SoundingArt.Lamp.
            public List<V> Points=new List<V>();  // Three for each triangle, world metres.
            public List<V> Normals=new List<V>(); // Shading directions, one for each point.
            public List<UV> Uv=new List<UV>();    // Texture places, one for each point.
        }
        static Task<List<Shard>> drawing; // The coast being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the coast out, so a crew likely to come here does not wait for it. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(Draw);
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        static List<Shard> Draw()
        {
            const float block=400; // Pieces of one surface in the same square of this many metres become one mesh.
            var parts=new Dictionary<(string,int,int),Shard>();
            void Add(string surface,List<V> points,List<V> normals,List<UV> uv)
            {
                var key=(surface,Mathf.FloorToInt(points[0].X/block),Mathf.FloorToInt(points[0].Z/block));
                if(!parts.TryGetValue(key,out var part))parts[key]=part=new Shard{Surface=surface};
                part.Points.AddRange(points);part.Normals.AddRange(normals);part.Uv.AddRange(uv);
            }
            foreach(var p in new SoundingArt().Pieces)Add(p.Surface,p.Points,p.Normals,p.Uv);
            foreach(var p in new SoundingLand().Pieces)Add(p.Surface,p.Points,p.Normals,p.Uv);
            return new List<Shard>(parts.Values);
        }
        // surfaces: one material for each of SoundingArt.Surfaces and then SoundingLand.Surfaces. Null in scenes generated before there were any.
        public static SoundingView Visit(Material[] surfaces)
        {
            // Waits here if nobody asked early enough. After an error nothing stays behind, and the next visit tries again.
            Prepare();var task=drawing;drawing=null;
            var parts=task.Result;
            return Raise<SoundingView>("The Sounding",view=>view.Build(surfaces,parts));
        }
        void Build(Material[] surfaces,List<Shard> parts)
        {
            Paint(SoundingArt.Lamp);
            var names=new List<string>(SoundingArt.Surfaces);names.AddRange(SoundingLand.Surfaces); // In the order of surfaces.
            foreach(var part in parts)
                Part(part.Surface,names.IndexOf(part.Surface),surfaces,part.Points,part.Normals,part.Uv).UploadMeshData(true); // -1 for a lamp. True frees the copy in main memory.
            foreach(var shore in SoundingWater.Land)Wall(shore,2.6f);
            foreach(var dock in SoundingWater.Docks)Wall(dock,.55f); // Just under the planks.
            foreach(var row in SoundingWater.Floats)Wall(row,.55f);
            foreach(var thing in SoundingWater.Others)Wall(thing,2.6f);
            foreach(var pile in SoundingWater.Piles)
            {
                var rim=new V[24]; // The round outline that the rules know.
                for(int i=0;i<rim.Length;i++)rim[i]=pile.Point+Soundings.Unit(i*360f/rim.Length)*pile.Radius;
                Wall(rim,5);
            }
        }
    }
}
