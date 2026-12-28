using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation only. The mover uses the matching NetGear blocks. No
    // colliders or rigid bodies on the delayed presentation hull.
    sealed class NetRigView
    {
        readonly ShipView view;
        readonly Transform hull,root,drum,roll,spindle,handle,marker,webRoot;
        readonly Transform[] feeder=new Transform[11];
        const int Corks=3;                    // Floats on each panel of the net.
        readonly Transform[] floats=new Transform[NetGear.MaxNodes*Corks],weights=new Transform[NetGear.MaxNodes];
        readonly Material iron,blue,gold,orange,white,rubber,twine,red,green;
        readonly List<Material> paints=new List<Material>();
        readonly Renderer lamp;
        readonly Transform needle;
        public WinchMotion Motion {get;private set;}
        public Vector3 LeverAxis=>handle.up;
        readonly Mesh cloth;
        const int Strands=75;                 // Drawn lines in one panel: both ropes, the side and 72 of mesh.
        // Corners of every strand, six each, and the direction each faces. used: corners filled this frame. shown: panels the triangles cover.
        readonly Vector3[] points=new Vector3[NetGear.MaxNodes*Strands*6],facing=new Vector3[NetGear.MaxNodes*Strands*6];
        int used,shown;
        readonly Vector3[] upper=new Vector3[NetGear.MaxNodes+1],lower=new Vector3[NetGear.MaxNodes+1];
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        // Shared with LineKitView. keep: list that owns the material and later destroys it.
        internal static Material Paint(List<Material> keep,Shader shader,string name,Color tint,float metal=.15f)
        {
            var m=new Material(shader){name="Rig • "+name,enableInstancing=true};
            if(m.HasProperty("_BaseColor"))m.SetColor("_BaseColor",tint);
            else m.color=tint;
            if(m.HasProperty("_Metallic"))m.SetFloat("_Metallic",metal);
            if(m.HasProperty("_Smoothness"))m.SetFloat("_Smoothness",.36f);
            keep.Add(m);return m;
        }
        internal static Transform Group(Transform parent,string name,Vector3 pos)
        {
            Transform t=new GameObject(name).transform;
            t.SetParent(parent,false);t.localPosition=pos;return t;
        }
        internal static Transform Part(Transform parent,PrimitiveType shape,Material mat,Vector3 pos,Vector3 size)
        {
            GameObject obj=GameObject.CreatePrimitive(shape);
            var col=obj.GetComponent<Collider>();
            if(col){col.enabled=false;Object.Destroy(col);}
            obj.name=mat.name;
            obj.GetComponent<Renderer>().sharedMaterial=mat;
            var t=obj.transform;t.SetParent(parent,false);t.localPosition=pos;t.localScale=size;return t;
        }
        Transform Box(Material m,Vector3 p,float x,float y,float z)=>
            Part(root,PrimitiveType.Cube,m,p,new Vector3(x,y,z));
        internal static Transform Pipe(Transform parent,Material m,Vector3 a,Vector3 b,float radius)
        {
            Vector3 d=b-a;
            var t=Part(parent,PrimitiveType.Cylinder,m,(a+b)*.5f,new Vector3(2*radius,d.magnitude*.5f,2*radius));
            t.localRotation=Quaternion.FromToRotation(Y,d);return t;
        }
        public NetRigView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=Group(hull,"Port net station",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            iron=Paint(paints,lit,"Steel",new Color(.49f,.58f,.61f),.65f);
            blue=Paint(paints,lit,"Enamel",new Color(.045f,.26f,.33f));
            gold=Paint(paints,lit,"Warning",new Color(1,.64f,.075f));
            orange=Paint(paints,lit,"Corks",new Color(1,.25f,.035f),0);
            rubber=Paint(paints,lit,"Rubber",new Color(.044f,.058f,.066f),0);
            white=Paint(paints,lit,"Tape",new Color(.96f,.95f,.76f));
            twine=Paint(paints,lit,"Web",new Color(.045f,.24f,.21f),0);
            red=Paint(paints,lit,"Stop",new Color(.93f,.038f,.02f));
            green=Paint(paints,lit,"Armed",new Color(.08f,.96f,.41f));

            Vector3 axle=new Vector3(-1.68f,.84f,-4.96f);
            view.AddGear("NetWinchFrame",root,axle-Y*axle.y);          // Its bearings sit at the axle height. Motor toward the stern.
            drum=Group(root,"Winch drum",axle);
            view.AddGear("NetDrum",drum,-Y*.365f,90);                 // Axle .365 m above the model's base, along the boat after the turn.
            roll=Group(drum,"Stowed seine",Vector3.zero);
            for(int i=0;i<13;i++)
            {
                float z=(i-6)*.035f;
                Pipe(roll,i%6==0?rubber:twine,Z*(z-.018f),Z*(z+.018f),.294f-(i%2)*.006f);
            }
            Vector3 feed=NetGear.Roller.U();
            spindle=Group(root,"Outboard roller",feed);
            view.AddGear("NetRoller",spindle,-Y*.095f,90);
            for(int s=-1;s<=1;s+=2)
            {
                Vector3 q=feed+Z*(s*.272f);
                Pipe(root,blue,q,q+X*.31f-Y*.61f,.052f);
                Pipe(root,gold,q-Z*.026f,q+Z*.026f,.145f);
            }
            // The hanging span narrows into the drum just above the gunwale.
            for(int j=-5;j<=5;j++)
            {
                Vector3 lip=feed+Y*.106f+Z*(j*.042f);
                feeder[j+5]=Pipe(root,j==-5 || j==5 ? gold:twine,lip,axle+Y*.273f+Z*(j*.041f),.024f);
            }

            Vector3 pivot=NetGear.Lever.U();
            var stand=view.AddGear("NetControlStand",root,pivot-Y*pivot.y,90); // Slot along the lever's swing, stop button toward the crew.
            if(stand)stand.localScale=new Vector3(1,1.073f,1);        // Its sloping plate, stretched up to the lever's 1.08 m pivot.
            handle=Group(root,"Winch lever",pivot);
            var lever=view.AddGear("NetLever",root,pivot);            // The mounting plate, which stays on the stand.
            if(lever)
            {
                lever.Find("Stick").SetParent(handle,true);           // The boot, shaft and grip, which swing.
                lever.localRotation=Quaternion.Euler(0,0,-5.4f);      // The stand's slope, so the mounting plate lies flat on it.
            }
            Pipe(root,iron,pivot-Z*.23f-X*.12f+Y*.067f,pivot-Z*.23f+X*.12f+Y*.067f,.024f);
            Pipe(root,iron,pivot-Z*.23f-Y*.06f,pivot-Z*.23f+Y*.067f,.025f);
            Box(blue,pivot-Z*.18f-Y*.06f,.17f,.04f,.15f);
            lamp=Box(gold,pivot-Z*.112f-Y*.035f,.19f,.04f,.046f).GetComponent<Renderer>();

            // Load indicator on the fixed drum guard, facing inboard.
            var dial=Group(root,"Line pull",axle+Z*.37f+Y*.37f);
            dial.localRotation=Quaternion.Euler(0,58,0);
            Pipe(dial,iron,-Z*.035f,Vector3.zero,.135f);
            Pipe(dial,rubber,Vector3.zero,Z*.006f,.122f);
            for(int j=0;j<=10;j++)
            {
                Vector3 radial=Quaternion.AngleAxis(110-j*22,Z)*Y;
                Pipe(dial,j>=7?red:j>=5?gold:white,radial*.086f+Z*.01f,radial*.11f+Z*.01f,.007f);
            }
            needle=Group(dial,"Load needle",Z*.021f);
            Pipe(needle,orange,-Y*.021f,Y*.093f,.008f);
            Pipe(root,blue,axle+Z*.331f+Y*.16f,dial.localPosition-Z*.02f,.028f);

            Vector3 foot=new Vector3(-2.1f,0,-4.2f);
            Vector3 head=foot+Y*2.61f,tip=head+X*.32f+Z*.71f;
            view.AddGear("NetBoom",root,foot,Mathf.Atan2(.32f,.71f)*Mathf.Rad2Deg); // Arm turned to reach the tip.
            Pipe(root,rubber,tip,tip-Y*.53f,.014f);
            Pipe(root,iron,tip-Y*.51f,tip-Y*.64f,.037f);
            var well=view.AddGear("LandingWell",root,new Vector3(-1.78f,0,-3.49f),90); // Its two outlets toward the crew.
            var worn=iron;                                            // The gates' paint: a chipped green part of the well's own picture.
            if(well)
            {
                worn=new Material(well.GetComponentInChildren<Renderer>().sharedMaterial){name="Rig • Well gate"};paints.Add(worn);
                worn.SetTextureScale("_BaseColorMap",new Vector2(.19f,.16f));worn.SetTextureOffset("_BaseColorMap",new Vector2(.505f,.73f)); // HDRP moves its other maps along.
            }
            for(int side=-1;side<=1;side+=2) // A closed gate in the guides of each, so that the fish inside have something to lean on. WellPile's front wall is there too.
            {
                Vector3 gate=new Vector3(-1.4755f,.57f,-3.49f+side*.17f); // Its middle, in the slot between the well's front and the guides.
                Box(worn,gate,.007f,.264f,.266f);
                Box(iron,gate+Y*.1f+X*.012f,.02f,.018f,.1f);          // Its grip.
            }
            webRoot=Group(root,"Wet net",Vector3.zero);
            cloth=new Mesh{name="Seine and leadline"};cloth.MarkDynamic();
            webRoot.gameObject.AddComponent<MeshFilter>().sharedMesh=cloth;
            var web=webRoot.gameObject.AddComponent<MeshRenderer>();
            web.sharedMaterial=twine;web.shadowCastingMode=ShadowCastingMode.Off;
            marker=Group(root,"Return marker",Vector3.zero);
            view.AddGear("FlagBuoy",marker,-Y*.32f,180);              // Float at the net's end, flag along +X.
            for(int i=0;i<NetGear.MaxNodes;i++)
            {
                weights[i]=Part(webRoot,PrimitiveType.Sphere,iron,Vector3.zero,new Vector3(.12f,.15f,.12f));
                weights[i].GetComponent<Renderer>().shadowCastingMode=ShadowCastingMode.Off; // Always under water.
            }
            for(int k=0;k<floats.Length;k++)
                floats[k]=view.AddGear(k%5==0?"NetFloatYellow":"NetFloat",webRoot,Vector3.zero) ??
                    Part(webRoot,PrimitiveType.Sphere,k%5==0?gold:orange,Vector3.zero,new Vector3(.18f,.18f,.235f));
            Rods(false);
        }
        void Rods(bool visible)
        {
            if(!view || !view.fish)return;
            for(int n=1;n<=2;n++)view.fish.rods[n].grip.gameObject.SetActive(visible);
        }
        public Vector3 ThrottleGrip=>handle.TransformPoint(Y*.157f);
        public Vector3 RailGrip=>hull.TransformPoint(NetGear.Lever.U()-Z*.23f+Y*.067f+X*.057f);
        public void Hide(){if(root)root.gameObject.SetActive(false);}
        public void Dispose()
        {
            Rods(true);Hide();
            if(root)Object.Destroy(root.gameObject);
            Object.Destroy(cloth);
            foreach(var m in paints)Object.Destroy(m);
        }

        // A single dynamic triangle mesh for all diamond strands and both edge ropes. Each strand is a three-sided tube from a to b.
        void Thread(Vector3 a,Vector3 b,float radius)
        {
            Vector3 dir=(b-a).normalized;     // Zero for a strand of no length, which then draws nothing.
            Vector3 u=Vector3.Cross(dir,Mathf.Abs(dir.y)<.92f ? Y:X).normalized;
            Vector3 v=Vector3.Cross(dir,u)*.8660254f;
            Edge(a,b,u,radius);Edge(a,b,v-.5f*u,radius);Edge(a,b,-.5f*u-v,radius);
        }
        // One long edge of a strand. way: unit direction from its middle.
        void Edge(Vector3 a,Vector3 b,Vector3 way,float radius)
        {
            points[used]=a+way*radius;facing[used++]=way;
            points[used]=b+way*radius;facing[used++]=way;
        }
        // The triangles only depend on the number of panels.
        void Join(int panels)
        {
            var indices=new int[panels*Strands*18]; // Three sides of two triangles for each strand.
            int n=0;
            for(int start=0;start<panels*Strands*6;start+=6)
            for(int k=0;k<3;k++)
            {
                int p=start+2*k,q=start+2*((k+1)%3);  // First corner of this edge and of the next.
                indices[n++]=p;indices[n++]=q;indices[n++]=p+1;
                indices[n++]=q;indices[n++]=q+1;indices[n++]=p+1;
            }
            cloth.SetTriangles(indices,0,false);shown=panels;
        }
        void Panel(int i)
        {
            var a=upper[i];var b=lower[i];var c=upper[i+1];var d=lower[i+1];
            Thread(a,c,.027f);Thread(b,d,.022f);Thread(a,b,.012f);
            for(int j=0;j<4;j++)
            {
                Vector3 a0=Vector3.Lerp(a,c,j*.25f),a1=Vector3.Lerp(a,c,(j+1)*.25f);
                Vector3 b0=Vector3.Lerp(b,d,j*.25f),b1=Vector3.Lerp(b,d,(j+1)*.25f);
                for(int k=0;k<9;k++)
                {
                    float t=k/9f,r=(k+1)/9f;
                    Thread(Vector3.Lerp(a0,b0,t),Vector3.Lerp(a1,b1,r),.005f);
                    Thread(Vector3.Lerp(a1,b1,t),Vector3.Lerp(a0,b0,r),.005f);
                }
            }
        }
        public void Show(in NetImage old,in NetImage now,float t)
        {
            root.gameObject.SetActive(true);
            float paid=Mathf.Lerp(old.Length,now.Length,t);
            float fill=now.Drive==NetDrive.Cut ? 0:1-paid/NetGear.Capacity;
            // Integrate turn angle over the shrinking spool radius. The web
            // crosses the top of both cylinders in the same direction.
            float turns=-Mathf.Log(1-.54f*paid/NetGear.Capacity)*NetGear.Capacity/(.294f*.54f);
            drum.localRotation=Quaternion.AngleAxis(turns*Mathf.Rad2Deg,Z);
            roll.localScale=new Vector3(.46f+.54f*fill,.46f+.54f*fill,1);
            spindle.localRotation=Quaternion.AngleAxis(paid*Mathf.Rad2Deg/.094f,Z);
            var motion=old.Epoch==now.Epoch ? Motion:default;
            motion.Step(Time.deltaTime,Mathf.Lerp(old.Speed,now.Speed,t),Mathf.Lerp(old.Load,now.Load,t),now.Relief!=0);
            Motion=motion;
            handle.localRotation=Quaternion.AngleAxis(motion.Angle,Z);
            needle.localRotation=Quaternion.AngleAxis(110-220*motion.Strain,Z);
            lamp.sharedMaterial=now.Drive==NetDrive.Cut || now.Drive==NetDrive.Stopped || now.Relief!=0 ?
                red:now.Owner==0 ? gold:green;
            Vector3 drumExit=drum.localPosition+Y*(.294f*roll.localScale.y);
            for(int j=0;j<feeder.Length;j++)
            {
                var strand=feeder[j];
                Vector3 start=NetGear.Roller.U()+Y*.106f+Z*((j-5)*.042f);
                Vector3 end=drumExit+Z*((j-5)*.041f);
                // Hold the top span clear of the drum even as its diameter shrinks.
                strand.localPosition=(start+end)*.5f;
                strand.localRotation=Quaternion.FromToRotation(Y,end-start);
                strand.localScale=new Vector3(.048f,(end-start).magnitude*.5f,.048f);
            }
            int count=now.Count;
            marker.gameObject.SetActive(now.Drive!=NetDrive.Cut);
            webRoot.gameObject.SetActive(count>0);
            if(count==0)
            {
                marker.localPosition=NetGear.Roller.U()-X*.28f+Y*.19f;
                marker.localRotation=Quaternion.identity;
                return;
            }
            for(int i=0;i<NetGear.MaxNodes;i++)
            {
                weights[i].gameObject.SetActive(i<count);
                if(i>=count)continue;
                var p=now.At(i);
                var prior=i<old.Count ? old.At(i):p;
                upper[i]=hull.InverseTransformPoint(Vector3.Lerp(prior.Top.U(),p.Top.U(),t));
                lower[i]=hull.InverseTransformPoint(Vector3.Lerp(prior.Lead.U(),p.Lead.U(),t));
                weights[i].localPosition=lower[i];
            }
            marker.localPosition=upper[0];
            marker.rotation=Quaternion.identity;
            upper[count]=NetGear.Roller.U()-Z*.215f;
            lower[count]=NetGear.Roller.U()+Z*.215f;
            for(int k=0;k<floats.Length;k++)
            {
                int i=k/Corks;                    // The float's panel.
                bool on=i<count && k>0;           // The marker stands where the first would be.
                floats[k].gameObject.SetActive(on);
                if(!on)continue;
                Vector3 way=upper[i+1]-upper[i];  // Along the top rope.
                floats[k].localPosition=upper[i]+way*(k%Corks/(float)Corks);
                if(way.sqrMagnitude>1e-6f)floats[k].localRotation=Quaternion.LookRotation(way);
            }
            used=0;
            for(int i=0;i<count;i++)Panel(i);
            if(count!=shown)cloth.Clear();
            cloth.SetVertices(points,0,used);cloth.SetNormals(facing,0,used);
            if(count!=shown)Join(count);
            cloth.RecalculateBounds();
        }
    }
}
