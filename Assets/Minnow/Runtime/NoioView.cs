using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // Noio Bay's ground and pier in the main game: NoioLand's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NoioView : CoastView
    {
        static Task<List<Shard>> drawing; // The shapes being worked out on another thread. Null until asked for, and again once a coast has them.
        // Starts working the shapes out, so a crew likely to come here does not wait for them. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(()=>
        {
            var shards=new List<Shard>();
            foreach(var p in new NoioLand().Pieces)shards.Add(new Shard(p.Surface,p.Points,p.Normals,p.Uv));
            return shards;
        });
        // Drops shapes that were worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        // Waits for the shapes if nobody asked early enough.
        // surfaces: one material for each of NoioLand.Surfaces, in that order. Null in scenes generated before there were any.
        public static NoioView Visit(Material[] surfaces)
        {
            Prepare();var task=drawing;drawing=null; // After an error nothing stays behind, and the next visit tries again.
            return Raise<NoioView>("Noio Bay",view=>
            {
                view.Paint("FFD9A0"); // Its lamps come with the harbor.
                foreach(var piece in task.Result)view.Part(piece,System.Array.IndexOf(NoioLand.Surfaces,piece.Surface),surfaces).UploadMeshData(true); // True frees the copy in main memory.
                foreach(var shore in NoioBay.Coast)view.Wall(shore,2.6f);
                foreach(var dock in NoioBay.Docks)view.Wall(dock,NoioLand.Deck-.05f); // Just under its top.
            });
        }
    }
}
