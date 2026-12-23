using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : CoastView
    {
        static Task<(NeedleArt Art,List<Shard> Shards)> drawing; // The scenery and its meshes to be, being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the scenery out, which takes a second or two, so a crew likely to come here does not wait for it. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(()=>
        {
            var art=new NeedleArt();var shards=new List<Shard>(); // One shard for each of its pieces.
            foreach(var piece in art.Pieces)shards.Add(new Shard(piece.Surface,piece.Points,piece.Normals,piece.Uv));
            return (art,shards);
        });
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        // surfaces: one material for each of NeedleArt.Surfaces, in that order. Null in scenes generated before there were any.
        public static NeedleView Visit(Material[] surfaces)
        {
            float from=Time.realtimeSinceStartup;          // When the visit began, seconds.
            Prepare();var task=drawing;drawing=null;var (art,shards)=task.Result; // Waits here if nobody asked early enough. After an error nothing stays behind, and the next visit tries again.
            float done=Time.realtimeSinceStartup;          // When the shapes were there, seconds.
            var coast=Raise<NeedleView>("Needle Sound",view=>view.Build(art,shards,surfaces));
            if(Debug.isDebugBuild)Debug.Log($"[NEEDLE] waited {done-from:0.00} s for the shapes, built the coast in {Time.realtimeSinceStartup-done:0.00} s");
            return coast;
        }
        void Build(NeedleArt art,List<Shard> shards,Material[] surfaces)
        {
            Paint(NeedleArt.Lamp);
            foreach(var lamp in art.Lamps)Floodlight.Quay(transform,lamp.At.U(),NeedleArt.Deck,Floodlight.DockLux,lamp.Out.U()); // At: the lantern. Out: away from its wall.
            foreach(var piece in shards)
                Part(piece,System.Array.IndexOf(NeedleArt.Surfaces,piece.Surface),surfaces).UploadMeshData(true); // True frees the copy in main memory.
            foreach(var shore in NeedleSound.Map.Land)Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
            foreach(var stack in NeedleSound.Map.Stacks)Wall(NeedleArt.Rim(stack),6);
        }
    }
}
