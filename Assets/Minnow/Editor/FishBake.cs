using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    /// <summary>
    /// Makes still and swimming fish from the painted species in Marine/Art. A file there has the nose at x = 0 and the tail at x = 1,
    /// its back toward +y and its sides along z.
    /// The rod's other species, from Haddock on, come from Tools/Fish. Both pollock, the sockeye and the bluefin are Astra models, brought into the same place and size, so that everything else treats it the same.
    /// </summary>
    static class FishBake
    {
        const string Art="Assets/Minnow/Marine/Art/";
        const string Dir=TrialBuilder.Dir;              // Generated meshes and materials, not in git.
        const float Length=.42f;                        // Metres of a swimming one, the same as LiveMackerel, so its tail bends in the same places. FishView.PollockSize makes it bigger.
        const float Lying=.48f,Flat=.036f;              // Metres: length of a dead one, and how far its fins underneath reach before the deck folds them.

        // Files that an Astra model takes the place of, and its name and length in metres. The nose is at the origin and toward +Z. Those meshes must stay readable.
        static readonly Dictionary<string,(string Name,float Long)> Astra=new Dictionary<string,(string,float)>
            {{"AtlanticPollock",("Pollock",.6f)},{"AtlanticPollockShoal",("PollockFar",.6f)},{"AlaskaPollock",("AlaskaPollock",.6f)},{"AlaskaPollockShoal",("AlaskaPollockFar",.6f)},
            {"Sockeye",("Sockeye",.6f)},{"SockeyeShoal",("SockeyeFar",.6f)},{"Bluefin",("Bluefin",1.9f)},{"BluefinShoal",("BluefinFar",1.9f)},
            {"Skipjack",("Bluefin",1.9f)},{"SkipjackShoal",("BluefinFar",1.9f)}}; // A small tuna of the same shape, with a skin of its own. See Tools/Warm/skipjack.py.

        // The points of one file as they are in it.
        // points, normals, uv: place, direction and position on the painted skin of each point. triangles: three of them for each face.
        internal static void Read(string file,out Vector3[] points,out Vector3[] normals,out Vector2[] uv,out int[] triangles)
        {
            if(Astra.TryGetValue(file,out var model))
            {
                var mesh=AstraModels.Prefab(model.Name).GetComponentInChildren<MeshFilter>().sharedMesh;
                points=Array.ConvertAll(mesh.vertices,p=>new Vector3(-p.z,p.y,p.x)/model.Long);
                normals=Array.ConvertAll(mesh.normals,n=>new Vector3(-n.z,n.y,n.x));
                uv=mesh.uv;triangles=mesh.triangles;
                return;
            }
            var raw=AssetDatabase.LoadAssetAtPath<TextAsset>(Art+file+".bytes");
            if(!raw)throw new InvalidOperationException("Missing fish "+file);
            using var r=new BinaryReader(new MemoryStream(raw.bytes));
            Vector3 Point()=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            int count=r.ReadInt32(),faces=r.ReadInt32(); // Number of points and triangles.
            for(int i=0;i<14;i++)Point();               // Skeleton joints, unused here.
            points=new Vector3[count];normals=new Vector3[count];uv=new Vector2[count];
            for(int i=0;i<count;i++)
            {
                points[i]=Point();normals[i]=Point();uv[i]=new Vector2(r.ReadSingle(),r.ReadSingle());
                r.ReadSingle();                         // Joint number, unused here.
            }
            triangles=new int[faces*3];
            for(int i=0;i<faces;i++)
            {
                for(int j=0;j<3;j++)triangles[i*3+j]=r.ReadInt32();
                r.ReadInt32();                          // Surface type, unused because one material covers the fish.
            }
        }

        // Saves a mesh under its name, over the one of an earlier build.
        internal static Mesh Save(string path,Vector3[] points,Vector3[] normals,Vector2[] uv,int[] triangles)
        {
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if(!mesh)
            {
                mesh=new Mesh();
                AssetDatabase.CreateAsset(mesh,path);
            }
            mesh.Clear();
            mesh.vertices=points;mesh.normals=normals;mesh.uv=uv;mesh.triangles=triangles;
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            return mesh;
        }

        // The skin of a species as a saved material. light: for its simple shape, which has the same skin when it is painted.
        internal static Material Skin(string species,bool light=false)
        {
            string file=species+(light?"Shoal":"");
            if(Astra.TryGetValue(file,out var model))
            {
                var bought=AstraModels.Prefab(model.Name).GetComponentInChildren<Renderer>().sharedMaterial;
                var own=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+file+".png"); // A skin painted over that of the Astra model whose shape it has.
                if(!own)return bought;
                var copy=AssetDatabase.LoadAssetAtPath<Material>(Dir+"/"+file+".mat");
                if(!copy)
                {
                    copy=new Material(bought);
                    AssetDatabase.CreateAsset(copy,Dir+"/"+file+".mat");
                }
                copy.CopyPropertiesFromMaterial(bought);copy.SetTexture("_BaseColorMap",own);
                HDMaterial.ValidateMaterial(copy);
                EditorUtility.SetDirty(copy);
                return copy;
            }
            string path=Dir+"/"+species+".mat";
            var paint=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!paint)
            {
                paint=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(paint,path);
            }
            var skin=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+species+".png");
            if(!skin)throw new InvalidOperationException("Missing fish skin "+species);
            paint.SetTexture("_BaseColorMap",skin);
            var bumps=AssetDatabase.LoadAssetAtPath<Texture2D>(Art+species+"-Normal.png"); // Scales, gill covers and fin rays, for the species that have them.
            if(bumps)paint.SetTexture("_NormalMap",bumps);
            paint.SetFloat("_Smoothness",.6f);          // Wet skin.
            paint.SetFloat("_DoubleSidedEnable",1);     // Fins are single sheets seen from both sides.
            HDMaterial.ValidateMaterial(paint);
            EditorUtility.SetDirty(paint);
            return paint;
        }

        // What a fish wears now, so that it can change back. fish, rear, fork: from TackleBake.Fish.
        public static FishView.Skin Worn(Transform fish,Transform rear,Transform fork)
        {
            var body=FishView.Trunk(fish,rear);
            return new FishView.Skin{body=body.sharedMesh,stalk=rear.GetComponent<MeshFilter>().sharedMesh,
                fin=fork.GetComponent<MeshFilter>().sharedMesh,paint=body.GetComponent<Renderer>().sharedMaterial};
        }
        // A species cut into the three parts of a live mackerel, to be worn by one. light: the simple shape, for schools under water.
        // fish, rear, fork: a mackerel at rest, whose joints the cuts follow.
        public static FishView.Skin Live(string species,bool light,Transform fish,Transform rear,Transform fork)
        {
            Read(species+(light?"Shoal":""),out var points,out var normals,out var uv,out var triangles);
            for(int i=0;i<points.Length;i++)            // Nose at the origin and toward +Z, as LiveMackerel.
            {
                points[i]=new Vector3(points[i].z,points[i].y,-points[i].x)*Length;
                normals[i]=new Vector3(normals[i].z,normals[i].y,-normals[i].x);
            }
            var places=Array.ConvertAll(points,p=>p.N());var directions=Array.ConvertAll(normals,n=>n.N());
            var spots=Array.ConvertAll(uv,p=>new System.Numerics.Vector2(p.x,p.y)); // The same three for FishCut.
            // The part of the fish from one distance behind its nose to another, metres. part: what wears it, whose own axes it gets.
            Mesh Cut(string name,Transform part,float from,float to)
            {
                var cut=FishCut.Part(places,directions,spots,triangles,from,to,light?2:4);
                return Save(Dir+"/"+species+(light?"-light-":"-live-")+name+".asset",
                    Array.ConvertAll(cut.Points,p=>part.InverseTransformPoint(fish.TransformPoint(p.U()))),
                    Array.ConvertAll(cut.Normals,n=>part.InverseTransformDirection(fish.TransformDirection(n.U()))),
                    Array.ConvertAll(cut.Uv,p=>new Vector2(p.X,p.Y)),cut.Triangles);
            }
            return new FishView.Skin{body=Cut("body",FishView.Trunk(fish,rear).transform,-1,RodMotion.TailJoint),
                stalk=Cut("stalk",rear,RodMotion.TailJoint,RodMotion.FinJoint),fin=Cut("fin",fork,RodMotion.FinJoint,1),paint=Skin(species,light)};
        }

        // A dead one on its side, its middle at the origin and its nose toward +Z. name: what ShipView.AddGear finds it by. size: against the usual length.
        // folded: the deck presses its lower fins flat. Not for one that also hangs and swims.
        public static void Still(string name,string species,Transform parent,float size=1,bool folded=true)
        {
            var root=new GameObject(name).transform;
            root.SetParent(parent,false);
            root.localScale=Vector3.one*size;
            Renderer Shape(bool light)                  // light: the simple one.
            {
                string file=species+(light?"Shoal":"");
                Read(file,out var points,out var normals,out var uv,out var triangles);
                for(int i=0;i<points.Length;i++)
                {
                    points[i]=new Vector3(-points[i].y,folded?Mathf.Max(points[i].z,-Flat/Lying):points[i].z,.5f-points[i].x)*Lying;
                    normals[i]=new Vector3(-normals[i].y,normals[i].z,-normals[i].x);
                }
                var part=new GameObject(file);
                part.transform.SetParent(root,false);
                part.AddComponent<MeshFilter>().sharedMesh=Save(Dir+"/"+file+"-still.asset",points,normals,uv,triangles);
                var look=part.AddComponent<MeshRenderer>();
                look.sharedMaterial=Skin(species,light);
                return look;
            }
            var levels=root.gameObject.AddComponent<LODGroup>();
            // Share of the screen's height. The simple one takes over about 1.4 m away, because a bag spills up to 96 fish, and is never hidden.
            levels.SetLODs(new[]{new LOD(.3f,new[]{Shape(false)}),new LOD(0,new[]{Shape(true)})});
            levels.RecalculateBounds();
        }
    }
}
