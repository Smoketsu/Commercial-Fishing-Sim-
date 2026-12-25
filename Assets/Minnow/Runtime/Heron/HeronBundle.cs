using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using UnityEngine;

namespace Minnow.Heron
{
    // The Blue Heron's model, read out of its bundle and ready to become meshes. Reading takes the longest and touches no Unity objects, so it can run on another thread.
    public sealed class HeronBundle
    {
        // One named group of triangles.
        public sealed class Part
        {
            public string Name;                              // Its name in the bundle.
            public Vector3 Offset;                           // Where it sits, model metres.
            public Vector3[] Points,Normals;                 // Three for each triangle. Points are measured from Offset.
            public Vector2[] Uv;                             // Places in Skin, or in the swatches when the bundle has no skin.
            public int[] Triangles;                          // Three point numbers for each triangle.
            public int[] Plain,Lit;                          // Triangles split into those that stay dark and those that glow. Null for a part without dials.
        }
        public readonly List<Part> Parts=new List<Part>();   // In the bundle's order.
        public readonly Color32[] Swatches=new Color32[256*256]; // Every plain colour in use, and the crew's own.
        public readonly byte[] Skin;                         // Wear and decals, a JPEG. Null in the oldest bundles.

        static Vector3 ReadPoint(BinaryReader reader)=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
        // source: the bundle's bytes. fitted, detailed: see HeronView.
        public HeronBundle(byte[] source,bool fitted,bool detailed)
        {
            var swatches=new Dictionary<int,int>();          // Place in Swatches of each colour, by its RRGGBB number.
            using var input=new MemoryStream(source);
            using var stream=new GZipStream(input,CompressionMode.Decompress);
            using var r=new BinaryReader(stream);
            if(r.ReadUInt32()!=0x314D3342)throw new InvalidDataException("Expected B3M1");
            for(int length=r.ReadByte();length>0;length=r.ReadByte()){
                var name=System.Text.Encoding.ASCII.GetString(r.ReadBytes(length));
                var offset=ReadPoint(r);
                int count=r.ReadInt32();
                if(count<=0||count>1000000||count%3!=0)throw new InvalidDataException(name);
                var vertices=new Vector3[count];
                var normals=new Vector3[count];
                var uv=new Vector2[count];
                var triangles=new int[count];
                for(int i=0;i<count;i++){
                    vertices[i]=ReadPoint(r);
                    normals[i]=new Vector3(r.ReadSByte(),r.ReadSByte(),r.ReadSByte())/127f;
                    var color=new Color32(r.ReadByte(),r.ReadByte(),r.ReadByte(),255);
                    // Matte inner trim on the wheelhouse posts reduces grazing sun glare.
                    if(name=="13_Bridge_base"&&vertices[i].y>1.97f&&vertices[i].z>15.9f&&color.r>180)
                        color=new Color32(120,133,133,255);
                    int rgb=color.r<<16|color.g<<8|color.b;
                    if(!swatches.TryGetValue(rgb,out int index)){
                        index=swatches.Count;swatches.Add(rgb,index);Swatches[index]=color;
                    }
                    uv[i]=new Vector2((index%256+.5f)/256,(index/256+.5f)/256);
                    triangles[i]=i%3==0?i:i%3==1?i+1:i-1;
                }
                if(fitted&&name=="02_Rescue")DropRing(vertices,offset,triangles);
                if(detailed)HeronFit.Leave(name,vertices,offset,triangles);
                Parts.Add(new Part{Name=name,Offset=offset,Points=vertices,Normals=normals,Uv=uv,Triangles=triangles});
            }
            HeronSuit.Reserve(Swatches);
            // Optional UV32 extension. Empty tail is the B3.1 vertex palette.
            int first=stream.ReadByte();
            if(first<0)return;
            if(first!='U'||r.ReadByte()!='V'||r.ReadByte()!='3'||r.ReadByte()!='2')
                throw new InvalidDataException("Unknown B3 surface bundle");
            int size=r.ReadInt32();
            if(size<1||size>24000000)throw new InvalidDataException("Invalid atlas");
            Skin=r.ReadBytes(size);
            foreach(var part in Parts){
                for(int i=0;i<part.Uv.Length;i++)part.Uv[i]=new Vector2(r.ReadUInt16()/65535f,r.ReadUInt16()/65535f);
                if(part.Name=="05_Helm")Backlight(part,true);
                if(part.Name=="Navigation")Backlight(part,false);
            }
        }

        // The main game has its own life ring that the crew can throw. Leave the printed one out of the stern post.
        static void DropRing(Vector3[] vertices,Vector3 offset,int[] triangles)
        {
            var ring=HeronHull.Rack.U()+Vector3.forward*HeronHull.Mid;
            for(int i=0;i<triangles.Length;i+=3){
                var gap=(vertices[triangles[i]]+vertices[triangles[i+1]]+vertices[triangles[i+2]])/3+offset-ring;
                float radius=new Vector2(gap.x,gap.y).magnitude;
                if(Mathf.Abs(gap.z)<.075f&&radius>.17f&&radius<.32f)triangles[i+1]=triangles[i+2]=triangles[i];
            }
        }

        // Repartition existing triangles only. Keep the surround, needle and buttons matte.
        // dial: the round dials at the helm, otherwise the navigation displays.
        static void Backlight(Part part,bool dial)
        {
            var index=part.Triangles;
            var uv=part.Uv;
            var surface=new List<int>(index.Length);         // Triangles that stay dark.
            var face=new List<int>();                        // Triangles that glow.
            for(int i=0;i<index.Length;i+=3){
                var p=(uv[index[i]]+uv[index[i+1]]+uv[index[i+2]])/3;
                var dst=HeronOptics.Backlit(dial,p.x,p.y)?face:surface;
                dst.Add(index[i]);dst.Add(index[i+1]);dst.Add(index[i+2]);
            }
            if(face.Count!=(dial?120:4)*3){
                Debug.LogWarning("Unexpected B3.3 dial or display UVs in "+part.Name);
                return;
            }
            part.Plain=surface.ToArray();part.Lit=face.ToArray();
        }
    }
}
