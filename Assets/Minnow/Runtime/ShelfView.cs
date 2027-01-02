using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The White Shelf's coast in the main game: WhiteShelfArt's pieces as meshes, walls that stop hulls and swimmers, and the floodlights.
    public sealed class ShelfView : CoastView
    {
        const float Grain=2.6f; // Width of one repeat of the fine rock grain on the scans, metres.
        // surfaces: one material for each of WhiteShelfArt.Surfaces, in that order, then the scanned rock's. scans: Art/WhiteShelf/Scans.bytes.
        // Both are null in scenes generated before there were any. Without scans the rock is plain.
        public static ShelfView Visit(Material[] surfaces,TextAsset scans)
        {
            Prepare(scans);var task=drawing;drawing=null;var art=task.Result; // Waits here if nobody asked early enough. After an error nothing stays behind, and the next visit tries again.
            return Raise<ShelfView>("White Shelf",view=>view.Build(art,surfaces));
        }
        static Task<WhiteShelfArt> drawing; // The scenery being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the scenery out, which takes about two seconds, so a crew likely to come here does not wait for it. Safe to call again.
        // scans: as in Visit.
        public static void Prepare(TextAsset scans)
        {
            if(drawing!=null)return;
            byte[] raw=scans?scans.bytes:null; // Unity's own objects can only be read on this thread.
            drawing=Task.Run(()=>
            {
                float[] shapes=raw==null?null:new float[raw.Length/4]; // The scans as numbers.
                if(raw!=null)System.Buffer.BlockCopy(raw,0,shapes,0,shapes.Length*4);
                return new WhiteShelfArt(shapes);
            });
        }
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        void Build(WhiteShelfArt art,Material[] surfaces)
        {
            Paint(WhiteShelfArt.Lamp);
            foreach(var piece in art.Pieces)
            {
                bool scan=piece.Surface==WhiteShelfArt.Scan;
                var mesh=Part(piece.Surface,scan?WhiteShelfArt.Surfaces.Length:System.Array.IndexOf(WhiteShelfArt.Surfaces,piece.Surface),
                    surfaces,piece.Points,piece.Normals,piece.Uv);
                if(scan)Dress(mesh,piece);
            }
            var map=WhiteShelf.Map;
            foreach(var shore in map.Land)Wall(shore,shore==map.Land[3]?.55f:2.6f); // 3 is the pier, whose deck is just under its wall.
            foreach(var stack in map.Stacks)
            {
                var rim=new V[24]; // The round waterline that the rules know.
                for(int i=0;i<rim.Length;i++)rim[i]=stack.Point+Soundings.Unit(i*360f/rim.Length)*stack.Radius;
                Wall(rim,6);
            }
            for(int i=0;i<art.LampPoints.Length;i+=4)Flood(art.LampPoints[i],art.LampPoints[i+3]);
        }
        // What ShelfSurfaceBake's rock material reads besides the usual lists: snow in the red of each corner's color, and a second set of
        // texture coordinates for the grain, laid on from the side that each triangle faces.
        static void Dress(Mesh mesh,WhiteShelfArt.Piece piece)
        {
            var snow=new Color[piece.Points.Count];var grain=new Vector2[snow.Length];
            for(int i=0;i<snow.Length;i+=3)
            {
                V a=piece.Points[i],face=V.Abs(V.Cross(piece.Points[i+1]-a,piece.Points[i+2]-a)); // First corner, and how much the triangle faces each axis.
                for(int k=i;k<i+3;k++)
                {
                    V p=piece.Points[k]/Grain; // Corner, repeats.
                    grain[k]=face.Y>Mathf.Max(face.X,face.Z)?new Vector2(p.X,p.Z):face.X>face.Z?new Vector2(p.Z,p.Y):new Vector2(p.X,p.Y);
                    snow[k]=new Color(piece.Cover[k],0,0,1);
                }
            }
            mesh.colors=snow;mesh.uv2=grain;
        }
        // One light for the four lamps of a mast, without shadows. left, right: its outer lamps, world metres.
        void Flood(V left,V right)
        {
            V ahead=V.Normalize(V.Cross(right-left,V.UnitY)); // Level direction that the lamps look in.
            var go=new GameObject("Floodlight");go.transform.SetParent(transform,false);
            go.transform.position=((left+right)/2+ahead*.4f).U(); // Just in front of the glass.
            go.transform.rotation=Quaternion.LookRotation((ahead-V.UnitY*1.2f).U()); // Far lower than the lamps, so that the light falls on the yard and not the sea.
            var beam=go.AddComponent<Light>();
            beam.type=LightType.Spot;
            var more=go.GetComponent<HDAdditionalLightData>(); // HDRP's part of the light.
            if(!more)more=go.AddComponent<HDAdditionalLightData>();
            more.innerSpotPercent=50; // Full strength over the middle half of the cone. HDRP starts at 0, which leaves most of the yard dim.
            beam.lightUnit=LightUnit.Candela;beam.intensity=6000000; // About 6,000 lux on the yard. Far over a real lamp. The game never gets darker than a storm's daylight, where real floodlights would not show.
            beam.spotAngle=115;beam.range=80;
            ColorUtility.TryParseHtmlString("#"+WhiteShelfArt.Lamp,out Color warm);beam.color=warm;
            beam.shadows=LightShadows.None;
            go.AddComponent<LampGlow>(); // Its beam in the haze, on High graphics only.
        }
    }
}
