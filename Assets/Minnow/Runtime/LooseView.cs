using System;
using System.Collections.Generic;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Draws the things of LooseProps on one boat. Presentation only: no colliders.
    sealed class LooseView
    {
        const float Smallest=.012f;       // Share of the screen's height under which a thing is not drawn. A mug goes at about 6 m. Trial.
        const int Pieces=6;               // Shards of one mug or plate.
        const float Life=1.3f;            // How long a shard is seen, seconds. It shrinks to nothing in the last part. Trial.
        public LooseProps Props=>props;
        readonly LooseProps props;        // Where they are.
        readonly bool[][] down;           // Which of them reached the floor, as last drawn.
        // One shard. Shape: its object. Speed: metres a second, deck axes. Floor: height at which it stops. Age: seconds.
        struct Shard{public Transform Shape;public Vector3 Speed;public float Floor,Age;}
        readonly List<Shard> shards=new List<Shard>();
        readonly Dictionary<string,Mesh[]> broken=new Dictionary<string,Mesh[]>(); // Meshes of the shards, by the name of the part. Made at its first fall.
        readonly Transform[][] shapes;    // Their objects, by room and then in the order of Room.Props.
        readonly GameObject[][] coffee;   // What is in each mug, or null. Hidden once the mug has fallen over.
        bool tidy;                        // Everything is in its place, and drawn there.

        // gear: the hidden LooseGear model with their meshes, or null on Tin Minnow, whose own objects move. deck: what they are drawn on, in deck metres.
        public LooseView(LooseProps props,Transform gear,Transform deck)
        {
            this.props=props;
            shapes=Array.ConvertAll(props.Rooms,room=>new Transform[room.Props.Length]);
            down=Array.ConvertAll(props.Rooms,room=>new bool[room.Props.Length]);
            coffee=Array.ConvertAll(props.Rooms,room=>new GameObject[room.Props.Length]);
            for(int r=0;r<shapes.Length;r++)
                for(int i=0;i<shapes[r].Length;i++)
                {
                    string part=props.Rooms[r].Props[i].Kind.Part;
                    bool mug=part.Contains("ug"); // "MugRed" or "Coffee mug".
                    if(!gear)
                    {
                        shapes[r][i]=deck.Find(part);
                        if(!mug)continue;
                        var drink=deck.Find("Coffee");
                        drink.SetParent(shapes[r][i],true);
                        coffee[r][i]=drink.gameObject;
                        continue;
                    }
                    var shape=shapes[r][i]=Copy(gear,part,deck,true);
                    if(mug)coffee[r][i]=Copy(gear,"Coffee",shape,false).gameObject;
                    var levels=shape.gameObject.AddComponent<LODGroup>(); // Only leaves them out from far away, so that nobody on deck pays for them.
                    levels.SetLODs(new[]{new LOD(Smallest,shape.GetComponentsInChildren<Renderer>())});
                    levels.RecalculateBounds();
                }
            Draw(null);tidy=true;
        }
        // A new object with the mesh of one part. gear: the model. part: its name there; the logbook is the model itself. shadow: whether it casts one.
        static Transform Copy(Transform gear,string part,Transform parent,bool shadow)
        {
            var source=part==gear.name?gear:gear.Find(part);
            var copy=new GameObject(part){layer=source.gameObject.layer};
            copy.transform.SetParent(parent,false);
            copy.AddComponent<MeshFilter>().sharedMesh=source.GetComponent<MeshFilter>().sharedMesh;
            var look=copy.AddComponent<MeshRenderer>();
            look.sharedMaterial=source.GetComponent<MeshRenderer>().sharedMaterial;
            bool thin=part=="Fork" || part=="Knife" || part=="Pencil"; // Their shadows are too thin to see.
            if(thin || !shadow)look.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            return copy.transform;
        }
        // Puts everything back in its place.
        public void Tidy()
        {
            if(tidy)return;
            foreach(var s in shards)UnityEngine.Object.Destroy(s.Shape.gameObject);
            shards.Clear();
            props.Tidy();Draw(null);tidy=true;
        }
        // Guest. data: from LooseProps.Write.
        public void Read(byte[] data)
        {
            if(!props.Read(data))return;
            if(props.Quiet)Draw(null);                             // At once, because the next update may come before the next frame, and is news.
            tidy=false;
        }
        // Frees the meshes of the shards. The view is not used after this.
        public void Dispose(){foreach(var parts in broken.Values)foreach(var part in parts)UnityEngine.Object.Destroy(part);}
        // hull: the boat as drawn, with her speeds. dt: seconds since the last frame. host, landed: see ShipView.ShowLoose.
        public void Step(Frame hull,float dt,bool host,Action<V,bool> landed)
        {
            Fly(dt);
            if(!(host?props.Step(hull,dt):props.Glide(dt)))return;
            Draw(landed);tidy=false;
        }
        // Moves the shards. dt: seconds since the last frame.
        void Fly(float dt)
        {
            for(int k=shards.Count-1;k>=0;k--)
            {
                var s=shards[k];s.Age+=dt;
                if(s.Age>Life){UnityEngine.Object.Destroy(s.Shape.gameObject);shards.RemoveAt(k);continue;}
                s.Speed.y-=9.81f*dt;
                Vector3 at=s.Shape.localPosition+s.Speed*dt;
                if(at.y<s.Floor){at.y=s.Floor;s.Speed=new Vector3(s.Speed.x*.5f,-s.Speed.y*.25f,s.Speed.z*.5f);}
                s.Shape.localPosition=at;
                s.Shape.Rotate(new Vector3(s.Speed.z,0,-s.Speed.x)*(500*dt),Space.Self); // It tumbles the way it goes, and stops with it.
                s.Shape.localScale=Vector3.one*Mathf.Clamp01((Life-s.Age)/.4f);
                shards[k]=s;
            }
        }
        // whole: the object of a mug or plate that breaks. floor: height of the floor under it, deck metres.
        void Break(Transform whole,float floor)
        {
            var look=whole.GetComponent<MeshRenderer>();
            var mesh=whole.GetComponent<MeshFilter>().sharedMesh;
            if(!broken.TryGetValue(whole.name,out var parts))broken[whole.name]=parts=mesh.isReadable?Split(mesh):new Mesh[0]; // Without its points it is only gone.
            for(int k=0;k<parts.Length;k++)
            {
                var piece=new GameObject("Shard"){layer=whole.gameObject.layer}.transform;
                piece.SetParent(whole.parent,false);
                piece.SetLocalPositionAndRotation(whole.localPosition+whole.localRotation*Middle(k,mesh.bounds),whole.localRotation);
                piece.gameObject.AddComponent<MeshFilter>().sharedMesh=parts[k];
                var skin=piece.gameObject.AddComponent<MeshRenderer>();
                skin.sharedMaterials=look.sharedMaterials;skin.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                float way=(k+.5f)*Mathf.PI*2/Pieces;               // Each flies off to its own side.
                shards.Add(new Shard{Shape=piece,Floor=floor+.004f,Speed=new Vector3(Mathf.Cos(way),1.1f+.25f*(k%3),Mathf.Sin(way))*(.8f+.15f*(k%2))});
            }
        }
        // Middle of shard k in the mesh of the whole thing, whose bounds are box.
        static Vector3 Middle(int k,Bounds box)
        {
            float way=(k+.5f)*Mathf.PI*2/Pieces;
            return box.center+Vector3.Scale(new Vector3(Mathf.Cos(way),0,Mathf.Sin(way)),box.extents)*.6f;
        }
        // Cuts a mesh into wedges round its middle, like a cake, with its own points, so that each keeps its colour. Mesh by shard.
        static Mesh[] Split(Mesh whole)
        {
            var points=whole.vertices;var normals=whole.normals;var tangents=whole.tangents;var uv=whole.uv;
            var middle=whole.bounds.center;
            var made=new Mesh[Pieces];
            for(int k=0;k<Pieces;k++)
            {
                var from=Middle(k,whole.bounds);
                var mesh=made[k]=new Mesh{name="Shard",subMeshCount=whole.subMeshCount};
                var use=new List<int>();                            // Points of the whole that this shard uses, in its own order.
                var lists=new List<int>[whole.subMeshCount];        // Its triangles for each material.
                for(int sub=0;sub<lists.Length;sub++)
                {
                    var all=whole.GetTriangles(sub);lists[sub]=new List<int>();
                    for(int t=0;t<all.Length;t+=3)
                    {
                        var c=(points[all[t]]+points[all[t+1]]+points[all[t+2]])/3-middle; // Its middle decides which shard it goes with.
                        if((int)(Mathf.Repeat(Mathf.Atan2(c.z,c.x)/(Mathf.PI*2),1)*Pieces)%Pieces!=k)continue;
                        for(int j=0;j<3;j++){lists[sub].Add(use.Count);use.Add(all[t+j]);}
                    }
                }
                mesh.SetVertices(use.ConvertAll(n=>points[n]-from));
                if(normals.Length>0)mesh.SetNormals(use.ConvertAll(n=>normals[n]));
                if(tangents.Length>0)mesh.SetTangents(use.ConvertAll(n=>tangents[n]));
                if(uv.Length>0)mesh.SetUVs(0,use.ConvertAll(n=>uv[n]));
                for(int sub=0;sub<lists.Length;sub++)mesh.SetTriangles(lists[sub],sub);
                mesh.RecalculateBounds();
            }
            return made;
        }
        // landed: told of each thing that reaches the floor, or null when that is not news.
        void Draw(Action<V,bool> landed)
        {
            for(int r=0;r<shapes.Length;r++)
                for(int i=0;i<shapes[r].Length;i++)
                {
                    ref var p=ref props.Rooms[r].Props[i];
                    shapes[r][i].SetLocalPositionAndRotation(p.Foot.U(),p.Turn.U());
                    bool there=p.Down>0 || p.Gone;
                    if(there && !down[r][i] && landed!=null)
                    {
                        if(p.Gone && p.Kind.Breaks)Break(shapes[r][i],props.Rooms[r].Floor);
                        landed(p.At,p.Kind.Breaks);
                    }
                    down[r][i]=there;
                    if(shapes[r][i].gameObject.activeSelf==p.Gone)shapes[r][i].gameObject.SetActive(!p.Gone);
                    if(coffee[r][i] && coffee[r][i].activeSelf==p.Lean>.3f)coffee[r][i].SetActive(p.Lean<=.3f);
                }
        }
    }
}
