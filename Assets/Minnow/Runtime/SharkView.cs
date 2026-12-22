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
        const float Shallow=.5f;        // Depth of the body with the fin showing, metres.
        const float Deep=3;             // Depth when hidden or passing under the boat, metres.
        const float Cut=.8f;            // Depth at which the fin is well under, metres. Its tip is 1.14 m above the body.
        // Rows of the white water, front to back: metres behind the fin, half width in metres, and thickness of the foam.
        static readonly float[] Back={-.9f,-.4f,.2f,1,2,3.4f,5},Half={.12f,.38f,.5f,.55f,.6f,.7f,.8f},Froth={0,1.2f,1.6f,1.3f,.9f,.45f,0};

        readonly Transform hull,root;   // Drawn hull, and the parent of the sharks.
        readonly Transform[] bodies=new Transform[Pack],tails=new Transform[Pack]; // Nose points along +Z.
        readonly float[] depth=new float[Pack];             // Depth of each body now, metres.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly Mesh fin;              // One solid swept-back fin, 1 m high and 1 m long at its root.
        readonly Mesh wash;             // White water of all three, three points across each row, in world metres.
        readonly GameObject sheet;      // Draws it with the boat's own foam. Stays at the world's origin.
        readonly Vector3[] points=new Vector3[Pack*21];     // Corners of the wash, world metres.
        readonly Vector4[] looks=new Vector4[Pack*21];      // For SailingFoam.shader: across -1 to 1, age in seconds, thickness, 1 = fresh trail.
        readonly Vector3[] fins=new Vector3[Pack];          // Where each fin meets the water, world metres.
        Vector3 centre;                 // Middle of the circle, world metres.
        float radius=Far;               // Circle now, metres.
        float turn;                     // Place round the circle, radians.
        float lunge;                    // Seconds left of the dash at the net after a bite.
        int losses;                     // Bites already shown.

        public SharkView(ShipView ship,Ocean ocean)
        {
            hull=ship.hull;
            root=NetRigView.Group(hull,"Sharks",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            var back=NetRigView.Paint(paints,lit,"Shark back",new Color(.15f,.18f,.2f),0);
            var belly=NetRigView.Paint(paints,lit,"Shark belly",new Color(.62f,.65f,.64f),0);
            var blade=NetRigView.Paint(paints,lit,"Shark back fin",new Color(.5f,.55f,.58f),0); // The part above water.
            if(blade.HasProperty("_EmissiveExposureWeight"))
            {
                // Least brightness on screen, whatever the exposure. Without it the fin is as black as a dark sea.
                blade.SetFloat("_EmissiveExposureWeight",0);
                blade.SetVector("_EmissiveColor",new Vector4(.07f,.077f,.08f,1));
            }
            // Front, rear left, rear right and tip. Corners are repeated so each side is flat.
            Vector3 a=new Vector3(0,0,.5f),b=new Vector3(-.07f,0,-.5f),c=new Vector3(.07f,0,-.5f),d=new Vector3(0,1,-.62f);
            fin=new Mesh{name="Shark fin",vertices=new[]{a,b,d, a,d,c, b,c,d, a,c,b},triangles=new[]{0,2,1,3,5,4,6,8,7,9,11,10}};
            fin.RecalculateNormals();fin.RecalculateBounds();
            for(int i=0;i<Pack;i++)
            {
                var body=bodies[i]=NetRigView.Group(root,"Shark "+(i+1),Vector3.zero);
                NetRigView.Part(body,PrimitiveType.Sphere,back,Vector3.zero,new Vector3(.62f,.52f,2.7f));
                NetRigView.Part(body,PrimitiveType.Sphere,belly,Vector3.down*.05f,new Vector3(.58f,.46f,2.6f));
                Fin(body,blade,new Vector3(0,.24f,.1f),Quaternion.identity,new Vector3(1.1f,.9f,.75f));
                Fin(body,back,new Vector3(-.2f,-.08f,.45f),Quaternion.Euler(0,0,108),new Vector3(1,.7f,.45f));
                Fin(body,back,new Vector3(.2f,-.08f,.45f),Quaternion.Euler(0,0,-108),new Vector3(1,.7f,.45f));
                var tail=tails[i]=NetRigView.Group(body,"Tail",new Vector3(0,.02f,-1.2f));
                Fin(tail,back,new Vector3(0,0,-.12f),Quaternion.Euler(-28,0,0),new Vector3(1,.74f,.34f));
                Fin(tail,back,new Vector3(0,0,-.12f),Quaternion.Euler(28,0,180),new Vector3(1,.42f,.3f));
                depth[i]=Deep;
            }
            wash=new Mesh{name="Shark wash"};wash.MarkDynamic();
            var corners=new List<int>();
            for(int n=0;n<points.Length;n++)
                if(n%3<2 && n%21<18)corners.AddRange(new[]{n,n+1,n+3, n+3,n+1,n+4});
            wash.vertices=points;wash.SetUVs(0,looks);wash.SetTriangles(corners,0);
            sheet=new GameObject("Shark wash",typeof(MeshFilter),typeof(MeshRenderer));
            sheet.GetComponent<MeshFilter>().sharedMesh=wash;
            var draw=sheet.GetComponent<MeshRenderer>();
            draw.sharedMaterial=ocean.contact?ocean.contact.Foam:null;
            draw.enabled=draw.sharedMaterial;
            draw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;draw.receiveShadows=false;
            Hide();
        }
        // White water of shark i, bent along its circle. angle: its place there, radians. reach: the circle, metres.
        void Wash(int i,float angle,float reach,Ocean ocean)
        {
            float strength=Mathf.Clamp01((1-depth[i])/.5f); // Fades as the fin goes under.
            for(int row=0;row<Back.Length;row++)
            {
                float a=angle-Back[row]/Mathf.Max(reach,2);
                var side=new Vector3(Mathf.Cos(a),0,Mathf.Sin(a)); // Outward from the circle.
                var p=centre+side*reach;
                if(strength>0)
                {
                    p.y=ocean.DisplayPlane(p.N(),out var slope)+.042f; // Clear of the sea, like the boat's wash.
                    side.y=-Vector3.Dot(slope,side)/slope.y;           // Lies on the wave.
                }
                for(int across=-1;across<=1;across++)
                {
                    int n=i*21+row*3+across+1;
                    points[n]=p+side*(across*Half[row]);
                    looks[n]=new Vector4(across,.2f+(Back[row]-Back[0])/Pace,strength*Froth[row],1);
                }
            }
        }
        // Place for the label: the showing fin nearest the middle of the view, world metres. False when none shows.
        public bool Spot(Transform eye,out Vector3 point)
        {
            point=default;
            float best=-2; // Cosine of the angle from the middle of the view. Higher is nearer to it.
            if(!root.gameObject.activeSelf)return false;
            for(int i=0;i<Pack;i++)
            {
                float facing=Vector3.Dot(eye.forward,(fins[i]-eye.position).normalized);
                if(depth[i]>Cut || facing<=best)continue;
                best=facing;point=fins[i]+Vector3.up;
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
        // Out of sight. The next visit starts from far away again.
        public void Hide()
        {
            if(root)root.gameObject.SetActive(false);
            if(sheet)sheet.SetActive(false);
            radius=Far;lunge=0;
            for(int i=0;i<Pack;i++)depth[i]=Deep;
        }
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            Object.Destroy(sheet);Object.Destroy(wash);
            Object.Destroy(fin);
            foreach(var m in paints)Object.Destroy(m);
        }

        // t: today's threat. left: ticks left of its stage. net: middle of the net, world metres.
        // wet: the net is in the water. Without it they stay round the last place.
        public void Show(Threat t,float left,Vector3 net,bool wet,Ocean ocean)
        {
            bool here=t.Stage==ThreatStage.Warning || t.Stage==ThreatStage.Attack;
            bool shown=root.gameObject.activeSelf;
            if(!here && (!shown || radius>=Far)){Hide();return;}
            if(!shown){root.gameObject.SetActive(true);sheet.SetActive(true);centre=net;losses=t.Losses;}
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
                fins[i]=p;
                p.y-=depth[i];
                float beat=Time.time*(t.Stage==ThreatStage.Attack?9:5)+i*2; // Phase of the tail stroke.
                bodies[i].SetPositionAndRotation(p,Quaternion.FromToRotation(Vector3.up,slope)*Quaternion.Euler(0,-angle*Mathf.Rad2Deg+4*Mathf.Sin(beat),0));
                tails[i].localRotation=Quaternion.Euler(0,-22*Mathf.Sin(beat-.8f),0);
                Wash(i,angle,reach,ocean);
            }
            wash.SetVertices(points);wash.SetUVs(0,looks);wash.RecalculateBounds();
        }
    }
}
