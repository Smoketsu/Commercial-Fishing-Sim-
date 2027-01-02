using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the piece of net that the crew mends: from the drum over the deck and the tub, with its three tears, their knots, the lacing and the needles.
    // Only draws. NetBench owns the rules. Every place is in model metres, Z from the transom.
    sealed class MendView
    {
        const float mesh=.05f,thin=.0022f;       // Between two strands that run the same way, and half their thickness, metres.
        const float hang=.13f;                   // How far the netting hangs over the tub's rim, metres.
        const float apron=1.02f,flange=-1.25f;   // Height where it leaves the drum, and its starboard edge there, inside the drum's rim, metres.
        readonly Transform root;                 // Everything here. Off while the net is out and with the dredge.
        readonly Mesh cloth,circle;              // The netting, and the ring that shows a hand.
        readonly Transform[] knots=new Transform[NetBench.Tears*NetBench.Knots];  // By tear, from aft to fore.
        readonly Renderer[] looks=new Renderer[NetBench.Tears*NetBench.Knots];
        readonly Transform[] laces=new Transform[NetBench.Tears*NetBench.Knots];  // The twine from each knot to the one before. The first of each tear runs from the last knot done to the needle.
        readonly Transform[] needles=new Transform[NetBench.Tears];               // Their points are at the origin, and the handles behind it.
        readonly Transform[] rings=new Transform[6];                              // Where each crew slot's hand is.
        readonly Renderer[] ringLooks=new Renderer[6];
        readonly Material waiting,next,free,hurt; // Colours of a knot that is not done yet and of the next one, and of a hand's ring.
        static readonly Vector3 Y=Vector3.up,Z=Vector3.forward;

        // parent: on the boat model. paint: makes a material from a name, a colour and how metallic it is.
        public MendView(Transform parent,System.Func<string,Color,float,Material> paint)
        {
            root=NetRigView.Group(parent,"Net to mend",Vector3.zero);
            Material twine=paint("Netting",new Color(.09f,.4f,.34f),0),lace=paint("Mending twine",new Color(1,.42f,.05f),0),wood=paint("Needle",new Color(.78f,.58f,.3f),0);
            waiting=paint("Knot",new Color(.85f,.85f,.78f),0);next=paint("Next knot",new Color(1,.9f,.1f),0);
            free=paint("Hand",new Color(1,.8f,.2f),0);hurt=paint("Hand tangled",new Color(.9f,.1f,.05f),0);
            cloth=Netting();circle=ShrimpView.Shape.Ring();
            Solid(root,cloth,twine,"Netting");
            for(int i=0;i<knots.Length;i++)
            {
                knots[i]=NetRigView.Part(root,PrimitiveType.Sphere,waiting,Vector3.zero,Vector3.one);looks[i]=knots[i].GetComponent<Renderer>();
                laces[i]=NetRigView.Part(root,PrimitiveType.Cylinder,lace,Vector3.zero,Vector3.one);
            }
            for(int t=0;t<NetBench.Tears;t++)
            {
                // A flat netting needle: a pointed blade with the twine wound on it.
                var one=needles[t]=NetRigView.Group(root,"Netting needle",Vector3.zero);
                NetRigView.Part(one,PrimitiveType.Cube,wood,new Vector3(0,0,-.1f),new Vector3(.024f,.006f,.14f));
                NetRigView.Part(one,PrimitiveType.Cube,wood,new Vector3(0,0,-.029f),new Vector3(.017f,.0055f,.017f)).localRotation=Quaternion.Euler(0,45,0);
                NetRigView.Part(one,PrimitiveType.Cube,lace,new Vector3(0,0,-.11f),new Vector3(.014f,.013f,.09f));
            }
            for(int i=0;i<6;i++){rings[i]=Solid(root,circle,free,"Hand");ringLooks[i]=rings[i].GetComponent<Renderer>();}
            root.gameObject.SetActive(false);
        }
        public void Dispose(){Object.Destroy(cloth);Object.Destroy(circle);}
        static Transform Solid(Transform parent,Mesh shape,Material paint,string name)
        {
            var t=NetRigView.Group(parent,name,Vector3.zero);
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=shape;t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=paint;
            return t;
        }
        // The netting: diamonds over the tub that hang over its rim, and a strip from there down to the deck, aft over the step and up to the drum.
        static Mesh Netting()
        {
            var shape=new ShrimpView.Shape();
            const float top=NetBench.Top-.012f;      // Under the knots.
            // at: places on it, by column and row. torn: leave out the strands that are torn.
            void Weave(Vector3[,] at,bool torn)
            {
                for(int i=0;i+1<at.GetLength(0);i++)for(int k=0;k+1<at.GetLength(1);k++)for(int way=0;way<2;way++)
                {
                    Vector3 a=at[i+way,k],b=at[i+1-way,k+1],middle=(a+b)/2;
                    if(torn && System.Array.Exists(new[]{0,1,2},t=>Mathf.Abs(middle.x-.5f*(Knot(t,0).X+Knot(t,1).X))<NetBench.Across && middle.z>Knot(t,0).Y-.03f && middle.z<Knot(t,NetBench.Knots-1).Y+.03f))continue;
                    shape.Tube(new[]{a,b},_=>thin,3);
                }
            }
            // How far past an edge a place at along lies, and where it is then. low, high: the edges.
            float Past(float along,float low,float high,out float held){held=Mathf.Clamp(along,low,high);return Mathf.Abs(along-held);}
            float left=NetBench.Port-.012f,right=NetBench.Starboard+.012f,aft=NetBench.Aft-.012f,fore=NetBench.Fore+.012f; // Just outside the rim.
            int wide=Mathf.RoundToInt((right-left+2*hang)/mesh),deep=Mathf.RoundToInt((fore-aft+hang)/mesh);
            var sheet=new Vector3[wide+1,deep+1];
            for(int i=0;i<=wide;i++)for(int k=0;k<=deep;k++)
            {
                float over=Past(left-hang+i*mesh,left,right,out float x),front=Past(aft+k*mesh,aft,fore,out float z);
                sheet[i,k]=new Vector3(x,top-Mathf.Max(over,front),z);
            }
            Weave(sheet,true);
            // Height and place along the boat of the strip, from the tub to the drum.
            var path=new[]{new Vector2(aft,top),new Vector2(aft-.02f,.45f),new Vector2(aft-.1f,.02f),new Vector2(1.93f,.02f),new Vector2(1.9f,.4f),new Vector2(1.83f,.42f),new Vector2(1.69f,apron)};
            var points=new List<Vector2>();
            for(int n=0;n+1<path.Length;n++)
            {
                int parts=Mathf.Max(1,Mathf.RoundToInt((path[n+1]-path[n]).magnitude/.08f));
                for(int k=n==0?0:1;k<=parts;k++)points.Add(Vector2.Lerp(path[n],path[n+1],k/(float)parts));
            }
            const int across=9;                      // Diamonds from one side of the strip to the other.
            var strip=new Vector3[across+1,points.Count];
            for(int i=0;i<=across;i++)for(int k=0;k<points.Count;k++)strip[i,k]=new Vector3(Mathf.Lerp(left,Mathf.Lerp(flange,right,(points[k].x-path[path.Length-1].x)/.8f),i/(float)across),points[k].y,points[k].x);
            Weave(strip,false);
            foreach(int i in new[]{0,across})        // A rope along each side.
            {
                var edge=new Vector3[points.Count];
                for(int k=0;k<edge.Length;k++)edge[k]=strip[i,k];
                shape.Tube(edge,_=>.009f,5);
            }
            return shape.Finish("Net to mend");
        }
        static readonly NetBench plan=new NetBench(); // Only for the places of its knots, which are the same in every net but for the side they start on.
        static System.Numerics.Vector2 Knot(int tear,int k)=>plan.Knot(tear,k);
        static Vector3 On(System.Numerics.Vector2 p,float up=0)=>new Vector3(p.X,NetBench.Top+up,p.Y); // up: metres above the netting. Little, because the crosshair has to lie on it.

        // The needle in the hand of crew slot seat as drawn in this frame, or null. Its handle is behind the origin.
        public Transform Held(HeronTrawl trawl,int seat)
        {
            for(int t=0;t<NetBench.Tears;t++)if(root.gameObject.activeSelf && trawl.Mend.Holder(t)==seat && needles[t].gameObject.activeSelf)return needles[t];
            return null;
        }
        // w: machines and crew, with this player looking the way their camera does.
        public void Show(HeronWatch w)
        {
            var net=w.Trawl.Mend;
            root.gameObject.SetActive(net.Spread);
            if(!net.Spread)return;
            for(int i=0;i<6;i++)
            {
                var hand=net.Busy && NetBench.At(w,i)?NetBench.Hand(w.Crew[i]):null;
                bool show=hand is System.Numerics.Vector2 p && p.X>NetBench.Port-.1f && p.X<NetBench.Starboard+.1f && p.Y>NetBench.Aft-.1f && p.Y<NetBench.Fore+.1f;
                rings[i].gameObject.SetActive(show);
                if(!show)continue;
                rings[i].localPosition=On(hand.Value,.006f);ringLooks[i].sharedMaterial=net.Hurt(i)?hurt:free;
            }
            for(int t=0;t<NetBench.Tears;t++)
            {
                int done=net.Laced(t),who=net.Holder(t);
                for(int k=0;k<NetBench.Knots;k++)
                {
                    int i=t*NetBench.Knots+k;
                    bool now=k==Mathf.Max(1,done);           // The next one. Nobody needs to be told of the first, because the needle lies there.
                    knots[i].localPosition=On(net.Knot(t,k));
                    knots[i].localScale=Vector3.one*(now?.03f+.006f*Mathf.Sin(Time.time*7):.017f);
                    looks[i].sharedMaterial=now?next:waiting;
                    laces[i].gameObject.SetActive(k>0 && k<done);
                    if(k>0 && k<done)TrawlView.Stretch(laces[i],On(net.Knot(t,k-1)),On(net.Knot(t,k)),.004f);
                }
                var needle=needles[t];
                needle.gameObject.SetActive(done<NetBench.Knots);
                if(done==NetBench.Knots)continue;
                var at=who>=0?NetBench.Hand(w.Crew[who]):null; // Where the hand with it is.
                var tip=at!=null?On(at.Value,.008f):On(net.Rest(t),.012f);
                needle.localPosition=tip;
                needle.localRotation=at!=null?Quaternion.Euler(28,w.Crew[who].Yaw,0):Quaternion.Euler(0,-90+8*(t-1),0); // In a hand it points away from the body, and at rest to port.
                var loose=laces[t*NetBench.Knots];
                loose.gameObject.SetActive(at!=null && done>0);
                if(at!=null && done>0)TrawlView.Stretch(loose,On(net.Rest(t)),tip,.004f);
            }
        }
    }
}
