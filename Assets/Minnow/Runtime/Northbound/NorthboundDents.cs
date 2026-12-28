using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;
using V4=System.Numerics.Vector4;

namespace Minnow
{
    // Swaps dented copies in for the hull meshes of the Northbound, and of the Blue Heron. The saved meshes are never changed.
    // The bending runs beside the game and takes some tenths of a second, so a dent appears a moment after the hit.
    public sealed class NorthboundDents
    {
        public const string ScarName="Hull scar";       // Child of the ship prefab that carries the scar material.
        const int Wide=512,High=256;                    // Dots in a scar picture.
        const float Near=7;                             // Metres around a hit in which a mesh may change.
        static readonly string[] soft={"Hull - ","Main deck","Rail","Forecastle","Deck","Lower passage"}; // Starts of the names of meshes of the Northbound's plain model that bend.
        public static readonly string[] Detailed={"NorthboundHull","NorthboundHullSigns","NorthboundForedeck","NorthboundDeck","NorthboundRails","NorthboundStairs"}; // Detailed models that bend, see NorthboundFit. AstraModels keeps their meshes readable.
        public static readonly string[] Heron={"HeronHull","HeronHullSigns","HeronHold","HeronRails"}; // The same for the Blue Heron, see HeronFit. The plain shapes of her bundle don't bend.

        // One mesh as plain lists, so that another thread can work on it.
        sealed class Raw
        {
            public int Part;                            // Place in parts.
            public bool Simple;                         // The light version of a detailed model, which also casts its shadow.
            public Vector3[] Points,Normals;            // Model metres.
            public Vector4[] Tangents;
            public Vector2[] Uv;
            public int[][] Corners;                     // Triangles of each material.
        }
        sealed class Result
        {
            public readonly List<Raw> Skins=new List<Raw>(),Scars=new List<Raw>();          // Bent meshes, and scraped paint of each hit.
            public readonly List<byte[]> Colours=new List<byte[]>(),Masks=new List<byte[]>(); // Pictures for that paint, four bytes a dot.
        }

        readonly Transform model;                       // Parent of the ship's parts.
        readonly string[] detailed;                     // Which of the two lists of detailed models is hers.
        readonly float mid;                             // From the model's own origin forward to the deck's, metres.
        readonly MeshFilter[][] parts;                  // Objects that can bend, those with the same mesh together.
        readonly Mesh[] whole;                          // Their undamaged meshes.
        readonly Material scar;                         // Null when the prefab is older than the dents.
        readonly List<Object> made=new List<Object>();  // Meshes, pictures, materials and objects of the dents on screen.
        HullHit[] shown=Array.Empty<HullHit>();         // Hits that should be on screen.
        HullHit[] worked;                               // Hits of the newest job. The same array as shown when it is still wanted.
        Task<Result> job;                               // Work in progress. Null when idle.

        // model: parent of the ship prefab's copy, in model metres.
        public NorthboundDents(Transform model):this(model,ScarOf(model),Detailed,NorthboundHull.Mid){}
        // model: the ship's parts, in model metres. scar: paint scraped off, from ScarOf. detailed: names of her models that bend. mid: see above.
        public NorthboundDents(Transform model,Material scar,string[] detailed,float mid)
        {
            this.model=model;this.scar=scar;this.detailed=detailed;this.mid=mid;
            var all=model.GetComponentsInChildren<MeshFilter>(true);
            // A light version hangs under its detailed model. Parts of the plain model that a detailed one replaces are switched off.
            bool Bends(MeshFilter f)=>detailed==Detailed && f.gameObject.activeSelf && Array.Exists(soft,s=>f.name.StartsWith(s)) ||
                Array.IndexOf(detailed,f.name)>=0 || Array.IndexOf(detailed,f.transform.parent.name)>=0;
            parts=all.Where(f=>f.sharedMesh && f.sharedMesh.isReadable && Bends(f)).GroupBy(f=>f.sharedMesh).Select(g=>g.ToArray()).ToArray();
            whole=Array.ConvertAll(parts,g=>g[0].sharedMesh);
        }
        // The material for scraped paint. ship: the Northbound's prefab or a copy of it, the only one that carries it. Null when it is older than the dents.
        public static Material ScarOf(Transform ship)
        {
            var holder=ship?ship.GetComponentsInChildren<MeshRenderer>(true).FirstOrDefault(r=>r.name==ScarName):null;
            if(!holder)Debug.LogWarning("The Northbound's model is too old to show hull damage. Generate her walkable ship again.");
            return holder?holder.sharedMaterial:null;
        }
        // Every frame. blows: what to show, or null for an undamaged ship.
        public void Show(HullBlows blows)
        {
            if(!scar)return;
            int count=blows?.Hits.Count??0;             // Hits wanted.
            bool same=count==shown.Length;
            for(int i=0;i<count && same;i++)
            {
                HullHit a=blows.Hits[i],b=shown[i];
                same=a.Point==b.Point && a.Push==b.Push && a.Energy==b.Energy && a.Groove==b.Groove;
            }
            if(!same)shown=count==0?Array.Empty<HullHit>():blows.Hits.ToArray();
            if(!same && count==0)Restore();             // Whole again at once, even while a job runs.
            if(job!=null)
            {
                if(!job.IsCompleted)return;
                var done=job;job=null;
                if(done.IsFaulted)Debug.LogException(done.Exception); // Her look stays as it is until the next hit.
                else if(worked==shown){Restore();Place(done.Result);} // Otherwise nobody wants it any more.
            }
            if(count==0 || worked==shown)return;
            worked=shown;
            var raws=new List<Raw>();                   // Undamaged meshes near any hit.
            for(int i=0;i<parts.Length;i++)
            {
                var box=whole[i].bounds;
                if(!shown.Any(h=>box.SqrDistance(h.Point.U()+Vector3.forward*mid)<Near*Near))continue;
                var m=whole[i];
                raws.Add(new Raw{Part=i,Simple=Array.IndexOf(detailed,parts[i][0].transform.parent.name)>=0,Points=m.vertices,Normals=m.normals,Tangents=m.tangents,Uv=m.uv,
                    Corners=Enumerable.Range(0,m.subMeshCount).Select(k=>m.GetTriangles(k)).ToArray()});
            }
            var hits=shown;                             // The work keeps its own list.
            float zero=mid;                             // So does this.
            job=Task.Run(()=>Bend(raws,hits,zero));
        }

