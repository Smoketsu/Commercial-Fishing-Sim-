using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Three sharks circling the net. Presentation only: where a fin is never decides anything, so players may see
    // them at slightly different places on the same circle.
    // shortcut: bodies and fins are simple shapes, until the detailed shark model is made.
    sealed class SharkView
    {
        const int Pack=3;               // Sharks shown.
        const float Far=42;             // Circle when the warning starts, and where they vanish, metres.
        const float Near=6;             // Circle at the end of the warning, metres.
        const float Biting=5;           // Circle during the attack, metres.
        const float Pace=3.2f;          // Swimming speed, metres per second.
        const float Shallow=.3f;        // Depth of the body with the fin showing, metres.
        const float Deep=3;             // Depth when hidden or passing under the boat, metres.

        readonly Transform hull,root;   // Drawn hull, and the parent of the sharks.
        readonly Transform[] bodies=new Transform[Pack],tails=new Transform[Pack]; // Nose points along +Z.
        readonly Transform[] foams=new Transform[Pack];     // White water round each fin, lying on the surface.
        readonly float[] depth=new float[Pack];             // Depth of each body now, metres.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly Mesh fin;              // One solid swept-back fin, 1 m high and 1 m long at its root.
        Vector3 centre;                 // Middle of the circle, world metres.
        float radius=Far;               // Circle now, metres.
        float turn;                     // Place round the circle, radians.
        float lunge;                    // Seconds left of the dash at the net after a bite.
        int losses;                     // Bites already shown.

        public SharkView(ShipView ship)
        {
            hull=ship.hull;
            root=NetRigView.Group(hull,"Sharks",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            var back=NetRigView.Paint(paints,lit,"Shark back",new Color(.24f,.28f,.31f),0);
            var belly=NetRigView.Paint(paints,lit,"Shark belly",new Color(.62f,.65f,.64f),0);
            var foam=NetRigView.Paint(paints,lit,"Shark foam",new Color(.86f,.92f,.92f),0);
            Glow(back,.02f);Glow(foam,.06f); // Both would be as black as the water in a dark sea.
            // Front, rear left, rear right and tip. Corners are repeated so each side is flat.
            Vector3 a=new Vector3(0,0,.5f),b=new Vector3(-.07f,0,-.5f),c=new Vector3(.07f,0,-.5f),d=new Vector3(0,1,-.62f);
            fin=new Mesh{name="Shark fin",vertices=new[]{a,b,d, a,d,c, b,c,d, a,c,b},triangles=new[]{0,2,1,3,5,4,6,8,7,9,11,10}};
            fin.RecalculateNormals();fin.RecalculateBounds();
            for(int i=0;i<Pack;i++)
            {
                var body=bodies[i]=NetRigView.Group(root,"Shark "+(i+1),Vector3.zero);
                NetRigView.Part(body,PrimitiveType.Sphere,back,Vector3.zero,new Vector3(.62f,.6f,2.7f));
                NetRigView.Part(body,PrimitiveType.Sphere,belly,Vector3.down*.05f,new Vector3(.58f,.54f,2.6f));
                Fin(body,back,new Vector3(0,.24f,.1f),Quaternion.identity,new Vector3(1,.68f,.62f));
                Fin(body,back,new Vector3(-.2f,-.08f,.45f),Quaternion.Euler(0,0,108),new Vector3(1,.7f,.45f));
                Fin(body,back,new Vector3(.2f,-.08f,.45f),Quaternion.Euler(0,0,-108),new Vector3(1,.7f,.45f));
                var tail=tails[i]=NetRigView.Group(body,"Tail",new Vector3(0,.02f,-1.2f));
                Fin(tail,back,new Vector3(0,0,-.12f),Quaternion.Euler(-28,0,0),new Vector3(1,.74f,.34f));
                Fin(tail,back,new Vector3(0,0,-.12f),Quaternion.Euler(28,0,180),new Vector3(1,.42f,.3f));
                // A collar at the fin and two streaks trailing apart behind it.
                foams[i]=NetRigView.Group(root,"Foam "+(i+1),Vector3.zero);
                NetRigView.Part(foams[i],PrimitiveType.Sphere,foam,Vector3.forward*.1f,new Vector3(.34f,.12f,.9f));
                for(int side=-1;side<=1;side+=2)
                    NetRigView.Part(foams[i],PrimitiveType.Sphere,foam,new Vector3(side*.32f,0,-.8f),new Vector3(.17f,.09f,1.9f))
                        .localRotation=Quaternion.Euler(0,-side*16,0);
                depth[i]=Deep;
            }
        }
        // light: least brightness on screen, 0 to 1, whatever the exposure. Too little to see by day.
        static void Glow(Material paint,float light)
        {
            if(!paint.HasProperty("_EmissiveExposureWeight"))return;
            paint.SetFloat("_EmissiveExposureWeight",0);
            paint.SetVector("_EmissiveColor",new Vector4(light,light,light,1));
        }
        // Place for the label: the showing fin nearest the middle of the view, world metres. False when none shows.
        public bool Spot(Transform eye,out Vector3 point)
        {
            point=default;
            float best=-2; // Cosine of the angle from the middle of the view. Higher is nearer to it.
            if(!root.gameObject.activeSelf)return false;
            foreach(var foam in foams)
            {
                float facing=Vector3.Dot(eye.forward,(foam.position-eye.position).normalized);
                if(!foam.gameObject.activeSelf || facing<=best)continue;
                best=facing;point=foam.position+Vector3.up;
            }
            return best>-2;
        }
        void Fin(Transform parent,Material paint,Vector3 at,Quaternion facing,Vector3 size)
        {
            var t=NetRigView.Group(parent,"Fin",at);
            t.localRotation=facing;t.localScale=size;
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=fin;
            t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=paint;
        }
        public void Hide(){if(root)root.gameObject.SetActive(false);}
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            Object.Destroy(fin);
            foreach(var m in paints)Object.Destroy(m);
        }

        // t: today's threat. left: ticks left of its stage. net: middle of the net, world metres.
        // wet: the net is in the water. Without it they stay round the last place.
        public void Show(Threat t,float left,Vector3 net,bool wet,Ocean ocean)
        {
            bool here=t.Stage==ThreatStage.Warning || t.Stage==ThreatStage.Attack;
            bool shown=root.gameObject.activeSelf;
            if(!here && (!shown || radius>=Far)){Hide();radius=Far;losses=0;return;}
            if(!shown){root.gameObject.SetActive(true);centre=net;}
            float dt=Time.deltaTime;
            if(wet)centre=Vector3.MoveTowards(centre,net,dt*8);
            float goal=!here?Far:t.Stage==ThreatStage.Attack?Biting:Mathf.Lerp(Near,Far,left/Threat.Warning); // Circle to reach.
            radius=Mathf.MoveTowards(radius,goal,dt*6);
            turn+=dt*Pace/Mathf.Max(radius,Biting);
            if(t.Losses>losses)lunge=1.2f;
            losses=t.Losses;lunge=Mathf.Max(0,lunge-dt);
            for(int i=0;i<Pack;i++)
            {
                float angle=turn+i*2.2f,reach=radius*(1+.14f*(i-1)); // Uneven gaps look alive.
                if(i==t.Losses%Pack)reach*=1-.75f*Mathf.Sin(Mathf.PI*lunge/1.2f);
                var p=centre+new Vector3(Mathf.Cos(angle),0,Mathf.Sin(angle))*reach;
                var deck=hull.InverseTransformPoint(p);
                bool under=Mathf.Abs(deck.x)<3.6f && Mathf.Abs(deck.z)<8; // It would swim through the boat.
                depth[i]=Mathf.MoveTowards(depth[i],under || !here?Deep:Shallow,dt*1.6f);
                p.y=ocean.DisplayPlane(p.N(),out var slope);
                foams[i].gameObject.SetActive(depth[i]<.6f); // The fin's tip is .9 m above the body.
                foams[i].SetPositionAndRotation(p,Quaternion.FromToRotation(Vector3.up,slope)*Quaternion.Euler(0,-angle*Mathf.Rad2Deg,0));
                p.y-=depth[i];
                float beat=Time.time*(t.Stage==ThreatStage.Attack?9:5)+i*2; // Phase of the tail stroke.
                bodies[i].SetPositionAndRotation(p,Quaternion.Euler(0,-angle*Mathf.Rad2Deg+4*Mathf.Sin(beat),0));
                tails[i].localRotation=Quaternion.Euler(0,-22*Mathf.Sin(beat-.8f),0);
            }
        }
    }
}
