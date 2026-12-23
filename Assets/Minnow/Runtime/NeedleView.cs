using UnityEngine;

namespace Minnow
{
    // Needle Sound's coast in the main game: NeedleArt's pieces as meshes, and walls that stop hulls and swimmers.
    public sealed class NeedleView : CoastView
    {
        // surfaces: one material for each of NeedleArt.Surfaces, in that order. Null in scenes generated before there were any.
        public static NeedleView Visit(Material[] surfaces)
        {
            var view=new GameObject("Needle Sound").AddComponent<NeedleView>();
            view.Build(surfaces);
            return view;
        }
        void Build(Material[] surfaces)
        {
            Paint(NeedleArt.Lamp);
            foreach(var piece in new NeedleArt().Pieces)
                Part(piece.Surface,System.Array.IndexOf(NeedleArt.Surfaces,piece.Surface),surfaces,piece.Points,piece.Normals,piece.Uv);
            foreach(var shore in NeedleSound.Map.Land)Wall(shore,shore==NeedleSound.Pier?.55f:2.6f);
            foreach(var stack in NeedleSound.Map.Stacks)Wall(NeedleArt.Rim(stack),6);
        }
    }
}
