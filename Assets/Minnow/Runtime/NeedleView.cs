using System.Threading.Tasks;
using UnityEngine;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : CoastView
    {
        static Task<NeedleArt> drawing; // The scenery being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the scenery out, which takes a second or two, so a crew likely to come here does not wait for it. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(()=>new NeedleArt());
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        // surfaces: one material for each of NeedleArt.Surfaces, in that order. Null in scenes generated before there were any.
        public static NeedleView Visit(Material[] surfaces)
        {
            Prepare();var task=drawing;drawing=null;var art=task.Result; // Waits here if nobody asked early enough. After an error nothing stays behind, and the next visit tries again.
            return Raise<NeedleView>("Needle Sound",view=>view.Build(art,surfaces));
        }
        void Build(NeedleArt art,Material[] surfaces)
        {
            Paint(NeedleArt.Lamp);
            foreach(var at in art.Lamps)Floodlight.Hang(transform,at.U(),new Vector3(at.X,NeedleArt.Deck,at.Z),Floodlight.DockLux);
            foreach(var piece in art.Pieces)
                Part(piece.Surface,System.Array.IndexOf(NeedleArt.Surfaces,piece.Surface),surfaces,piece.Points,piece.Normals,piece.Uv);
            foreach(var shore in NeedleSound.Map.Land)Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
            foreach(var stack in NeedleSound.Map.Stacks)Wall(NeedleArt.Rim(stack),6);
        }
    }
}
