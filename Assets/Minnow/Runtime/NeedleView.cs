using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : CoastView
    {
        const float Pause=5;           // Between a failed try at the scenery and the next, seconds.
        const float Slice=.004f;       // Longest to work on a late coast in one frame, seconds. One big piece can take longer.
        static Task<(NeedleArt Art,Shard[] Shards)> drawing; // The scenery and its meshes to be, being worked out on another thread. Null until asked for, and again once a coast has taken it.
        Task<(NeedleArt Art,Shard[] Shards)> shapes; // The same, once this coast has taken it. Null again when it is all built.
        IEnumerator<bool> steps;       // Builds one mesh for each step. Null when it is complete, and after an error.
        Material[] surfaces;           // As in Visit.
        float again;                   // Unscaled game time before which failed scenery is not tried again, seconds.
        public bool Built {get;private set;} // All the scenery is there. The walls always are.
        // Starts working the scenery out, which takes seconds, so a crew likely to come here finds it ready. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(()=>
        {
            var art=new NeedleArt();var shards=new Shard[art.Pieces.Count]; // One shard for each of its pieces.
            Parallel.For(0,shards.Length,i=>
            {
                var piece=art.Pieces[i];shards[i]=new Shard(piece.Surface,piece.Points,piece.Normals,piece.Uv);
            });
            return (art,shards);
        });
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        // Never waits for the shapes: a host that stands still for seconds stops its guests too. If nobody asked early enough, the walls stand at once and the scenery follows.
        // surfaces: one material for each of NeedleArt.Surfaces, in that order. Null in scenes generated before there were any.
        public static NeedleView Visit(Material[] surfaces)
        {
            float from=Time.realtimeSinceStartup; // When the visit began, seconds.
            Prepare();var task=drawing;drawing=null; // After an error nothing stays behind, and the next visit tries again.
            bool early=task.IsCompleted;          // The shapes are there, so the whole coast can be too.
            var coast=Raise<NeedleView>("Needle Sound",view=>
            {
                view.Paint(NeedleArt.Lamp);
                foreach(var shore in NeedleSound.Map.Land)view.Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
                foreach(var stack in NeedleSound.Map.Stacks)view.Wall(NeedleArt.Rim(stack),6);
                view.surfaces=surfaces;view.Begin(task);
                if(early)while(view.Next()){}
            });
            if(Debug.isDebugBuild)Debug.Log($"[NEEDLE] {(early?"built the coast":"shapes not ready, built only the walls")} in {Time.realtimeSinceStartup-from:0.00} s");
            return coast;
        }
        // Starts on the scenery, which has a parent of its own so that a failed try can go without the walls.
        // task: the shapes, ready or not.
        void Begin(Task<(NeedleArt Art,Shard[] Shards)> task)
        {
            under=new GameObject("Scenery").transform;under.SetParent(transform,false);
            shapes=task;steps=Build();
        }
        // Finishes a late coast, a little each frame. Unity skips it while the coast is hidden.
        void Update()
        {
            if(Built)return;
            if(steps==null)
            {
                if(Time.unscaledTime<again)return;
                Prepare();var task=drawing;drawing=null;Begin(task);
            }
            if(!shapes.IsCompleted)return;
            float stop=Time.realtimeSinceStartup+Slice; // When this frame's share is used up, seconds.
            while(Next())if(Time.realtimeSinceStartup>=stop)return;
            if(Debug.isDebugBuild)Debug.Log("[NEEDLE] the late scenery is complete");
        }
        // Does the next step. False when the coast is complete. After an error the walls stay, and Update starts the scenery afresh after a pause.
        bool Next()
        {
            try
            {
                if(steps.MoveNext())return true;
                Built=true;steps=null;shapes=null;
                return false;
            }
            catch
            {
                steps=null;shapes=null;again=Time.unscaledTime+Pause;
                foreach(var part in under.GetComponentsInChildren<MeshFilter>())Destroy(part.sharedMesh); // Otherwise each try would keep its memory.
                under.gameObject.SetActive(false);Destroy(under.gameObject);
                throw;
            }
        }
        IEnumerator<bool> Build()
        {
            var (art,shards)=shapes.Result;
            foreach(var lamp in art.Lamps)Floodlight.Quay(under,lamp.At.U(),NeedleArt.Deck,Floodlight.DockLux,lamp.Out.U()); // At: the lantern. Out: away from its wall.
            foreach(var piece in shards)
            {
                Part(piece,System.Array.IndexOf(NeedleArt.Surfaces,piece.Surface),surfaces).UploadMeshData(true); // True frees the copy in main memory.
                yield return true;
            }
        }
    }
}
