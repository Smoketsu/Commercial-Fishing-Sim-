using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws shrimp aboard the Blue Heron: loose scoops on deck, and the sorting table with its crabs, small fish and hands.
    // Only draws. ShrimpTable owns the rules. Every place is in model metres, Z from the transom.
    // shortcut: shrimp and crabs are shapes built here, until they get detailed models like the other fish
    sealed class ShrimpView
    {
        const int scoopShrimp=9;                 // Shrimp drawn in one scoop.
        readonly Mesh scoop,crab;                // Shared by every copy. Destroyed with the view.
        readonly Material pink,shell;            // Colours of the shrimp and the crabs. TrawlView destroys them.
        readonly Transform table;                // Everything on the sorting table.
        readonly Transform bench;                // A box of shrimp on the gutting or icing bench.
        readonly Transform[] heaps=new Transform[2*HeronShip.PerBox];        // Shrimp of the box, two heaps for each scoop.
        readonly Transform[] crabs=new Transform[ShrimpTable.Most],fish=new Transform[ShrimpTable.Most]; // One of each for every stray.
        readonly Transform[] rings=new Transform[6];                         // Where each crew slot's hand is.
        readonly Renderer[] ringLook=new Renderer[6];
        readonly Material free,hurt;             // Colours of a hand's ring.
        readonly Mesh circle;
        readonly bool[] seen=new bool[ShrimpTable.Most];                     // The stray was drawn in the last frame.

        // root: parent, on the boat model. paint: makes a material from a name, a colour and how metallic it is. add: ShipView.AddGear.
        public ShrimpView(Transform root,System.Func<string,Color,float,Material> paint,System.Func<string,Transform,Vector3,float,Transform> add)
        {
            pink=paint("Shrimp",new Color(.86f,.42f,.3f),0);shell=paint("Crab",new Color(.42f,.2f,.1f),0);
            free=paint("Hand",new Color(1,.8f,.2f),0);hurt=paint("Hand pinched",new Color(.9f,.1f,.05f),0);
            var heap=new Shape();
            for(int i=0;i<scoopShrimp;i++)
            {
                float a=i*2.4f,r=.036f*Mathf.Sqrt(i); // Spread evenly from the middle outward.
                heap.Shrimp(new Vector3(r*Mathf.Cos(a),.012f+.016f*((scoopShrimp-1-i)/3),r*Mathf.Sin(a)*1.3f),i*77);
            }
            scoop=heap.Finish("Scoop of shrimp");
            var body=new Shape();body.Crab();crab=body.Finish("Crab");
            circle=Shape.Ring();

            table=NetRigView.Group(root,"Shrimp table",Vector3.zero);
            for(int i=0;i<heaps.Length;i++)
            {
                heaps[i]=Show(table,scoop,pink,"Shrimp heap");
                heaps[i].localPosition=new Vector3(-2.62f+.18f*(i%4),ShrimpTable.Top,4.85f+.42f*(i/4)+.08f*(i%2));
                heaps[i].localRotation=Quaternion.Euler(0,i*97,0);heaps[i].localScale=Vector3.one*1.25f;
            }
            bench=NetRigView.Group(root,"Shrimp bench",Vector3.zero);
            for(int i=0;i<heaps.Length;i++) // Two rows on the open edge of the bench, where the fish lie too.
            {
                var one=Show(bench,scoop,pink,"Shrimp heap");
                one.localPosition=new Vector3(-.07f+.14f*(i%2),0,-.45f+.26f*(i/2)+.12f*(i%2));
                one.localRotation=Quaternion.Euler(0,i*97,0);one.localScale=Vector3.one*1.25f;
            }
            for(int k=0;k<ShrimpTable.Most;k++)
            {
                crabs[k]=Show(table,crab,shell,"Crab");
                fish[k]=NetRigView.Group(table,"Small fish",Vector3.zero);
                add?.Invoke("LooseHerring",fish[k],Vector3.zero,0);
            }
            for(int i=0;i<6;i++){rings[i]=Show(table,circle,free,"Hand");ringLook[i]=rings[i].GetComponent<Renderer>();}
            table.gameObject.SetActive(false);
        }
        public void Dispose(){Object.Destroy(scoop);Object.Destroy(crab);Object.Destroy(circle);}
        static Transform Show(Transform parent,Mesh mesh,Material paint,string name)
        {
            var t=NetRigView.Group(parent,name,Vector3.zero);
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=paint;
            return t;
        }
        // Puts one loose scoop of shrimp under parent.
        public void Scoop(Transform parent)=>Show(parent,scoop,pink,"Scoop");

        // w: machines and crew, with this player looking the way their camera does. me: this player's crew slot. near: share of the way to a new place in this frame.
        public void Show(HeronWatch w,int me,float near)
        {
            var t=w.Trawl.Table;
            bench.gameObject.SetActive(w.Trawl.ShrimpNext && w.Sorted+w.Cut>0);
            bench.localPosition=new Vector3(-2.08f,.93f,w.Sorted>0?6.67f:8.17f); // Gutting, then icing.
            table.gameObject.SetActive(t.Busy);
            if(!t.Busy){System.Array.Clear(seen,0,seen.Length);return;}
            for(int i=0;i<heaps.Length;i++)heaps[i].gameObject.SetActive(i<2*t.Scoops);
            // Your own hand follows the camera at once. The others follow the last packet, which has no correction for a rolling deck.
            // So the ring of somebody who holds a stray is drawn on the stray, and an empty hand may be a few centimetres off.
            System.Numerics.Vector2? Hand(int seat)
            {
                var h=w.Crew[seat];
                int held=seat==me?-1:System.Array.FindIndex(t.Strays,s=>s.On && s.Seat==seat); // The stray in somebody else's hand.
                return held>=0?t.Strays[held].At:!ShrimpTable.At(h) || w.Trawl.Holds(seat)?null:ShrimpTable.Hand(h);
            }
            for(int i=0;i<6;i++)
            {
                var at=Hand(i);
                // Away from the table there is nothing to pick up.
                bool show=at!=null && at.Value.X>ShrimpTable.Left-.8f && at.Value.X<ShrimpTable.Right+.1f && at.Value.Y>ShrimpTable.Aft-.1f && at.Value.Y<ShrimpTable.Fore+.1f;
                rings[i].gameObject.SetActive(show);
                if(!show)continue;
                rings[i].localPosition=new Vector3(at.Value.X,ShrimpTable.Top+ShrimpTable.Over,at.Value.Y);
                ringLook[i].sharedMaterial=t.Hurt(i)?hurt:free;
            }
            for(int k=0;k<ShrimpTable.Most;k++)
            {
                var s=t.Strays[k];var one=s.Crab?crabs[k]:fish[k];
                crabs[k].gameObject.SetActive(s.On && s.Crab);fish[k].gameObject.SetActive(s.On && !s.Crab);
                if(!s.On){seen[k]=false;continue;}
                var spot=s.At;
                if(s.Seat==me && me>=0 && Hand(me) is System.Numerics.Vector2 mine)spot=mine;
                float up=s.Seat>=0?.12f:s.Air>0?.25f:.05f; // Above the table: in a hand, in flight, or on the shrimp.
                var at=new Vector3(spot.X,ShrimpTable.Top+up,spot.Y);
                var way=Quaternion.Euler(0,s.Yaw*Mathf.Rad2Deg,0);
                bool jump=!seen[k] || (one.localPosition-at).sqrMagnitude>1; // Another box, so another animal.
                one.localPosition=jump?at:Vector3.Lerp(one.localPosition,at,near);
                one.localRotation=jump?way:Quaternion.Slerp(one.localRotation,way,near);
                seen[k]=true;
            }
        }

        // Builds one mesh out of round tubes. Every size is in metres.
        internal sealed class Shape
        {
            // The ring that shows where a hand is.
            public static Mesh Ring()
            {
                var loop=new Shape();var way=new Vector3[25];
                for(int i=0;i<way.Length;i++)way[i]=new Vector3(.075f*Mathf.Cos(i*Mathf.PI/12),0,.075f*Mathf.Sin(i*Mathf.PI/12));
                loop.Tube(way,_=>.006f,5);return loop.Finish("Hand ring");
            }
            readonly List<Vector3> points=new List<Vector3>();
            readonly List<int> corners=new List<int>();
            // way: middle line, at least two points. radius: thickness at a share of the way, 0 to 1. sides: corners of a ring. flat: height against width.
            public void Tube(Vector3[] way,System.Func<float,float> radius,int sides,float flat=1)
            {
                int first=points.Count;
                for(int i=0;i<way.Length;i++)
                {
                    var along=(way[Mathf.Min(i+1,way.Length-1)]-way[Mathf.Max(i-1,0)]).normalized;
                    var side=Mathf.Abs(along.y)>.95f?Vector3.right:Vector3.Cross(Vector3.up,along).normalized;
                    var up=Vector3.Cross(along,side); // side, up and along are at right angles, so the faces below point outward.
                    float r=radius(i/(way.Length-1f));
                    for(int j=0;j<sides;j++)
                    {
                        float a=j*2*Mathf.PI/sides;
                        points.Add(way[i]+side*(r*Mathf.Cos(a))+up*(r*flat*Mathf.Sin(a)));
                    }
                }
                for(int i=0;i<way.Length-1;i++)
                    for(int j=0;j<sides;j++)
                    {
                        int a=first+i*sides+j,b=first+i*sides+(j+1)%sides,c=a+sides,d=b+sides;
                        corners.AddRange(new[]{a,b,c,b,d,c});
                    }
            }
            static Vector3[] Line(Vector3 a,Vector3 b)=>new[]{a,b};
            // One curled shrimp lying on its side. at: its middle. turn: degrees about the vertical.
            public void Shrimp(Vector3 at,float turn)
            {
                var spin=Quaternion.Euler(0,turn,0);
                Vector3 Bend(float a,float r)=>at+spin*new Vector3(r*Mathf.Cos(a),0,r*Mathf.Sin(a)); // On the curl of its back.
                var back=new Vector3[8];
                for(int i=0;i<back.Length;i++)back[i]=Bend(i*.5f,.034f);
                Tube(back,u=>.0125f*Mathf.Sin(Mathf.PI*Mathf.Clamp(.12f+.62f*(1-u)+.12f,0,1)),6); // Thick at the head, thin at the tail.
                Tube(Line(back[7],Bend(4.1f,.036f)),u=>.004f+.009f*u,6,.25f);  // Tail fan.
                for(int s=-1;s<=1;s+=2)Tube(Line(back[0],Bend(-1.1f,.05f+.012f*s)),u=>.0012f*(1-.8f*u),3); // Feelers.
                for(int i=1;i<5;i++)Tube(Line(back[i],Bend(i*.5f,.012f)),u=>.0018f*(1-.6f*u),3);          // Legs.
            }
            // One crab with its claws toward +Z. legs: pairs of walking legs, 4, or 3 on a king crab.
            public void Crab(int legs=4)
            {
                var back=new Vector3[9];
                for(int i=0;i<back.Length;i++)back[i]=new Vector3((i-4)*.021f,.03f,-.012f*Mathf.Abs(i-4)*.5f);
                Tube(back,u=>.012f+.05f*Mathf.Sqrt(Mathf.Max(0,1-(2*u-1)*(2*u-1))),10,.42f); // Shell, wider than long.
                for(int s=-1;s<=1;s+=2)
                {
                    var elbow=new Vector3(.125f*s,.04f,.05f);var wrist=new Vector3(.075f*s,.045f,.105f);
                    Tube(new[]{new Vector3(.06f*s,.03f,.025f),elbow,wrist},_=>.012f,6);
                    Tube(new[]{wrist,new Vector3(.062f*s,.045f,.135f),new Vector3(.05f*s,.045f,.175f)},u=>.008f+.018f*Mathf.Sin(Mathf.PI*Mathf.Min(1,u*.8f+.15f)),7,.7f); // Fixed half of the claw.
                    Tube(new[]{new Vector3(.055f*s,.047f,.13f),new Vector3(.03f*s,.047f,.15f),new Vector3(.036f*s,.047f,.178f)},u=>.008f*(1-.7f*u),5);                   // Moving half.
                    for(int i=0;i<legs;i++)
                    {
                        float z=.015f-.028f*i;
                        Tube(new[]{new Vector3(.06f*s,.028f,z),new Vector3((.13f+.008f*(i%2))*s,.055f,z-.015f*i),new Vector3(.175f*s,.002f,z-.03f*i)},u=>.0075f*(1-.75f*u),5);
                    }
                    Tube(Line(new Vector3(.018f*s,.045f,.04f),new Vector3(.02f*s,.062f,.052f)),_=>.004f,5); // Eyes.
                }
            }
            public Mesh Finish(string name)
            {
                var mesh=new Mesh{name=name};
                mesh.SetVertices(points);mesh.SetTriangles(corners,0);mesh.RecalculateNormals();mesh.RecalculateBounds();mesh.UploadMeshData(true);
                return mesh;
            }
        }
    }
}
