using UnityEngine;
using System;

namespace Minnow.Pots
{
    // Hull-local coordinates: starboard, up, forward. The same rig is used on both peers.
    internal sealed class NorthboundSetter
    {
        readonly bool seabed; // Draw the practice ground under the boat. The main game has its own sea bed.
        readonly Transform hull, bed, buoy, table, gate, gaff, hand, release;
        readonly Transform[] rams=new Transform[2], sleeves=new Transform[2], stops=new Transform[2];
        readonly Transform[] silt=new Transform[32], foam=new Transform[48];
        readonly LineRenderer leader, trace;
        readonly bool barrels; // The rams' sleeves are detailed models, which keep their length.
        readonly Material amber, iron, red;
        readonly Renderer lamp;
        readonly Material green;
        static Vector3 V(double x,double y,double z=20) => new Vector3((float)x,(float)y,(float)z);
        static Transform Node(Transform parent,string name,Vector3 p)
        {
            var t=new GameObject(name).transform;
            t.SetParent(parent,false); t.localPosition=p;
            return t;
        }
        static Transform Part(Transform parent,PrimitiveType shape,Vector3 p,Vector3 size,Material mat)
        {
            var t=GameObject.CreatePrimitive(shape).transform;
            t.SetParent(parent,false); t.localPosition=p; t.localScale=size;
            t.GetComponent<Renderer>().sharedMaterial=mat;
            UnityEngine.Object.Destroy(t.GetComponent<Collider>());
            return t;
        }
        static Transform Box(Transform t,Vector3 p,Vector3 size,Material mat) => Part(t,PrimitiveType.Cube,p,size,mat);
        static Transform Ball(Transform t,Vector3 p,Vector3 size,Material mat) => Part(t,PrimitiveType.Sphere,p,size,mat);
        // Stretches a cylinder from start to end. width: its diameter, metres.
        static void Span(Transform t,Vector3 start,Vector3 end,float width)
        {
            Vector3 d=end-start;
            t.localPosition=(start+end)*.5f;
            t.localScale=new Vector3(width,d.magnitude*.5f,width);
            if (d.sqrMagnitude>.000001f) t.localRotation=Quaternion.FromToRotation(Vector3.up,d);
        }
        LineRenderer Line(string name,int count,Material mat,float width)
        {
            var l=Node(hull,name,Vector3.zero).gameObject.AddComponent<LineRenderer>();
            l.useWorldSpace=false;l.positionCount=count;
            l.sharedMaterial=mat;l.startWidth=l.endWidth=width;
            return l;
        }

