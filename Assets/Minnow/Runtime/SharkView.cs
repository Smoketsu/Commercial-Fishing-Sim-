using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Three sharks circling the net. Presentation only: where a fin is never decides anything, so players may see
    // them at slightly different places on the same circle.
    sealed class SharkView
    {
        const int Pack=Threat.Pack;     // Sharks shown.
        const float Far=42;             // Circle when the warning starts, and where they vanish, metres.
        const float Near=6;             // Circle at the end of the warning, metres.
        const float Biting=5;           // Circle during the attack, metres.
        const float Pace=3.2f;          // Swimming speed, metres per second.
        const float Shallow=.36f;       // Depth of the body's middle with .26 m of fin showing, metres. The height Nate approved.
        const float Deep=3;             // Depth when hidden or passing under the boat, metres.
        const float Cut=.62f;           // Depth at which the fin is under, metres. Its tip is .62 m above the body's middle.
        const float Fore=.37f;          // How far the fin is ahead of the body's middle where it meets the water, metres.
        // Rows of the white water, front to back: metres behind the fin, half width in metres, and thickness of the foam.
        static readonly float[] Back={-.9f,-.4f,.2f,1,2,3.4f,5},Half={.12f,.38f,.5f,.55f,.6f,.7f,.8f},Froth={0,1.2f,1.6f,1.3f,.9f,.45f,0};

        readonly Transform hull,root;   // Drawn hull, and the parent of the sharks.
        readonly Transform[] bodies=new Transform[Pack],tails=new Transform[Pack]; // Nose points along +Z.
        readonly float[] depth=new float[Pack];             // Depth of each body now, metres.
        readonly Quaternion rest;       // How the model's tail is turned when straight, seen from its body.
        readonly Material skin;         // Shared by all three. Destroyed with the view.
        readonly Mesh wash;             // White water of all three, three points across each row, in world metres.
        readonly GameObject sheet;      // Draws it with the boat's own foam. Stays at the world's origin.
        readonly Vector3[] points=new Vector3[Pack*21];     // Corners of the wash, world metres.
        readonly Vector4[] looks=new Vector4[Pack*21];      // For SailingFoam.shader: across -1 to 1, age in seconds, thickness, 1 = fresh trail.
        readonly Vector3[] fins=new Vector3[Pack];          // Where each fin meets the water, world metres.
        readonly float[] fled=new float[Pack];              // How far a shark that the harpoon drove off has swum out from the circle, metres.
        Vector3 centre;                 // Middle of the circle, world metres.
        float radius=Far;               // Circle now, metres.
        float turn;                     // Place round the circle, radians.
        float lunge;                    // Seconds left of the dash at the net after a bite.
        int losses;                     // Bites already shown.

        public SharkView(ShipView ship,Ocean ocean)
        {
            hull=ship.hull;
            root=NetRigView.Group(hull,"Sharks",Vector3.zero);
            for(int i=0;i<Pack;i++)
            {
                var body=bodies[i]=NetRigView.Group(root,"Shark "+(i+1),Vector3.zero);
                var model=ship.AddGear("Porbeagle",body,Vector3.down*.432f); // Its base is .432 m below its middle.
                if(model)
                {
                    foreach(var part in model.GetComponentsInChildren<Renderer>())
                    {
                        if(!skin)skin=Skin(part.sharedMaterial);
                        part.sharedMaterial=skin;
                    }
                    tails[i]=model.Find("Tail");
                    if(tails[i])rest=Quaternion.Inverse(body.rotation)*tails[i].rotation;
                }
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
            float strength=Mathf.Clamp01((Cut-depth[i])/(Cut-Shallow)); // Fades as the fin goes under.
            for(int row=0;row<Back.Length;row++)
            {
                float a=angle+(Fore-Back[row])/Mathf.Max(reach,2);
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
        // Place for the label: the showing fin nearest the middle of the view that the boat does not hide, world metres. False when there is none.
        public bool Spot(Transform eye,out Vector3 point)
        {
            point=default;
            float best=-2; // Cosine of the angle from the middle of the view. Higher is nearer to it.
            if(!root.gameObject.activeSelf)return false;
            V from=hull.InverseTransformPoint(eye.position).N();  // The eye, deck metres.
            for(int i=0;i<Pack;i++)
            {
                float facing=Vector3.Dot(eye.forward,(fins[i]-eye.position).normalized);
                if(depth[i]>=Cut || facing<=best || SharkHarpoon.Clear(from,hull.InverseTransformPoint(fins[i]+Vector3.up*.26f).N()-from)<1)continue; // .26: the fin's top, metres above the water.
                best=facing;point=fins[i]+Vector3.up*.6f;
            }
            return best>-2;
        }
        // A copy of the model's material with a least brightness on screen, whatever the exposure. Without it the fin is as
        // black as a dark sea.
        static Material Skin(Material model)
        {
            var m=new Material(model);
            if(m.HasProperty("_EmissiveExposureWeight"))
            {
                m.SetFloat("_EmissiveExposureWeight",0);
                m.SetVector("_EmissiveColor",new Vector4(.036f,.039f,.04f,1));
            }
            return m;
        }
        // Out of sight. The next visit starts from far away again.
        public void Hide()
        {
            if(root)root.gameObject.SetActive(false);
            if(sheet)sheet.SetActive(false);
            radius=Far;lunge=0;
            for(int i=0;i<Pack;i++){depth[i]=Deep;fled[i]=0;}
        }
        // The shark a throw hits, -1 for a miss, or SharkHarpoon.Blocked when the boat stops it. eye: the thrower's camera. t: today's threat.
        public int Hit(Threat t,Transform eye)
        {
            int best=-1;float least=float.MaxValue; // The nearest one, and how far off, metres.
            V from=hull.InverseTransformPoint(eye.position).N(),look=hull.InverseTransformDirection(eye.forward).N();
            for(int i=0;i<Pack;i++)
            {
                V fin=hull.InverseTransformPoint(fins[i]).N();float far=V.Distance(fin,from);
                if(!root.gameObject.activeSelf || t.Driven(i) || depth[i]>=Cut || far>=least || !SharkHarpoon.Hits(fin,from,look))continue;
                best=i;least=far;
            }
            return best<0 && SharkHarpoon.Clear(from,look*SharkHarpoon.Reach)<1?SharkHarpoon.Blocked:best;
        }
        // Where the fin of shark i meets the water, world metres.
        public Vector3 Fin(int i)=>fins[i];
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            Object.Destroy(sheet);Object.Destroy(wash);
            Object.Destroy(skin);
        }

        // t: today's threat. left: ticks left of its stage. net: middle of the net, world metres.
        // wet: the net is in the water. Without it they stay round the last place.
        // struck: the shark a harpoon is still flying at, or -1. It turns away once it is hit.
        public void Show(Threat t,float left,Vector3 net,bool wet,Ocean ocean,int struck)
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
            int biter=t.Losses%Pack;    // The shark that dashes at the net, one that is still here.
            for(int k=1;k<Pack && t.Driven(biter);k++)biter=(biter+1)%Pack;
            for(int i=0;i<Pack;i++)
            {
                float angle=turn+i*2.2f,reach=radius*(1+.14f*(i-1)); // Uneven gaps look alive.
                bool stays=!t.Driven(i) || i==struck;
                if(!t.Driven(i))fled[i]=0;                  // Also at the start of a new visit.
                if(!stays)reach+=fled[i]+=dt*6;
                if(i==biter)reach*=1-.75f*Mathf.Sin(Mathf.PI*lunge/1.2f);
                var p=centre+new Vector3(Mathf.Cos(angle),0,Mathf.Sin(angle))*reach;
                var deck=hull.InverseTransformPoint(p);
                bool under=Mathf.Abs(deck.x)<3.6f && Mathf.Abs(deck.z)<8; // It would swim through the boat.
                depth[i]=Mathf.MoveTowards(depth[i],i==struck?Shallow:under || !here || !stays?Deep:Shallow,dt*1.6f);
                p.y=ocean.DisplayPlane(p.N(),out var slope);
                var sea=p; // The water above the body's middle.
                p.y-=depth[i];
                float beat=Time.time*(t.Stage==ThreatStage.Attack?9:5)+i*2; // Phase of the tail stroke.
                bodies[i].SetPositionAndRotation(p,Quaternion.FromToRotation(Vector3.up,slope)*Quaternion.Euler(0,-angle*Mathf.Rad2Deg+4*Mathf.Sin(beat),0));
                fins[i]=sea+bodies[i].forward*Fore;
                // Turned about the body's upright axis. The model's hinge is good for 25 degrees each way.
                if(tails[i])tails[i].rotation=bodies[i].rotation*Quaternion.Euler(0,-22*Mathf.Sin(beat-.8f),0)*rest;
                Wash(i,angle,reach,ocean);
            }
            wash.SetVertices(points);wash.SetUVs(0,looks);wash.RecalculateBounds();
        }
    }
}
