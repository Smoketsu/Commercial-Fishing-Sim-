#if UNITY_EDITOR
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using NUnit.Framework;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    /// <summary>Photographs looks that together hold every pair of wardrobe items, and counts where pieces visibly cut through each other.</summary>
    public sealed class CrewFit
    {
        const int Cell=480,Columns=4,Rows=3;                     // Pixels, and pictures on a sheet.
        // closet, clothes: the crew's art and its list of items. stand: what the figure hangs on. rt: one picture. sheet: twelve of them.
        // cell: next free picture on the sheet. sheets: sheets saved. folder: where they go. sweep: name of the set being taken.
        // hold: -1 arms down, 0 waving, 1 both held out. aim: height looked at, metres, 0 for the usual. far: metres back.
        // log: text of fit.txt. found: for each two pieces, looks where they cut, cuts in all, most in one look and which look that was.
        CrewCloset closet;CrewWardrobe clothes;Transform stand;Camera cam;RenderTexture rt;Texture2D sheet;
        int cell,sheets;string folder,sweep;int hold=-1;float aim,far=6.4f;
        readonly StringBuilder log=new StringBuilder();
        readonly Dictionary<string,(int looks,int cuts,int most,string where)> found=new Dictionary<string,(int,int,int,string)>();

        [UnityTest,Timeout(540000)]
        public IEnumerator EveryPair()=>Run(true);
        [UnityTest,Timeout(540000)]
        public IEnumerator Closer()=>Run(false);  // Legs in a crouch, a closed mouth looking down, and raised arms.
        // Runs after a failure too, so later tests don't keep the fixed frame rate.
        [TearDown]
        public void Restore()
        {
            Time.captureDeltaTime=0;
            if(cam)cam.targetTexture=null;
            if(rt){rt.Release();rt=null;}
        }
        IEnumerator Run(bool pairs)
        {
            hold=-1;aim=0;far=6.4f;found.Clear();log.Clear();cell=sheets=0; // Both tests share this object.
            if(SystemInfo.graphicsDeviceType==GraphicsDeviceType.Null)Assert.Ignore("Needs a graphics device.");
            const string Scene="Assets/MinnowGenerated/CrewFit.unity";
            if(!File.Exists(Scene))Assert.Ignore("Run Minnow.Editor.CrewFitScene.Make first."); // Ten minutes of pictures, so a full test run leaves it out unless asked.
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(Scene,new LoadSceneParameters(LoadSceneMode.Single));
            yield return null;
            var creator=Object.FindFirstObjectByType<CrewCreator>();
            closet=creator.closet;clothes=closet.Clothes;cam=creator.eye;stand=CrewCreator.Stand(creator.transform);
            folder=Path.Combine(Application.temporaryCachePath,"MinnowCrewFit-"+System.Guid.NewGuid().ToString("N"));Directory.CreateDirectory(folder);
            Debug.Log("Crew fit captures in "+folder);
            rt=new RenderTexture(Cell,Cell,24,RenderTextureFormat.ARGB32);sheet=new Texture2D(Cell*Columns,Cell*Rows,TextureFormat.RGB24,false);
            cam.targetTexture=rt;cam.fieldOfView=22;Time.captureDeltaTime=1/30f;
            for(int i=0;i<30;i++)yield return null;

            int[] W(int body,int outfit,int eyes,int nose,int mouth,int beard,int hair,int hat)=>new[]{body,outfit,(eyes+hat)%6,eyes,nose,mouth,beard,hair,3,hat};
            int k=0;
            if(pairs)
            {
            var all=Pairs();
            log.AppendLine("Looks holding every pair: "+all.Count);
            sweep="Calm";
            foreach(var w in all)yield return Look(w,0,0,false,new[]{(0f,true),(65f,true),(180f,true),(20f,false)});
            Flush();
            sweep="Alarm";                                       // Brows up, mouth wide open.
            for(int hat=1;hat<7;hat++)for(int eyes=0;eyes<5;eyes++,k++)
                yield return Look(W(k%3,k%4,eyes,k%5,k%6,k%6,k%3,hat),3,0,false,new[]{(0f,true),(50f,true)});
            Flush();
            sweep="Down";                                        // Looking down with the mouth open: beards and chins against every outfit.
            for(int body=0;body<3;body++)for(int outfit=0;outfit<4;outfit++)for(int beard=1;beard<6;beard++,k++)
                yield return Look(W(body,outfit,k%5,k%5,k%6,beard,1+k%2,k%7),3,45,false,new[]{(35f,true)});
            Flush();
            sweep="Crouch";
            for(int body=0;body<3;body++)for(int outfit=0;outfit<4;outfit++,k++)
                yield return Look(W(body,outfit,k%5,k%5,k%6,1,2,k%7),4,0,true,new[]{(20f,false),(160f,false)});
            Flush();
            }
            else
            {
            sweep="Legs";aim=.5f;far=3.1f;
            for(int body=0;body<3;body++)for(int outfit=0;outfit<4;outfit++,k++)
                yield return Look(W(body,outfit,k%5,k%5,k%6,0,0,0),0,0,true,new[]{(20f,false),(-50f,false),(100f,false),(160f,false)});
            Flush();
            sweep="Glance";
            for(int body=0;body<3;body++)for(int outfit=0;outfit<4;outfit++)for(int beard=0;beard<6;beard++,k++)
                yield return Look(W(body,outfit,k%5,k%5,k%6,beard,k%3,k%7),0,45,false,new[]{(35f,true)});
            Flush();
            sweep="Arms";aim=1.25f;far=3.6f;                     // One arm waving, then both held out in front.
            for(hold=0;hold<2;hold++)for(int body=0;body<3;body++)for(int outfit=0;outfit<4;outfit++,k++)
                yield return Look(W(body,outfit,k%5,k%5,k%6,1,2,0),0,0,false,new[]{(20f,false),(150f,false)});
            Flush();
            }

            log.AppendLine("\nVisible cuts by pair: looks with any, total, most in one look, where that was");
            foreach(var f in found.OrderByDescending(f=>f.Value.most))log.AppendLine($"{f.Key}\t{f.Value.looks}\t{f.Value.cuts}\t{f.Value.most}\t{f.Value.where}");
            File.WriteAllText(Path.Combine(folder,"fit.txt"),log.ToString());
        }

        // Looks chosen so every item meets every item of every other slot. Body and outfit count as one slot of twelve.
        List<int[]> Pairs()
        {
            int[] size={12,5,5,6,6,3,7};                         // Clothes, eyes, nose, mouth, beard, hair, hat.
            var left=new HashSet<(int,int,int,int)>();
            for(int a=0;a<7;a++)for(int b=a+1;b<7;b++)for(int i=0;i<size[a];i++)for(int j=0;j<size[b];j++)left.Add((a,i,b,j));
            var random=new System.Random(1);var looks=new List<int[]>();
            while(left.Count>0)
            {
                int[] best=null;int most=-1;var must=left.First();
                for(int t=0;t<80;t++)
                {
                    var q=size.Select(n=>random.Next(n)).ToArray();q[must.Item1]=must.Item2;q[must.Item3]=must.Item4;
                    int n=0;for(int a=0;a<7;a++)for(int b=a+1;b<7;b++)if(left.Contains((a,q[a],b,q[b])))n++;
                    if(n>most){most=n;best=q;}
                }
                for(int a=0;a<7;a++)for(int b=a+1;b<7;b++)left.Remove((a,best[a],b,best[b]));
                looks.Add(best);
            }
            return looks.OrderBy(q=>q[6]).ThenBy(q=>q[5]).Select((q,n)=>new[]{q[0]/4,q[0]%4,n%6,q[1],q[2],q[3],q[4],q[5],3,q[6]}).ToList();
        }

        // mood: index in Mood. pitch: look down in degrees. views: degrees round from the front, and whether it is a close up.
        IEnumerator Look(int[] worn,int mood,float pitch,bool low,(float turn,bool close)[] views)
        {
            stand.localScale=new Vector3(1,low ? .62f:1,1);
            var figure=CrewFigure.Dress(stand,closet,worn);
            void Set(string name,object value)=>typeof(CrewFigure).GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).SetValue(figure,value);
            figure.Waving=hold==0;
            foreach(var arm in stand.GetComponentsInChildren<Transform>().Where(t=>t.name.EndsWith(" shoulder")))arm.localRotation=Quaternion.Euler(hold==1 ? -80:0,0,0);
            Set("mood",(Mood)mood);Set("pitch",pitch);Set("blinkAt",1e9f);
            for(int i=0;i<(mood==0 && !low && hold<0 ? 3:14);i++)yield return null;
            string name=string.Join(" ",clothes.Slots.Select((s,i)=>(s,i)).Where(q=>q.s.Key!="skin" && q.s.Key!="dye").Select(q=>q.s.Items[worn[q.i]]));
            log.AppendLine($"{sweep}-{sheets:00} row {cell/Columns+1} col {cell%Columns+1}: {name}");
            var face=figure.GetComponentsInChildren<Transform>().First(t=>t.name=="Face");
            foreach(var (turn,close) in views)
            {
                var middle=close ? face.position:stand.position+Vector3.up*(aim>0 ? aim:low ? .75f:1.05f);
                cam.transform.position=middle+stand.rotation*Quaternion.Euler(0,turn,0)*new Vector3(0,close ? .12f:.4f,close ? 2.6f:far);
                cam.transform.LookAt(middle);
                for(int i=0;i<3;i++)yield return new WaitForEndOfFrame();
                var before=RenderTexture.active;RenderTexture.active=rt;
                sheet.ReadPixels(new Rect(0,0,Cell,Cell),cell%Columns*Cell,(Rows-1-cell/Columns)*Cell);RenderTexture.active=before;
                if(++cell==Columns*Rows)Flush();
            }
            Cuts(figure,$"{sweep}: {name}");
            figure.gameObject.SetActive(false);figure.Remove();
        }
        void Flush()
        {
            if(cell==0)return;
            sheet.Apply(false);File.WriteAllBytes(Path.Combine(folder,$"{sweep}-{sheets:00}.jpg"),sheet.EncodeToJPG(90));
            sheet.SetPixels32(new Color32[sheet.width*sheet.height]);cell=0;sheets++;
        }

        // Every edge of every piece is tested against the other pieces. A cut counts when it can be seen from outside.
        void Cuts(CrewFigure figure,string look)
        {
            var made=new List<(string name,MeshCollider hit,Vector3[] v,int[] t)>();
            foreach(var skin in figure.GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                var mesh=new Mesh{indexFormat=IndexFormat.UInt32};skin.BakeMesh(mesh,true);
                var v=mesh.vertices;for(int i=0;i<v.Length;i++)v[i]=skin.transform.localToWorldMatrix.MultiplyPoint3x4(v[i]);
                mesh.vertices=v;
                var hit=new GameObject("cut").AddComponent<MeshCollider>();hit.sharedMesh=mesh;made.Add((skin.name,hit,v,mesh.triangles));
            }
            Physics.SyncTransforms();
            var hits=new RaycastHit[16];var names=made.ToDictionary(m=>(Collider)m.hit,m=>m.name);
            var ways=new List<Vector3>();foreach(int x in new[]{-1,0,1})foreach(int y in new[]{0,1})foreach(int z in new[]{-1,0,1})if(x!=0 || z!=0)ways.Add(new Vector3(x,y*.4f,z).normalized);
            var count=new Dictionary<string,int>();
            foreach(var (name,own,v,t) in made)
            {
                var done=new HashSet<(Vector3,Vector3)>();
                for(int i=0;i<t.Length;i++)
                {
                    Vector3 a=v[t[i]],b=v[t[i%3==2 ? i-2:i+1]];
                    if(!done.Add((a,b)) || a==b)continue;        // Both directions are tested, as only front faces are hit and neighbours run the other way.
                    int n=Physics.RaycastNonAlloc(a,b-a,hits,(b-a).magnitude);
                    for(int h=0;h<n;h++)
                    {
                        if(hits[h].collider==own || !names.TryGetValue(hits[h].collider,out var other))continue;
                        var at=hits[h].point;
                        if(!ways.Any(w=>Vector3.Dot(w,hits[h].normal)>.05f && !Physics.Raycast(at+w*.003f,w,1.5f)))continue;
                        string key=string.CompareOrdinal(name,other)<0 ? name+" x "+other:other+" x "+name;
                        count[key]=count.TryGetValue(key,out int c) ? c+1:1;
                    }
                }
            }
            foreach(var c in count)
            {
                found.TryGetValue(c.Key,out var f);
                found[c.Key]=(f.looks+1,f.cuts+c.Value,Mathf.Max(f.most,c.Value),c.Value>f.most ? look:f.where);
            }
            foreach(var m in made){Object.Destroy(m.hit.sharedMesh);Object.DestroyImmediate(m.hit.gameObject);}
        }
    }
}
#endif
