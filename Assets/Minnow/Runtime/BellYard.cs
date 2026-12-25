using System.Collections.Generic;
using UnityEngine;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class BellPractice
    {
        public Material[] portSurfaces;
        public GameObject pier; // Prefab with the detailed front of the pier, or null in older scenes. See BellBuilder.Pier.
        Material Finish(string paint)
        {
            string key="Bell/"+paint;
            if(paints.TryGetValue(key,out var cached))return cached;
            int i=System.Array.IndexOf(BellFinish.Kinds,BellFinish.Key(paint));
            if(i<0||portSurfaces==null||i>=portSurfaces.Length||!portSurfaces[i])
            {
                var flat=Paint(paint);
                if(paint=="FFD588")flat.SetColor("_EmissiveColor",new Color(2900,1310,410));
                if(paint=="203846")flat.SetFloat("_Smoothness",.86f);
                return flat;
            }
            var m=new Material(portSurfaces[i]);
            ColorUtility.TryParseHtmlString("#"+paint,out var tint);
            m.SetColor("_BaseColor",tint);
            return paints[key]=m;
        }
        static void MapSurface(Mesh mesh,Vector3[] points,string paint,bool world)
        {
            var uv=new Vector2[points.Length];
            Vector3 offset=world?P(0,0).U():Vector3.zero;
            for(int i=0;i<points.Length;i+=3)
            {
                var n=Vector3.Cross(points[i+1]-points[i],points[i+2]-points[i]);
                for(int j=i;j<i+3;j++)
                {
                    var p=points[j]-offset;
                    var q=BellFinish.Project(new V(p.x,p.y,p.z),new V(n.x,n.y,n.z),paint);
                    uv[j]=new Vector2(q.X,q.Y);
                }
            }
            mesh.uv=uv;mesh.RecalculateNormals();mesh.RecalculateTangents();
        }
        Transform lifted,trolley; // The tub on the crane and the ice cart, parts of that prefab.
        CrewCloset closet; // Crew models for the workers, or null for the simple ones.
        readonly DockHand[] hands=new DockHand[BellShift.Workers];
        readonly BellShift.Body[] bodies=new BellShift.Body[BellShift.Workers];
        readonly BellShift.Piece[] rig=new BellShift.Piece[BellShift.Limit];
        Vector3[] corners;
        Vector3[] posed;
        int[] owners;
        Mesh shiftMesh;
        MeshRenderer shiftView;
        float shiftStart;
        int soundCycle=-1;
        void StartShift(Transform pier)
        {
            shiftStart=Time.time;
            int count=BellShift.Sample(0,rig);
            var batches=new Dictionary<string,List<int>>();
            var template=new List<Vector3>();var parent=new List<int>();
            for(int i=0;i<count;i++)
            {
                var part=rig[i];
                if(!batches.TryGetValue(part.Paint,out var indices))batches[part.Paint]=indices=new List<int>();
                int sides=part.Round?10:4;
                Vector3 Rim(int j,float y)
                {
                    float a=(j+(part.Round?0:.5f))*2*Mathf.PI/sides;
                    float r=part.Round?.5f:.70710678f;
                    return new Vector3(r*Mathf.Cos(a),y,r*Mathf.Sin(a));
                }
                void Tri(Vector3 a,Vector3 b,Vector3 c)
                {
                    int k=template.Count;
                    indices.Add(k);indices.Add(k+1);indices.Add(k+2);
                    template.Add(a);template.Add(b);template.Add(c);
                    parent.Add(i);parent.Add(i);parent.Add(i);
                }
                for(int j=0;j<sides;j++)
                {
                    Vector3 a=Rim(j,-.5f),b=Rim(j+1,-.5f),c=b+Vector3.up,d=a+Vector3.up;
                    Tri(a,d,c);Tri(a,c,b);Tri(Vector3.down*.5f,a,b);Tri(Vector3.up*.5f,c,d);
                }
            }
            corners=template.ToArray();owners=parent.ToArray();posed=new Vector3[corners.Length];
            shiftMesh=new Mesh{name="Quay shift"};shiftMesh.MarkDynamic();
            shiftMesh.vertices=posed;shiftMesh.subMeshCount=batches.Count;
            var materials=new List<Material>();
            foreach(var pair in batches)
            {
                shiftMesh.SetTriangles(pair.Value,materials.Count,false);
                materials.Add(Paint(pair.Key));
            }
            var go=new GameObject("Herring landing / day shift");
            go.transform.SetParent(pier,false);
            go.AddComponent<MeshFilter>().sharedMesh=shiftMesh;
            shiftView=go.AddComponent<MeshRenderer>();shiftView.sharedMaterials=materials.ToArray();
            cart=Root("Ice trolley audio",P(198,306));
            ice=Voice(cart,"DeckAudio/Ice",92,.28f);
            var looks=new[]{DockHand.Pusher,DockHand.Signaller,DockHand.Sorter}; // In the order of BellShift's roles.
            for(int i=0;i<hands.Length;i++)hands[i]=DockHand.Hire(pier,closet,looks[i]);
            PoseShift(0);
        }
        void UpdateShift(V observer)
        {
            bool close=Inlet.Range(observer,Harbor.Berth)<285;
            if(shiftView.enabled!=close)
            {
                shiftView.enabled=close;
                if(lifted)lifted.gameObject.SetActive(close); // The tub and the cart go with their wire and worker.
                if(trolley)trolley.gameObject.SetActive(close);
            }
            if(close)PoseShift(Time.time-shiftStart);
            else
            {
                foreach(var hand in hands)hand?.Show(false);
                System.Array.Clear(modelled,0,modelled.Length);  // None is on show now.
            }
        }
        void PoseShift(float elapsed)
        {
            float t=elapsed%BellShift.Period;
            cart.position=P(BellShift.Cart(t),306).U()+Vector3.up*1.3f;
            if(lifted)lifted.localPosition=new Vector3(lifted.localPosition.x,BellShift.Tub+BellShift.Lift(t),lifted.localPosition.z);
            if(trolley)
            {
                var at=trolley.localPosition;
                float x=BellShift.Cart(t)-225,roll=x-at.x;           // East of the berth, and how far it rolls now, metres.
                trolley.localPosition=new Vector3(x,at.y,at.z);
                foreach(Transform part in trolley)
                    if(part.name.StartsWith("Wheel"))part.Rotate(Vector3.back,roll/BellShift.Wheel*Mathf.Rad2Deg,Space.World);
            }
            int cycle=(int)(elapsed/BellShift.Period);
            if(cycle!=soundCycle){soundCycle=cycle;if(t<.35f&&ice.clip)ice.Play();}
            BellShift.Sample(t,rig,bodies);
            PoseHands();
            for(int i=0;i<corners.Length;i++)
            {
                var b=rig[owners[i]];var u=corners[i];
                if(b.Who>0&&modelled[b.Who-1])u=Vector3.zero; // Shrunk to a point, so only the crew model shows.
                posed[i]=(b.Center+b.Right*u.x+b.Up*u.y+b.Forward*u.z).U();
            }
            shiftMesh.vertices=posed;shiftMesh.RecalculateNormals();shiftMesh.RecalculateBounds();
        }
        readonly bool[] modelled=new bool[BellShift.Workers]; // Whose crew model is on show.
        bool lowDetail;                                       // Low graphics.
        void PoseHands()
        {
            for(int i=0;i<hands.Length;i++)
            {
                if(hands[i]==null)continue;
                var b=bodies[i];
                bool near=modelled[i]=DockHand.Close(Vector3.Distance(eyes.transform.position,P(b.Waist.X,b.Waist.Z).U()),lowDetail,modelled[i]);
                hands[i].Show(near);
                if(!near)continue;
                Vector3 At(V chart)=>P(chart.X,chart.Z).U()+Vector3.up*chart.Y; // Chart point in the world.
                var face=Quaternion.LookRotation(b.Facing.U());
                var back=At(b.Chest)-At(b.Waist);                                // Waist to chest.
                float lean=Vector3.Angle(Vector3.up,back);
                hands[i].Take(new DockHand.Pose{Hip=At(b.Waist),Body=face*Quaternion.Euler(lean,0,0),StandingHip=BellShift.Hip,Feet=face,
                    LeftFoot=At(b.LeftFoot),RightFoot=At(b.RightFoot),LeftHand=At(b.LeftHand),RightHand=At(b.RightHand),
                    LeftHolds=b.LeftHolds,RightHolds=b.RightHolds,Look=i==2?24:-lean*.5f}); // The sorter looks at the boxes.
            }
        }
    }
}