        // add: copies a detailed model by name, see ShipView.AddGear. Null, or a model the scene lacks, gives plain shapes.
        public NorthboundSetter(Transform ship,Func<Color,Material> make,bool seabed=true,Func<string,Transform,Vector3,float,Transform> add=null)
        {
            hull=ship;this.seabed=seabed;
            amber=make(new Color(1,.48f,.026f)); red=make(new Color(.92f,.085f,.012f));
            iron=make(new Color(.064f,.089f,.105f));green=make(new Color(.15f,.86f,.45f));
            var chrome=make(new Color(.43f,.52f,.55f));
            var white=make(new Color(.79f,.88f,.85f));
            table=Node(ship,"Hydraulic roller table",V(CrabSet.Hinge,.85));
            bool plainTable=add?.Invoke("PotTable",table,Vector3.zero,0)==null, plainBed=add?.Invoke("PotTableBed",ship,V(0,0),0)==null;
            for(int i=0;i<14 && plainTable;i++)
            {
                var roller=Part(table,PrimitiveType.Cylinder,V(-.08-.208*i,-.078,0),V(.156,1.08,.156),i%2==0?chrome:iron);
                roller.localRotation=Quaternion.Euler(90,0,0);
            }
            for(int i=0;i<2;i++)
            {
                int side=i==0?-1:1;
                double z=1.13*side;
                if(plainTable)Box(table,V(-1.445,-.13,z),V(2.93,.235,.129),amber);
                for(int j=0;j<12 && plainTable;j++)
                    Box(table,V(-.18-.23*j,-.13,z+side*.068),V(.093,.2,.012),iron).localRotation=Quaternion.Euler(0,0,22);
                if(plainBed)
                {
                    Box(ship,V(3.14,.14,20+z),V(2.75,.28,.175),iron);
                    Box(ship,V(4.49,.46,20+z),V(.17,.92,.19),red);
                }
                sleeves[i]=add?.Invoke("PotRam",ship,Vector3.zero,0);
                barrels=sleeves[i];
                if(!barrels)sleeves[i]=Part(ship,PrimitiveType.Cylinder,Vector3.zero,Vector3.one,red);
                rams[i]=Part(ship,PrimitiveType.Cylinder,Vector3.zero,Vector3.one,chrome);
                stops[i]=add?.Invoke("PotStop",table,V(-.327,.08,.89*side),0) ?? Box(table,V(-.327,.08,.89*side),V(.092,.23,.148),amber);
            }
            if(plainTable)Box(table,V(-2.71,.062,0),V(.09,.31,2.25),red);
            add?.Invoke("SignalLamp",ship,V(1.55,1.28,18.36),0); // Its foot is inside the brake stand.
            lamp=Part(ship,PrimitiveType.Cylinder,V(1.55,1.28,18.36),V(.084,.046,.084),green).GetComponent<Renderer>();
            buoy=Node(ship,"003 / marker",V(4.56,1.32,21.55));
            if(add?.Invoke("PotMarker",buoy,Vector3.zero,0)==null)
            {
                Ball(buoy,Vector3.zero,V(.42,.63,.42),red);
                Part(buoy,PrimitiveType.Cylinder,Vector3.zero,V(.437,.059,.437),white);
                Box(buoy,Vector3.zero,V(.069,.77,.069),iron);
                Ball(buoy,V(0,.37,0),V(.117,.12,.117),amber);
            }
            if(plainBed)Box(ship,V(4.47,.496,21.55),V(.17,1,.24),iron);
            gate=Box(ship,Vector3.zero,V(.051,.37,.082),red);
            gaff=Part(ship,PrimitiveType.Cylinder,Vector3.zero,Vector3.one,chrome);
            hand=Ball(ship,Vector3.zero,V(.127,.122,.143),iron);
            release=Part(ship,PrimitiveType.Cylinder,Vector3.zero,Vector3.one,red);
            leader=Line("Marker to bridle",21,amber,.041f);
            trace=Line("Pickup tail",12,white,.033f);
            bed=Node(ship,"21 m / practice ground",V(10,-CrabSet.Bed));
            var sand=make(new Color(.13f,.18f,.147f));
            var weed=make(new Color(.072f,.158f,.11f));
            Box(bed,V(0,-.095,0),V(66,.18,66),sand);
            for(int i=0;i<99;i++)
            {
                float radius=2.1f+.077f*i;
                var p=V(radius*Math.Sin(i*2.4),0,radius*Math.Cos(i*2.4));
                Ball(bed,p,V(.25+.12*(i%5),.11+.08*(i%4),.337+.071*(i%7)),i%3==0?weed:iron);
            }
            var cloud=make(new Color(.264f,.296f,.223f));
            for(int i=0;i<silt.Length;i++)silt[i]=Ball(ship,Vector3.zero,Vector3.one,cloud);
            for(int i=0;i<foam.Length;i++)foam[i]=Ball(ship,Vector3.zero,Vector3.one,white);
        }