        // Runs beside the game. Nothing here may touch a Unity object.
        static Result Bend(List<Raw> raws,HullHit[] hits,float mid)
        {
            var skins=raws.ConvertAll(r=>
            {
                var s=new HullSkin{Parts=Array.ConvertAll(r.Corners,c=>new List<int>(c))};
                foreach(var p in r.Points)s.Points.Add(new V(p.x,p.y,p.z-mid)); // Model to deck metres.
                foreach(var n in r.Normals)s.Normals.Add(new V(n.x,n.y,n.z));
                foreach(var t in r.Tangents)s.Tangents.Add(new V4(t.x,t.y,t.z,t.w));
                foreach(var u in r.Uv)s.Uv.Add(new V2(u.x,u.y));
                return s;
            });
            var dents=HullDent.Bend(hits,skins);
            var made=new Result();
            for(int i=0;i<skins.Count;i++)made.Skins.Add(Pack(skins[i],raws[i].Part,mid));
            var near=skins.Where((s,i)=>!raws[i].Simple).ToList(); // Paint is scraped off the detailed plates alone, or it would show twice.
            var scars=new Raw[dents.Count];             // Scraped paint of each dent, and its two pictures.
            byte[][] colours=new byte[dents.Count][],masks=new byte[dents.Count][];
            Parallel.For(0,dents.Count,HullDent.Cores,i=>
            {
                scars[i]=Pack(dents[i].Scar(near),-1,mid);
                colours[i]=dents[i].Picture(Wide,High,out masks[i]);
            });
            made.Scars.AddRange(scars);made.Colours.AddRange(colours);made.Masks.AddRange(masks);
            return made;
        }
        static Raw Pack(HullSkin s,int part,float mid)=>new Raw{Part=part,
            Points=s.Points.ConvertAll(p=>new Vector3(p.X,p.Y,p.Z+mid)).ToArray(),
            Normals=s.Normals.ConvertAll(n=>new Vector3(n.X,n.Y,n.Z)).ToArray(),
            Tangents=s.Tangents.ConvertAll(t=>new Vector4(t.X,t.Y,t.Z,t.W)).ToArray(),
            Uv=s.Uv.ConvertAll(u=>new Vector2(u.X,u.Y)).ToArray(),
            Corners=Array.ConvertAll(s.Parts,c=>c.ToArray())};

        Mesh Build(Raw r,string name)
        {
            var mesh=new Mesh{name=name,indexFormat=IndexFormat.UInt32};
            mesh.SetVertices(r.Points);mesh.SetNormals(r.Normals);mesh.SetUVs(0,r.Uv);
            if(r.Tangents.Length==r.Points.Length)mesh.SetTangents(r.Tangents);
            mesh.subMeshCount=r.Corners.Length;
            for(int k=0;k<r.Corners.Length;k++)mesh.SetTriangles(r.Corners[k],k);
            mesh.RecalculateBounds();mesh.UploadMeshData(true); // Drop the copy in main memory.
            made.Add(mesh);
            return mesh;
        }
        Texture2D Picture(byte[] dots,bool linear)
        {
            var t=new Texture2D(Wide,High,TextureFormat.RGBA32,true,linear){wrapMode=TextureWrapMode.Clamp,anisoLevel=4};
            t.SetPixelData(dots,0);t.Apply(true,true);
            made.Add(t);
            return t;
        }
        void Place(Result r)
        {
            foreach(var skin in r.Skins)
            {
                var bent=Build(skin,whole[skin.Part].name+" dented");
                foreach(var f in parts[skin.Part])f.sharedMesh=bent;
            }
            for(int i=0;i<r.Scars.Count;i++)
            {
                var paint=new Material(scar);made.Add(paint);
                paint.SetTexture("_BaseColorMap",Picture(r.Colours[i],false));
                paint.SetTexture("_MaskMap",Picture(r.Masks[i],true));
                var go=new GameObject("Hull scar "+(i+1));made.Add(go);
                go.transform.SetParent(model,false);
                go.AddComponent<MeshFilter>().sharedMesh=Build(r.Scars[i],go.name);
                var draw=go.AddComponent<MeshRenderer>();
                draw.sharedMaterial=paint;draw.shadowCastingMode=ShadowCastingMode.Off;
            }
        }
        void Restore()
        {
            for(int i=0;i<parts.Length;i++)foreach(var f in parts[i])if(f)f.sharedMesh=whole[i];
            foreach(var thing in made)Object.Destroy(thing);
            made.Clear();
        }
        public void Dispose()
        {
            Restore();
            // Nobody waits for a job that still runs, but its failure must reach the log.
            job?.ContinueWith(t=>Debug.LogException(t.Exception),TaskContinuationOptions.OnlyOnFaulted);
            job=null;
        }
    }
}
