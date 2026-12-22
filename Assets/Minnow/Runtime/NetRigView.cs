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
        readonly Transform[] floats=new Transform[NetGear.MaxNodes],weights=new Transform[NetGear.MaxNodes];
        readonly Material iron,blue,gold,orange,white,rubber,twine,red,green;
        readonly List<Material> paints=new List<Material>();
        readonly Renderer lamp;
        readonly Transform needle;
        public WinchMotion Motion {get;private set;}
        public Vector3 LeverAxis=>handle.up;
        readonly Mesh cloth;
        readonly List<Vector3> vertices=new List<Vector3>(19000);
        readonly List<int> indices=new List<int>(55000);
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
            Box(blue,NetGear.Drum.Centre.U()+Y*(-.54f),.96f,.18f,.74f);
            drum=Group(root,"Winch drum",axle);
            roll=Group(drum,"Stowed seine",Vector3.zero);
            for(int i=0;i<13;i++)
            {
                float z=(i-6)*.035f;
                Pipe(roll,i%6==0?rubber:twine,Z*(z-.018f),Z*(z+.018f),.294f-(i%2)*.006f);
            }
            for(int s=-1;s<=1;s+=2)
            {
                Box(blue,axle-Y*.39f+Z*(s*.314f),.27f,.81f,.084f);
                Pipe(drum,gold,Z*(s*.234f),Z*(s*.27f),.363f);
                Pipe(drum,blue,Z*(s*.269f),Z*(s*.277f),.318f);
                Pipe(drum,iron,Z*(s*.276f),Z*(s*.37f),.11f);
                for(int i=0;i<8;i++)
                {
                    Vector3 n=Quaternion.AngleAxis(i*45,Z)*X;
                    Pipe(drum,rubber,n*.14f+Z*(s*.279f),n*.293f+Z*(s*.279f),.014f);
                    Pipe(drum,iron,n*.286f+Z*(s*.276f),n*.286f+Z*(s*.291f),.022f);
                }
            }
            Vector3 feed=NetGear.Roller.U();
            spindle=Group(root,"Outboard roller",feed);
            Pipe(spindle,iron,-Z*.26f,Z*.26f,.094f);
            Pipe(spindle,rubber,Y*.089f-Z*.23f,Y*.089f+Z*.23f,.009f);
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
            Box(blue,NetGear.Console.Centre.U(),.27f,1.08f,.32f);
            Box(iron,pivot,.30f,.052f,.36f);
            handle=Group(root,"Winch lever",pivot);
            Pipe(handle,iron,Vector3.zero,Y*.178f,.018f);
            Pipe(handle,gold,Y*.12f,Y*.235f,.038f);
            Pipe(handle,rubber,Y*.162f,Y*.18f,.04f);
            Pipe(root,red,pivot+Z*.096f+X*.078f,pivot+Z*.096f+X*.078f+Y*.082f,.052f);
            Pipe(root,iron,pivot-Z*.23f-X*.12f+Y*.067f,pivot-Z*.23f+X*.12f+Y*.067f,.024f);
            Pipe(root,iron,pivot-Z*.23f,pivot-Z*.23f+Y*.067f,.025f);
            Box(blue,pivot-Z*.18f,.17f,.04f,.15f);
            lamp=Box(gold,pivot-Z*.119f+Y*.045f,.19f,.04f,.046f).GetComponent<Renderer>();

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
            Pipe(root,blue,foot,foot+Y*2.61f,.093f);
            for(int j=0;j<4;j++)Pipe(root,gold,foot+Y*(1.2f+j*.18f),foot+Y*(1.28f+j*.18f),.096f);
            Vector3 head=foot+Y*2.61f,tip=head+X*.32f+Z*.71f;
            Pipe(root,blue,head,tip,.074f);
            Pipe(root,iron,head-Y*.52f,Vector3.Lerp(head,tip,.8f),.036f);
            Pipe(root,gold,tip-X*.048f,tip+X*.048f,.113f);
            Pipe(root,rubber,tip,tip-Y*.53f,.014f);
            Pipe(root,iron,tip-Y*.51f,tip-Y*.64f,.037f);
            Vector3 well=new Vector3(-1.78f,0,-3.49f);
            Box(rubber,well+Y*.2f,.71f,.39f,.77f);
            for(int s=-1;s<=1;s+=2)
            {
                Box(blue,well+Y*.425f+X*(.34f*s),.04f,.85f,.78f);
                Box(blue,well+Y*.425f+Z*(.37f*s),.66f,.85f,.04f);
                Box(gold,well+Y*.85f+X*(.34f*s),.05f,.04f,.78f);
                Box(iron,well+Y*.85f+Z*(.37f*s),.66f,.04f,.05f);
            }
            webRoot=Group(root,"Wet net",Vector3.zero);
            cloth=new Mesh{name="Seine and leadline"};cloth.MarkDynamic();
            webRoot.gameObject.AddComponent<MeshFilter>().sharedMesh=cloth;
            var web=webRoot.gameObject.AddComponent<MeshRenderer>();
            web.sharedMaterial=twine;web.shadowCastingMode=ShadowCastingMode.Off;
            marker=Group(root,"Return marker",Vector3.zero);
            Part(marker,PrimitiveType.Sphere,orange,Y*.08f,new Vector3(.52f,.66f,.52f));
            Pipe(marker,white,Y*.035f,Y*.144f,.262f);
            Pipe(marker,iron,Y*.37f,Y*1.41f,.018f);
            Part(marker,PrimitiveType.Cube,gold,Y*1.23f+X*.18f,new Vector3(.36f,.23f,.035f));
            for(int i=0;i<NetGear.MaxNodes;i++)
            {
                floats[i]=Part(webRoot,PrimitiveType.Sphere,i%5==0?gold:orange,Vector3.zero,new Vector3(.18f,.18f,.235f));
                weights[i]=Part(webRoot,PrimitiveType.Sphere,iron,Vector3.zero,new Vector3(.12f,.15f,.12f));
            }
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

        // A single dynamic triangle mesh for all diamond strands and both edge ropes.
        void Thread(Vector3 a,Vector3 b,float radius)
        {
            Vector3 dir=b-a;
            if(dir.sqrMagnitude<.000001f)return;
            dir.Normalize();
            Vector3 u=Vector3.Cross(dir,Mathf.Abs(dir.y)<.92f ? Y:X).normalized*radius;
            Vector3 v=Vector3.Cross(dir,u)*.8660254f;
            int start=vertices.Count;
            vertices.Add(a+u);vertices.Add(b+u);
            vertices.Add(a-.5f*u+v);vertices.Add(b-.5f*u+v);
            vertices.Add(a-.5f*u-v);vertices.Add(b-.5f*u-v);
            for(int k=0;k<3;k++)
            {
                int p=start+2*k,q=start+2*((k+1)%3);
                indices.Add(p);indices.Add(q);indices.Add(p+1);
                indices.Add(q);indices.Add(q+1);indices.Add(p+1);
            }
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
                floats[i].gameObject.SetActive(i<count && i>0);
                weights[i].gameObject.SetActive(i<count);
                if(i>=count)continue;
                var p=now.At(i);
                var prior=i<old.Count ? old.At(i):p;
                upper[i]=hull.InverseTransformPoint(Vector3.Lerp(prior.Top.U(),p.Top.U(),t));
                lower[i]=hull.InverseTransformPoint(Vector3.Lerp(prior.Lead.U(),p.Lead.U(),t));
                floats[i].localPosition=upper[i];weights[i].localPosition=lower[i];
            }
            marker.localPosition=upper[0];
            marker.rotation=Quaternion.identity;
            upper[count]=NetGear.Roller.U()-Z*.215f;
            lower[count]=NetGear.Roller.U()+Z*.215f;
            vertices.Clear();indices.Clear();
            for(int i=0;i<count;i++)Panel(i);
            cloth.Clear();cloth.SetVertices(vertices);cloth.SetTriangles(indices,0);
            cloth.RecalculateNormals();
        }
    }
}