        public void Show(CrabHaulHost.Pose p)
        {
            bool cycle=p.Phase!=SetPhase.HaulOnly;
            bool set=cycle && p.TransferAt<0;
            bool hooked=p.Phase==SetPhase.Recovering || p.Phase==SetPhase.Casting;
            bool floating=set && p.Feed<1;
            table.localPosition=V(CrabSet.Hinge,.85+.21*Landing.E(p.Tilt,0,.34));
            table.localRotation=Quaternion.Euler(0,0,-(float)p.Tilt*Mathf.Rad2Deg);
            for(int i=0;i<2;i++)
            {
                double z=i==0?-1.13:1.13;
                var start=V(2.95,barrels?.3:.22,20+z); // The detailed bed's pins stand at .3.
                var end=table.localPosition+table.localRotation*V(-2.36,-.14,z);
                Span(rams[i],start,end,.092f);
                if(barrels)
                {
                    sleeves[i].localPosition=start;
                    sleeves[i].localRotation=Quaternion.FromToRotation(Vector3.up,end-start);
                }
                else Span(sleeves[i],start,Vector3.Lerp(start,end,.57f),.183f);
                stops[i].gameObject.SetActive(set && (p.Phase==SetPhase.Ready || p.Phase==SetPhase.Tilting));
            }
            lamp.sharedMaterial=p.Clear || p.Secured ? green : red;
            bed.gameObject.SetActive(set && seabed);
            buoy.gameObject.SetActive(floating);
            buoy.localPosition=V(p.BuoyS,p.BuoyU,20+p.BuoyF);
            buoy.localRotation=Quaternion.Euler(0,0,(float)(16*Math.Sin(p.Tick*.08)));
            var block=V(p.HookS,p.HookU);
            gate.gameObject.SetActive(set && p.SetAt>=0);
            gate.localPosition=block+V(-.173,.01,.06);
            gate.localRotation=Quaternion.Euler(0,0,(float)(-62*(1-p.Gate)));
            leader.enabled=floating;
            trace.enabled=floating && p.ReleasedAt>0;
            if(floating)
            {
                var end=Vector3.Lerp(buoy.localPosition-Vector3.up*.244f,block,(float)p.Feed);
                var origin=V(p.EyeS,p.EyeU);
                for(int i=0;i<21;i++)
                {
                    float u=i/20f;
                    var slack=V(.28+.042*Math.Max(0,-p.U),p.ReleasedAt<0?.14:-.21,.097*Math.Sin(u*9+p.Tick*.043));
                    leader.SetPosition(i,Vector3.Lerp(origin,end,u)+slack*(4*u*(1-u)));
                }
                for(int i=0;i<12;i++)
                {
                    float f=i/11f;
                    var tail=p.Phase==SetPhase.Recovering || p.Phase==SetPhase.Feeding ?
                        V(p.GaffS,p.GaffU,20+p.GaffF) : buoy.localPosition-Vector3.forward*1.92f;
                    trace.SetPosition(i,Vector3.Lerp(buoy.localPosition,tail,f)+Vector3.up*(.04f*Mathf.Sin(i+p.Tick*.14f)));
                }
            }
            gaff.gameObject.SetActive(hooked);
            hand.gameObject.SetActive(hooked);
            release.gameObject.SetActive(hooked);
            if(hooked)
            {
                var grip=V(4.15,1.25,18.56);
                var tip=V(p.GaffS,p.GaffU,20+p.GaffF);
                Span(gaff,grip,tip,.041f);hand.localPosition=grip;
                Span(release,tip,tip+V(-.14,.12,0),.06f);
            }
            double settled=(p.Tick-p.ContactAt)*.02;
            for(int i=0;i<silt.Length;i++)
            {
                double u=(settled-.03*(i%6))/2.1;
                bool show=set && p.ContactAt>0 && u>=0 && u<1;
                silt[i].gameObject.SetActive(show);
                if(!show)continue;
                double r=1+.93*u;
                silt[i].localPosition=V(p.S+r*Math.Cos(i*2.4),-CrabSet.Bed+.4*Math.Sin(Math.PI*u),20+r*Math.Sin(i*2.4));
                silt[i].localScale=Vector3.one*(float)(.16*Math.Sin(Math.PI*u));
            }
            for(int i=0;i<foam.Length;i++)
            {
                double u=(p.Tick-p.ReleasedAt)*.02-.51-.027*(i%9);
                bool show=set && p.ReleasedAt>0 && u>=0 && u<1.3;
                foam[i].gameObject.SetActive(show);
                if(!show)continue;
                double r=.87+.73*u;
                foam[i].localPosition=V(6.45+r*Math.Cos(i*2.4),-1.06+u*(2.7+.56*(i%5)-5*u),20+r*Math.Sin(i*2.4));
                foam[i].localScale=Vector3.one*(float)(.116*(1-u/1.3));
            }
        }
    }
}
