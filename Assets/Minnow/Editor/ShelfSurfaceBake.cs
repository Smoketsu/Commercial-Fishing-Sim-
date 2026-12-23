using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    // The White Shelf's materials. The scanned rock uses HDRP's own LayeredLit shader: rock below, PackedSnow on top, and fine rock grain
    // as the rock's detail map. The generated scene holds the materials, so a build includes the shader variants they need.
    internal static class ShelfSurfaceBake
    {
        const string Art="Assets/Minnow/Art/WhiteShelf/"; // The scans, see scans.txt there.
        const float SnowWidth=14.4f;                      // Width of one repeat of the snow on the rock, metres.
        // Dims every snowy surface. Under the game's midday sun and fixed exposure bare snow washed out and looked cream.
        // More blue than red balances the warm sunlight. Half of what would make it neutral, because the same snow turns blue in a squall.
        static readonly Color Shade=new Color(.71f,.735f,.795f);
        internal static TextAsset Scans()=>Load<TextAsset>("Scans.bytes");
        static T Load<T>(string file) where T:Object
        {
            var asset=AssetDatabase.LoadAssetAtPath<T>(Art+file);
            if(!asset)throw new IOException("Missing "+Art+file);
            return asset;
        }
        // One material for each of WhiteShelfArt.Surfaces, in that order, then the scanned rock's.
        internal static Material[] Build()
        {
            var all=BellSurfaceBake.Paint("Shelf-",WhiteShelfArt.Surfaces,key=>{var m=new WhiteShelfArt.Maps(key);return (m.Colour,m.Normal,m.Mask);});
            for(int i=0;i<all.Length;i++)
            {
                string key=WhiteShelfArt.Surfaces[i]; // Name of this surface.
                if(key.Contains("Snow") || key=="WindCrust" || key=="Ploughed"){all[i].SetColor("_BaseColor",Shade);EditorUtility.SetDirty(all[i]);} // Saved with the rock below.
            }
            Array.Resize(ref all,all.Length+1);all[all.Length-1]=Rock(all[Array.IndexOf(WhiteShelfArt.Surfaces,WhiteShelfArt.Snow)]);
            return all;
        }
        // snow: PackedSnow's finished material.
        static Material Rock(Material snow)
        {
            string path=TrialBuilder.Dir+"/Shelf-Scans.mat";
            var m=AssetDatabase.LoadAssetAtPath<Material>(path);
            bool fresh=!m;
            if(fresh)m=new Material(Shader.Find("HDRP/LayeredLit"));
            var (mask,blend)=Masks();
            m.SetFloat("_LayerCount",2);
            // 0: the rock.
            m.SetTexture("_BaseColorMap0",Load<Texture2D>("Scans-Colour.jpg"));
            m.SetTexture("_NormalMap0",Load<Texture2D>("Scans-Normal.jpg"));
            m.SetTexture("_MaskMap0",BellSurfaceBake.Write("Shelf-Scans","Mask",mask));
            m.SetTexture("_DetailMap0",BellSurfaceBake.Write("Shelf-Scans","Grain",Grain()));
            m.SetFloat("_DetailNormalScale0",.55f);
            m.SetFloat("_UVDetail0",1);m.SetColor("_UVDetailsMappingMask0",new Color(0,1,0,0)); // The second texture coordinates, from ShelfView.Dress. HDRP's own window sets both.
            m.SetFloat("_LinkDetailsWithBase0",0);
            // 1: the snow, laid on from above in world metres, so that it runs on from one rock to the next.
            m.SetTexture("_BaseColorMap1",BellSurfaceBake.Write("Shelf-Scans","Drift",Drift(new WhiteShelfArt.Maps(WhiteShelfArt.Snow).Colour)));
            m.SetTexture("_NormalMap1",snow.GetTexture("_NormalMap"));
            m.SetTexture("_MaskMap1",snow.GetTexture("_MaskMap"));
            m.SetFloat("_UVBase1",4);m.SetFloat("_TexWorldScale1",1/SnowWidth); // 4 is HDRP's planar mapping.
            m.SetColor("_BaseColor1",Shade);
            // Where it lies: the blend map plus twice the corner's snow less one, cut to a crisp edge by the snow map's alpha.
            m.SetTexture("_LayerMaskMap",BellSurfaceBake.Write("Shelf-ScanBlend","Grain",blend));
            m.SetFloat("_VertexColorMode",2);m.SetFloat("_OpacityAsDensity1",1); // 2 is add and subtract.
            HDMaterial.ValidateMaterial(m);
            if(fresh)AssetDatabase.CreateAsset(m,path);
            else EditorUtility.SetDirty(m);
            AssetDatabase.SaveAssets();return m;
        }
        // Scans-Mask.jpg as HDRP reads masks (metal, shade, where grain shows, smoothness), and the snow's blend map, which favors the shaded cracks.
        static (byte[] Mask,byte[] Blend) Masks()
        {
            var sheet=new Texture2D(2,2,TextureFormat.RGBA32,false,true); // Read from the file, because the imported one is compressed.
            try
            {
                if(!sheet.LoadImage(File.ReadAllBytes(Art+"Scans-Mask.jpg")))throw new IOException("Cannot read Scans-Mask.jpg");
                var from=sheet.GetPixels32(); // Green is the shade in cracks, blue the smoothness.
                byte[] mask=new byte[from.Length*4],blend=new byte[from.Length*4];
                for(int i=0;i<from.Length;i++)
                {
                    mask[i*4+1]=from[i].g;mask[i*4+2]=255;mask[i*4+3]=from[i].b;
                    blend[i*4]=Byte(.5f+.7f*(.75f-from[i].g/255f));blend[i*4+3]=255; // Alpha is the rock layer's own weight.
                }
                return (mask,blend);
            }
            finally{Object.DestroyImmediate(sheet);}
        }
        // Our own rock as a detail map: brightness, normal Y, smoothness, normal X. Gray changes nothing.
        static byte[] Grain()
        {
            var rock=new WhiteShelfArt.Maps(WhiteShelfArt.Rock);
            var map=new byte[rock.Colour.Length];
            var tone=new float[map.Length/4];float mean=0; // HDRP's brightness value for each texel, -1 to 1, and their average.
            for(int i=0;i<tone.Length;i++)
            {
                float light=(rock.Colour[i*4]+rock.Colour[i*4+1]+rock.Colour[i*4+2])/765f/.24f; // Against this rock's usual brightness.
                float gain=Mathf.Sqrt(Mathf.Lerp(1,Mathf.Clamp(light*light,.45f,1.9f),.75f)); // How much brighter the scan gets here, as a square root like HDRP's blend.
                tone[i]=gain<1?-Mathf.Sqrt(1-gain):Mathf.Sqrt(.24f*(gain-1)/.76f); // HDRP squares it and blends that much to black or white.
                mean+=tone[i]/tone.Length;
            }
            for(int i=0;i<tone.Length;i++)
            {
                map[i*4]=Byte(.5f+(tone[i]-mean)/2); // Averages to gray, so the grain fades out by itself in the distance.
                map[i*4+1]=rock.Normal[i*4+1];map[i*4+2]=128;map[i*4+3]=rock.Normal[i*4];
            }
            return map;
        }
        // The snow's colour, with noise in its alpha that frays the snow's edge. The finest noise breaks it into crumbs, and from afar
        // those blur into a soft edge. Without it the edge is a smooth line, like cut paper. More of it shimmers from 100 m, because the game has no edge smoothing.
        static byte[] Drift(byte[] colour)
        {
            var map=(byte[])colour.Clone();
            int size=(int)Mathf.Sqrt(map.Length/4); // Side of the map, texels.
            for(int y=0;y<size;y++)for(int x=0;x<size;x++)
            {
                float u=(x+.5f)/size,v=(y+.5f)/size; // Texel, repeats. Patches of about 1.2, 0.3, 0.1 and 0.04 m follow.
                map[(y*size+x)*4+3]=Byte(.5f+.8f*(WhiteShelfArt.Maps.Tile(u,v,12,12,701)-.5f)+.55f*(WhiteShelfArt.Maps.Tile(u,v,45,45,702)-.5f)
                    +.45f*(WhiteShelfArt.Maps.Tile(u,v,130,130,703)-.5f)+.2f*(WhiteShelfArt.Maps.Tile(u,v,340,340,704)-.5f));
            }
            return map;
        }
        static byte Byte(float x)=>(byte)Mathf.RoundToInt(Mathf.Clamp01(x)*255);
    }
}
