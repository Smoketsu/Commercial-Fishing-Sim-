#if UNITY_EDITOR
using System.Collections;
using System.IO;
using System.IO.Compression;
using UnityEditor.Media;
using UnityEngine;

namespace Minnow
{
    // Encode after all takes so a codec stall never changes water readback
    // cadence. All input frames are RGB captures from the two gameplay cameras.
    static class StormMovies
    {
        public static IEnumerator Encode(string folder,string course,string view,int w,int h,int count,bool paired=true)
        {
            string stem=Path.Combine(folder,course+"-"+view);
            string output=stem+".mp4";
            int panels=paired ? 2:1;
            string Source(int side,int n)=>!paired ? $"{stem}-{n:D4}.jpg":Path.Combine(folder,
                $"{course}{(side==0?"Before":"After")}-{view}-{n:D4}.jpg");
            var frame=new Texture2D(w,h,TextureFormat.RGBA32,false);
            var pair=new Texture2D(w*panels,h,TextureFormat.RGBA32,false);
            var track=new VideoTrackAttributes{
                frameRate=new MediaRational(25),width=(uint)(w*panels),height=(uint)h,includeAlpha=false
            };
            // Yield between batches to keep the Editor responsive. Codec
            // exceptions are handled outside the iterator's yield blocks.
            bool Write()
            {
                try
                {
                    using(var encoder=new MediaEncoder(output,track))
                    {
                        for(int n=0;n<count;n++)
                        {
                            for(int side=0;side<panels;side++)
                            {
                                if(!frame.LoadImage(File.ReadAllBytes(Source(side,n))) || frame.width!=w || frame.height!=h)
                                    throw new IOException("Invalid storm source "+Source(side,n));
                                pair.SetPixels32(side*w,0,w,h,frame.GetPixels32());
                            }
                            pair.Apply(false);
                            if(!encoder.AddFrame(pair))throw new IOException("Storm encoder refused frame "+n);
                        }
                    }
                    if(!File.Exists(output) || new FileInfo(output).Length<4096)
                        throw new IOException("Missing or empty MP4");
                    Debug.Log($"Storm movie {output}, {count} frames at 25 fps, panels={panels}");
                    return true;
                }
                catch(System.Exception error)
                {
                    Debug.LogWarning("Storm movie not finalized. Returning source frames. "+error.Message);
                    if(File.Exists(output))File.Move(output,output+".partial");
                    return false;
                }
            }
            bool ok;
            try{ok=Write();}
            finally{Object.Destroy(frame);Object.Destroy(pair);}
            if(!ok)
            {
                // Split by side so each archive stays below GitHub's file-size
                // ceiling on the integrated PC. Never fill a missing frame.
                for(int side=0;side<panels;side++)
                {
                    string path=stem+(!paired ? ".zip":side==0?"-Before.zip":"-After.zip");
                    using var zip=new ZipArchive(File.Create(path),ZipArchiveMode.Create);
                    for(int n=0;n<count;n++)
                    {
                        string file=Source(side,n);
                        var entry=zip.CreateEntry(Path.GetFileName(file),System.IO.Compression.CompressionLevel.NoCompression);
                        using(var src=File.OpenRead(file))
                        using(var dst=entry.Open())src.CopyTo(dst);
                    }
                    Debug.Log("Storm source return "+path);
                }
            }
            yield return null;
        }
    }
}
#endif
