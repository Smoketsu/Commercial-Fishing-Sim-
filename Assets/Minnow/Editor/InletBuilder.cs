using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    internal static class InletBuilder
    {
        const string Folder=TrialBuilder.Dir+"/Inlet";
        const int Tile=32,Size=2048;

        public static InletView Build()
        {
            if(!AssetDatabase.IsValidFolder(Folder))AssetDatabase.CreateFolder(TrialBuilder.Dir,"Inlet");
            var root=new GameObject("Gull Inlet • world").AddComponent<InletView>();
            var art=new InletArt();
            var distant=new InletArt(true);
            var palette=new Dictionary<int,int>();
            var atlas=Paint(art,distant,palette);
            var lit=MaterialFor(atlas,false);
            var glow=MaterialFor(atlas,true);
            root.parts=new InletView.Piece[art.Parts.Count];
            for(int i=0;i<art.Parts.Count;i++)
            {
                var part=art.Parts[i];
                var go=new GameObject(part.Name);
                var t=go.transform;
                t.SetParent(part.Parent<0?root.transform:root.parts[part.Parent].pivot,false);
                t.localPosition=part.Origin.U();
                var item=root.parts[i]=new InletView.Piece{pivot=t,origin=t.localPosition,kind=part.Motion,
                    id=part.Id,parent=part.Parent,range=part.Range,fine=part.Fine};
                if(part.Models.Count>0)
                {
                    var near=new GameObject("Near").transform; // Holds this part's detailed models.
                    near.SetParent(t,false);item.near=near.gameObject;
                    foreach(var model in part.Models)
                        AstraModels.Place(model.Name,near,model.At.U(),model.Yaw).localScale=model.Size.U();
                }
                if(part.Name=="Yard lamps")Lamps(t);
                if(part.Points.Count==0)continue;
                var renderer=go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial=part.Glow?glow:lit;
                if(part.Replaced)item.plain=renderer;
                if(part.Fine || part.Glow || part.Motion>=InletMotion.Back && part.Motion!=InletMotion.Gangway)renderer.shadowCastingMode=ShadowCastingMode.Off;
                item.filter=go.AddComponent<MeshFilter>();
                item.filter.sharedMesh=item.full=Bake(part,"Detail"+i,palette);
                if(i<distant.Parts.Count && distant.Parts[i].Points.Count<part.Points.Count)
                    item.far=Bake(distant.Parts[i],"Far"+i,palette);
            }
            // Keep authority and swimmer clearance independent of the graphics switch.
            for(int i=0;i<InletShore.Land.Length-1;i++)
            {
                var s=InletShore.Land[i];
                var go=new GameObject("Shore "+i);
                go.transform.SetParent(root.transform,false);
                go.transform.position=s.Center.U();
                if(s.Round)
                {
                    var col=go.AddComponent<CapsuleCollider>();
                    col.radius=s.X;col.height=s.X*2+20;
                }
                else
                {
                    var col=go.AddComponent<BoxCollider>();
                    col.center=new Vector3(0,-1.9f,0);
                    col.size=new Vector3(2*s.X,6.2f,2*s.Z);
                }
            }
            // An independent static wall stays active when the scenery renderers are off.
            var mainland=new GameObject("Western mainland");
            mainland.transform.SetParent(root.transform,false);
            mainland.AddComponent<MeshCollider>().sharedMesh=MainlandWall();
            InletFoliageBake.Build(root,art);
            Atmosphere(root);
            root.PrepareSound();
            return root;
        }

        // Warm light under each yard lamp, on in the evening and in storms like the glow. t: the glowing bulbs' part.
        static void Lamps(Transform t)
        {
            foreach(var place in InletArt.YardLamps)
            {
                var lamp=new GameObject("Yard light").AddComponent<Light>();
                if(!lamp.GetComponent<HDAdditionalLightData>())lamp.gameObject.AddComponent<HDAdditionalLightData>(); // HDRP's own light settings.
                lamp.transform.SetParent(t,false);
                lamp.transform.localPosition=place.U()+Vector3.down*.1f;
                lamp.transform.localRotation=Quaternion.LookRotation(new Vector3(.25f,-1,0)); // Down, and a little toward the water.
                lamp.type=LightType.Spot;lamp.spotAngle=140;lamp.innerSpotAngle=70;
                lamp.lightUnit=LightUnit.Candela;lamp.intensity=9000;lamp.range=9;    // Matches the boats' deck lights under the fixed exposure.
                lamp.color=new Color(1,.76f,.46f);
                lamp.shadows=LightShadows.None;
            }
        }
        static void Atmosphere(InletView owner)
        {
            var air=owner.gameObject.AddComponent<InletAtmosphere>();
            air.owner=owner;
            air.shader=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/InletAir.shader");
            if(!air.shader)throw new System.InvalidOperationException("Missing InletAir shader");
            var cube=GameObject.CreatePrimitive(PrimitiveType.Cube);
            air.boundsMesh=cube.GetComponent<MeshFilter>().sharedMesh;
            Object.DestroyImmediate(cube);
            const string path=Folder+"/AirDensity.asset";
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            bool fresh=!texture;
            if(fresh)texture=new Texture2D(InletAir.Size,InletAir.Size,TextureFormat.R8,true,true){
                name="Cove and cloud density",wrapMode=TextureWrapMode.Repeat,filterMode=FilterMode.Trilinear};
            texture.SetPixelData(InletAir.Density(),0);
            texture.Apply(true,false);
            if(fresh)AssetDatabase.CreateAsset(texture,path);else EditorUtility.SetDirty(texture);
            air.density=texture;
        }

        static Mesh MainlandWall()
        {
            const string path=Folder+"/WesternShore.asset";
            var wall=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            bool fresh=!wall;
            if(fresh)wall=new Mesh{name="Western shore • wet edge"};else wall.Clear();
            int count=InletMainland.Count+2;
            var vertices=new Vector3[count*2];
            var triangles=new int[count*6];
            for(int i=0;i<count;i++)
            {
                int a=i*2,b=(a+2)%vertices.Length,k=i*6;
                var p=InletMainland.Rim(i).U();
                vertices[a]=p-Vector3.up*9;
                vertices[a+1]=p+Vector3.up*6;
                // Outward winding. The other side is dry ground.
                triangles[k]=a;triangles[k+1]=a+1;triangles[k+2]=b+1;
                triangles[k+3]=a;triangles[k+4]=b+1;triangles[k+5]=b;
            }
            wall.vertices=vertices;wall.triangles=triangles;wall.RecalculateBounds();
            if(fresh)AssetDatabase.CreateAsset(wall,path);else EditorUtility.SetDirty(wall);
            return wall;
        }

        static Texture2D Paint(InletArt art,InletArt far,Dictionary<int,int> palette)
        {
            string path=Folder+"/Salt.asset";
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            bool fresh=!texture;
            if(fresh)texture=new Texture2D(Size,Size,TextureFormat.RGBA32,4,false){name="Salt",wrapMode=TextureWrapMode.Clamp};
            var pixels=new Color32[Size*Size];
            var rng=new System.Random(927);
            foreach(var source in new[]{art,far})
            foreach(var part in source.Parts)
            foreach(int c in part.Paint)
            {
                if(palette.ContainsKey(c))continue;
                int k=palette.Count;
                if(k>=Size*Size/(Tile*Tile))throw new System.InvalidOperationException("Inlet atlas full");
                palette[c]=k;
                int offset=k%64*Tile+k/64*Tile*Size;
                for(int y=0;y<Tile;y++)
                {
                    float stripe=(float)rng.NextDouble()*.082f;
                    for(int x=0;x<Tile;x++)
                    {
                        float gain=.89f+stripe+.137f*(float)rng.NextDouble();
                        byte Channel(int n)=>(byte)Mathf.Min(255,(n&255)*gain);
                        pixels[offset+x+Size*y]=new Color32(Channel(c>>16),Channel(c>>8),Channel(c),255);
                    }
                }
            }
            texture.SetPixels32(pixels);texture.Apply();
            if(fresh)AssetDatabase.CreateAsset(texture,path);else EditorUtility.SetDirty(texture);
            return texture;
        }
        static Material MaterialFor(Texture2D image,bool glow)
        {
            string path=Folder+(glow?"/Lantern.mat":"/Coast.mat");
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            bool fresh=!mat;
            if(fresh)mat=new Material(Shader.Find("HDRP/Lit"));
            mat.SetTexture("_BaseColorMap",image);
            mat.SetColor("_BaseColor",Color.white);
            mat.SetFloat("_Smoothness",.29f);
            if(glow)mat.SetColor("_EmissiveColor",new Color(9500,5300,1600));
            HDMaterial.ValidateMaterial(mat);
            if(fresh)AssetDatabase.CreateAsset(mat,path);else EditorUtility.SetDirty(mat);
            return mat;
        }
        static Mesh Bake(InletArt.Part part,string label,Dictionary<int,int> palette)
        {
            string path=Folder+"/"+label+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            bool fresh=!mesh;
            if(fresh)mesh=new Mesh{name=part.Name};else mesh.Clear();
            int n=part.Points.Count;
            mesh.indexFormat=n>65535?IndexFormat.UInt32:IndexFormat.UInt16;
            var verts=new Vector3[n];var uv=new Vector2[n];var indices=new int[n];
            for(int i=0;i<n;i++)
            {
                int cell=palette[part.Paint[i/3]];
                verts[i]=part.Points[i].U();indices[i]=i;
                uv[i]=new Vector2(cell%64*Tile+(i%3==1?26:6),cell/64*Tile+(i%3==2?26:6))/Size;
            }
            mesh.vertices=verts;mesh.uv=uv;mesh.triangles=indices;
            mesh.RecalculateNormals();mesh.RecalculateTangents();mesh.RecalculateBounds();
            if(fresh)AssetDatabase.CreateAsset(mesh,path);else EditorUtility.SetDirty(mesh);
            return mesh;
        }
    }
}
