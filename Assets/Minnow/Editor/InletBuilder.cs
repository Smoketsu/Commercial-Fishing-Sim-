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

        // needle: Needle Sound's materials, in the order of NeedleArt.Surfaces. The land takes its textures from them.
        public static InletView Build(Material[] needle)
        {
            if(!AssetDatabase.IsValidFolder(Folder))AssetDatabase.CreateFolder(TrialBuilder.Dir,"Inlet");
            var root=new GameObject("Gull Inlet • world").AddComponent<InletView>();
            root.rope=AstraModels.Prefab("LaidRope").GetComponentInChildren<Renderer>().sharedMaterial;
            var art=new InletArt();
            var distant=new InletArt(true);
            var palette=new Dictionary<int,int>();
            var atlas=Paint(art,distant,palette);
            var lit=MaterialFor(atlas,false);
            var glow=MaterialFor(atlas,true);
            root.land=Land(needle);root.flat=lit;
            root.parts=new InletView.Piece[art.Parts.Count];
            for(int i=0;i<art.Parts.Count;i++)
            {
                var part=art.Parts[i];
                var parent=part.Parent<0?root.transform:root.parts[part.Parent].pivot; // What this part hangs from.
                Transform t;                                           // This part's pivot.
                if(part.Bone!=null)t=parent.Find("Near").GetChild(0).Find(part.Bone); // The model has it, in its place and without a turn.
                else
                {
                    t=new GameObject(part.Name).transform;
                    t.SetParent(parent,false);
                    t.localPosition=part.Origin.U();
                }
                var go=t.gameObject;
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
                if(part.Name=="Lantern Row lamps")RowLamps(t);
                if(part.Name=="Lantern Row rooms")root.rooms=RowRooms(t);
                if(part.Points.Count==0)continue;
                var renderer=go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial=part.Glow?glow:lit;
                if(part.Soil.Exists(s=>s!=InletArt.Soil.Plain)) // It has land, which Bake puts behind the painted triangles.
                {
                    renderer.sharedMaterials=new[]{lit,root.land};
                    item.land=renderer;
                }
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
            foreach(var place in InletArt.YardLamps)          // place: a bulb. The light points down and 2 m out, to the middle of the planks.
                Floodlight.Hang(t,place.U()+Vector3.down*.1f,new Vector3(place.X+2,Quayside.Top,place.Z),Floodlight.DockLux);
        }
        const float PorchLux=14000,RowFade=90;               // Light at Madam Pearl's door, lux, and how far away Lantern Row's lights still show, metres.
        const float BarPower=30000,CasinoPower=50000,RoomReach=9; // Strength of each light in the two rooms, candela, and how far it shines, metres. The casino's red walls take in more.
        // Lantern Row's street, lit like the yard: one light between every two lantern posts, and a pink one over Madam Pearl's porch. t: the glowing bulbs' part.
        static void RowLamps(Transform t)
        {
            const float street=(LanternRow.Front+LanternRow.Edge)/2; // Middle of the boards in front of the houses.
            float[] posts=LanternRow.Lanterns;
            for(int i=1;i<posts.Length;i++)
            {
                float z=(posts[i-1]+posts[i])/2;
                Floodlight.Hang(t,new Vector3(LanternRow.Edge,Quayside.Top+2.9f,z),new Vector3(street,Quayside.Top,z),Floodlight.DockLux*.7f,125,0,RowFade);
            }
            var porch=new Vector3(LanternRow.PorchEdge-.3f,LanternRow.PorchTop+2.1f,LanternRow.Pearl.Z);
            Floodlight.Hang(t,porch,new Vector3(LanternRow.Front,LanternRow.PorchTop+.6f,LanternRow.Pearl.Z),PorchLux,110,0,RowFade).color=new Color(1,.45f,.62f);
        }
        // Inside the bar and the casino, by day too. They shine all round, because the models let no sky light into a closed room, so nothing
        // else reaches the walls, the ceiling and the faces. t: the part with their bulbs. Returns the lights, whose strength InletView keeps in step with the camera.
        static Light[] RowRooms(Transform t)
        {
            var lights=new List<Light>();
            void Bulb(Vector3 at,float power)                // at: from the berth, metres. power: candela.
            {
                var bulb=Floodlight.Hang(t,at,at+Vector3.down,power,fade:RowFade); // Lux one metre away are candela.
                bulb.type=LightType.Point;bulb.range=RoomReach;
                lights.Add(bulb);
            }
            foreach(var lamp in InletArt.BarLamps)Bulb(lamp.U()+Vector3.up*.4f,BarPower);
            foreach(var hub in InletArt.Chandeliers)for(int side=-1;side<=1;side+=2)Bulb(hub.U()+Vector3.right*(1.6f*side),CasinoPower); // Two to a chandelier, beside it, so that none hangs over the players' heads.
            return lights.ToArray();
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
        // The land's material: HDRP's LayeredLit with bare rock below and grass, sand and far forest on top. Every texture is laid on in world
        // metres, so the meshes need no texture places of their own. Where each lies comes from the vertex colors, frayed by InletArt.Patches.
        static Material Land(Material[] needle)
        {
            const float patches=700;                         // Width of one repeat of the blend map, metres.
            // Surface: the texture set. Width: metres in one repeat. Tint: brings the texture to the color the land had before. Over 1 brightens.
            // Bump: strength of its normal map. Gloss: share of its own smoothness that is left. Without the cut, grass shines like snow against a low sun.
            (string Surface,float Width,Color Tint,float Bump,float Gloss)[] layers={
                ("Dolerite",8,new Color(1.3f,1.33f,1.42f),.8f,1),     // Rock.
                ("Turf",9.6f,new Color(1.15f,1.12f,1.1f),.8f,.6f),     // Grass.
                ("Shell",6,new Color(1.42f,1.26f,.94f),.6f,1),         // Sand.
                ("Turf",75,new Color(1,1.08f,1.9f),1.2f,.5f)};         // Forest from afar: the grass again, with tufts as wide as trees.
            const string path=Folder+"/Land.mat";
            var m=AssetDatabase.LoadAssetAtPath<Material>(path);
            bool fresh=!m;
            if(fresh)m=new Material(Shader.Find("HDRP/LayeredLit"));
            m.SetFloat("_LayerCount",layers.Length);
            for(int i=0;i<layers.Length;i++)
            {
                var layer=layers[i];
                var from=needle[System.Array.IndexOf(NeedleArt.Surfaces,layer.Surface)]; // Needle Sound's material with this texture set.
                foreach(string map in new[]{"_BaseColorMap","_NormalMap","_MaskMap"})m.SetTexture(map+i,from.GetTexture(map));
                m.SetColor("_BaseColor"+i,layer.Tint);
                m.SetFloat("_NormalScale"+i,layer.Bump);
                m.SetFloat("_SmoothnessRemapMin"+i,0);m.SetFloat("_SmoothnessRemapMax"+i,layer.Gloss);
                m.SetFloat("_UVBase"+i,layer.Surface=="Turf"?4:5); // HDRP's mappings: 5 from three sides, for cliffs and the steep edge of a beach, and 4 from above.
                m.SetFloat("_TexWorldScale"+i,1/layer.Width);
            }
            m.SetTexture("_LayerMaskMap",BellSurfaceBake.Write("Inlet-Land","Grain",InletArt.Patches(1024)));
            m.SetFloat("_UVBlendMask",4);m.SetFloat("_TexWorldScaleBlendMask",1/patches);
            m.SetFloat("_VertexColorMode",2);                // Blend map plus twice the vertex color less one.
            HDMaterial.ValidateMaterial(m);
            if(fresh)AssetDatabase.CreateAsset(m,path);else EditorUtility.SetDirty(m);
            return m;
        }
        static Mesh Bake(InletArt.Part part,string label,Dictionary<int,int> palette)
        {
            string path=Folder+"/"+label+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            bool fresh=!mesh;
            if(fresh)mesh=new Mesh{name=part.Name};else mesh.Clear();
            int n=part.Points.Count;
            mesh.indexFormat=n>65535?IndexFormat.UInt32:IndexFormat.UInt16;
            var verts=new Vector3[n];var uv=new Vector2[n];
            var painted=new List<int>();var textured=new List<int>();   // Corners of the triangles in one plain color, and of the land's.
            for(int i=0;i<n;i++)
            {
                int cell=palette[part.Paint[i/3]];
                verts[i]=part.Points[i].U();
                (part.Soil[i/3]==InletArt.Soil.Plain?painted:textured).Add(i);
                uv[i]=new Vector2(cell%64*Tile+(i%3==1?26:6),cell/64*Tile+(i%3==2?26:6))/Size;
            }
            mesh.vertices=verts;mesh.uv=uv;
            if(textured.Count==0)
            {
                mesh.SetTriangles(painted,0);
                mesh.RecalculateNormals();
            }
            else
            {
                var (normals,shares)=InletArt.Dress(part);
                mesh.subMeshCount=2;
                mesh.SetTriangles(painted,0);mesh.SetTriangles(textured,1);
                mesh.normals=System.Array.ConvertAll(normals,v=>v.U());
                mesh.colors32=System.Array.ConvertAll(shares,v=>(Color32)new Color(v.X,v.Y,v.Z,1)); // How much grass, sand and forest. Land reads them.
            }
            mesh.RecalculateTangents();mesh.RecalculateBounds();
            if(fresh)AssetDatabase.CreateAsset(mesh,path);else EditorUtility.SetDirty(mesh);
            return mesh;
        }
    }
}
