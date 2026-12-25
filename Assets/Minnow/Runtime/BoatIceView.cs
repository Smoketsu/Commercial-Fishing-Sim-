using System.Collections.Generic;
using Minnow.Icing;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws the ice, the loose heaps and the hand tools on the boat that is sailing. Looks only: IceWatch.cs owns the rules.
    sealed class BoatIceView
    {
        readonly ShipView view;
        readonly Boat boat=Deck.Boat;  // The boat it was built for.
        readonly Transform root;       // Everything on deck, under the hull.
        readonly Transform ownMallet;  // The local player's mallet, under the camera.
        readonly IceCrust[] shapes;    // The ice on each patch, as points that move out as it thickens.
        readonly Mesh[] crust;         // The same on the graphics card. The visible side turns with the points' order.
        readonly float[] grown;        // Fullness each mesh was last drawn at, 0 when its patch is bare.
        readonly List<Mesh> meshes=new List<Mesh>(); // Everything made here, to destroy again.
        readonly Transform[] coats,falling,heaps;    // Ice on each patch, the piece dropping off it, and heaps on deck.
        readonly Transform[] mallets=new Transform[6],pushers=new Transform[6]; // By crew slot.
        readonly float[] swung=new float[6];   // Time.time of each person's last seen strike.
        readonly byte[] since=new byte[6];     // Last seen IceHand.Since, to spot a new strike.
        readonly List<Material> paints=new List<Material>();
        readonly Material ice,icicle,broken,wood,steel,yellow,rubber;
        const int Chips=9;             // Pieces in each heap.
        public bool Fits=>boat==Deck.Boat;

        public BoatIceView(ShipView ship,Transform camera)
        {
            view=ship;root=NetRigView.Group(ship.hull,"Boat ice",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal,float smooth)
            {
                var m=NetRigView.Paint(paints,lit,name,tint,metal);
                if(m.HasProperty("_Smoothness"))m.SetFloat("_Smoothness",smooth);
                return m;
            }
            ice=Paint("Ice",new Color(.8f,.86f,.89f),0,.42f);               // Milky, with a dull shine: frozen spray, not glass.
            icicle=Paint("Icicles",new Color(.66f,.79f,.85f),0,.8f);
            broken=Paint("Broken ice",new Color(.76f,.85f,.9f),0,.5f);
            wood=Paint("Ash handle",new Color(.55f,.38f,.21f),0,.3f);
            steel=Paint("Blade frame",new Color(.5f,.56f,.6f),.6f,.5f);
            yellow=Paint("Blade",new Color(1,.64f,.075f),0,.4f);
            rubber=Paint("Mallet head",new Color(.05f,.055f,.06f),0,.25f);

            var patches=BoatIce.Plan.Patches;
            shapes=new IceCrust[patches.Length];crust=new Mesh[patches.Length];grown=new float[patches.Length];
            coats=new Transform[patches.Length];falling=new Transform[patches.Length];
            var shards=new Mesh[3]; // Broken pieces about 1 m across.
            for(int k=0;k<shards.Length;k++)
            {
                var faces=IceCrust.Shard(k);var points=new Vector3[faces.Count];var ids=new int[points.Length];
                for(int j=0;j<points.Length;j++){points[j]=faces[j].U();ids[j]=j;}
                shards[k]=Keep("Ice shard");shards[k].vertices=points;shards[k].triangles=ids;shards[k].RecalculateNormals();shards[k].RecalculateBounds();
            }
            for(int i=0;i<patches.Length;i++)
            {
                shapes[i]=new IceCrust(i); // The same shapes on every screen.
                crust[i]=Keep("Ice "+patches[i].Id);crust[i].MarkDynamic();
                crust[i].vertices=new Vector3[shapes[i].Base.Count];crust[i].subMeshCount=2;
                crust[i].SetTriangles(shapes[i].Crust,0);crust[i].SetTriangles(shapes[i].Icicles,1);
                coats[i]=Shape(root,crust[i],ice,icicle);
                falling[i]=Shape(root,shards[i%3],broken);
            }
            heaps=new Transform[IceField.Slots];
            for(int k=0;k<heaps.Length;k++)
            {
                heaps[k]=NetRigView.Group(root,"Loose ice",Vector3.zero);
                var dice=new System.Random(500+k);
                float R()=>(float)dice.NextDouble();
                for(int n=0;n<Chips;n++)
                {
                    // Three big lumps, and small bits scattered round them.
                    float size=n<3?.42f+R()*.25f:.1f+R()*.16f,away=n<3?.32f:.35f+R()*.4f,turn=n*2.4f+R(); // Metres, metres and radians, before the heap's own scale.
                    var t=Shape(heaps[k],shards[dice.Next(3)],broken);
                    t.localPosition=new Vector3(Mathf.Cos(turn)*away,size*.3f,Mathf.Sin(turn)*away);
                    t.localRotation=Quaternion.Euler(dice.Next(-25,25),dice.Next(360),dice.Next(-25,25));t.localScale=Vector3.one*size;
                }
            }
            for(int i=0;i<6;i++){mallets[i]=Mallet(root);pushers[i]=Pusher(root);}
            ownMallet=Mallet(camera);
            Stand();
        }
        static Transform Bit(Transform parent,PrimitiveType shape,Material paint,Vector3 at,Vector3 size)
        {
            var t=NetRigView.Part(parent,shape,paint,at,size);
            t.GetComponent<Renderer>().shadowCastingMode=ShadowCastingMode.Off;return t;
        }
        Mesh Keep(string name){var m=new Mesh{name=name};meshes.Add(m);return m;}
        internal static Transform Shape(Transform parent,Mesh mesh,params Material[] paint)
        {
            var t=NetRigView.Group(parent,mesh.name,Vector3.zero);
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            var r=t.gameObject.AddComponent<MeshRenderer>();r.sharedMaterials=paint;r.shadowCastingMode=ShadowCastingMode.Off;
            return t;
        }
        // Thickens or thins one patch's crust. full: IceCrust.Fullness.
        void Freeze(int i,float full)
        {
            full=Mathf.Round(full*100)*.01f; // Steps too small to see, and the same ones on every screen.
            if(full==grown[i])return;
            grown[i]=full;var points=new Vector3[shapes[i].Base.Count];
            for(int k=0;k<points.Length;k++)points[k]=(shapes[i].Base[k]+shapes[i].Grow[k]*full).U();
            crust[i].vertices=points;crust[i].RecalculateNormals();crust[i].RecalculateBounds();
        }
        // Origin at the bottom of the handle, which points up.
        Transform Mallet(Transform parent)
        {
            if(view.HasGear("IceMallet"))return view.AddGear("IceMallet",parent,Vector3.zero);
            var t=NetRigView.Group(parent,"Ice mallet",Vector3.zero);
            NetRigView.Pipe(t,wood,Vector3.zero,new Vector3(0,.8f,0),.021f);
            Bit(t,PrimitiveType.Cube,rubber,new Vector3(0,.83f,0),new Vector3(.13f,.13f,.29f));
            return t;
        }
        // Origin at the feet of the person pushing, blade ahead.
        Transform Pusher(Transform parent)
        {
            if(view.HasGear("IcePusher"))return view.AddGear("IcePusher",parent,Vector3.zero);
            var t=NetRigView.Group(parent,"Ice pusher",Vector3.zero);
            NetRigView.Pipe(t,steel,new Vector3(0,1.1f,.3f),new Vector3(0,.14f,.95f),.021f);
            Bit(t,PrimitiveType.Cube,yellow,new Vector3(0,.11f,.95f),new Vector3(.95f,.22f,.05f));
            return t;
        }
        // The rack crews take tools from: two of each against the wall beside BoatIce.Rack.
        // shortcut: the rack always looks full, change it if tools ever run out.
        void Stand()
        {
            var rack=NetRigView.Group(root,"Ice tools",Deck.Pick(new Vector3(1.04f,0,.8f),new Vector3(2.03f,0,-.55f),new Vector3(-1.1f,0,-6.65f))); // On the wall.
            rack.localRotation=Quaternion.Euler(0,Deck.Pick(180,90,0),0); // Forward points away from the wall.
            Bit(rack,PrimitiveType.Cube,steel,new Vector3(0,1.12f,.03f),new Vector3(.72f,.07f,.05f));
            if(view.HasGear("IceMallet") && view.HasGear("IcePusher"))
            {
                for(int i=0;i<2;i++)
                {
                    Mallet(rack).localPosition=new Vector3(-.3f+.16f*i,.4f,.09f);
                    // Upright, with the blade on the deck and the pole against the wall: 34 degrees back from how it is pushed.
                    Pusher(rack).SetLocalPositionAndRotation(new Vector3(.07f*i,.55f,-.755f+.07f*i),Quaternion.Euler(34.1f,0,0));
                }
                return;
            }
            for(int i=0;i<2;i++)
            {
                var m=Mallet(rack);m.localPosition=new Vector3(-.27f+.2f*i,.34f,.07f);
                var p=NetRigView.Group(rack,"Stowed pusher",new Vector3(.14f+.17f*i,0,.09f+.03f*i));
                NetRigView.Pipe(p,steel,new Vector3(0,.2f,0),new Vector3(0,1.4f,0),.021f);
                Bit(p,PrimitiveType.Cube,yellow,new Vector3(0,.47f,0),new Vector3(.2f,.93f,.03f)); // Blade on edge.
            }
        }

        public void Hide(){ownTool=null;if(root)root.gameObject.SetActive(false);if(ownMallet)ownMallet.gameObject.SetActive(false);}
        public void Strike(int slot)=>swung[slot]=Time.time; // The local player's swing starts at the click.
        // seen: the newest ice. world: the frame on screen. self: the local player, moved ahead of the host. yaw: their view, degrees.
        // outside: the camera is off the boat. heard: called with a crew slot and the answer when a strike lands.
        public void Show(IceState seen,in Snapshot world,ulong me,Sailor self,float yaw,bool outside,System.Action<int,Reply> heard)
        {
            root.gameObject.SetActive(true);
            float ease=1-Mathf.Exp(-14*Time.deltaTime); // Share of the way to the newest picture.
            var patches=BoatIce.Plan.Patches;
            for(int i=0;i<crust.Length;i++)
            {
                bool iced=seen.Attached[i]>=IceField.Skin; // A mallet can still break some off.
                coats[i].gameObject.SetActive(iced);
                if(iced)Freeze(i,IceCrust.Fullness(seen.Attached[i],patches[i].Area));
                var drop=falling[i];
                drop.gameObject.SetActive(seen.Cracked[i]>0);
                var from=new Vector3((float)(patches[i].S+.25*patches[i].NS),(float)patches[i].U,(float)patches[i].F);
                if(seen.Cracked[i]==0){drop.localPosition=from;continue;}
                drop.localPosition+=Vector3.down*(5*Time.deltaTime);
                drop.localRotation*=Quaternion.Euler(140*Time.deltaTime,0,60*Time.deltaTime); // Tumbles as it falls.
                drop.localScale=Vector3.one*(.17f*Mathf.Pow(seen.Cracked[i]*.001f,1/3f));
            }
            for(int k=0;k<heaps.Length;k++)
            {
                var h=seen.Loose[k];
                bool fresh=!heaps[k].gameObject.activeSelf; // Just landed, so do not slide in from the old spot.
                heaps[k].gameObject.SetActive(h.Grams>0);
                if(h.Grams==0)continue;
                heaps[k].localPosition=Vector3.Lerp(heaps[k].localPosition,new Vector3((float)h.S,0,(float)h.F),fresh?1:ease);
                heaps[k].localScale=Vector3.one*(.28f*Mathf.Pow(h.Grams*.001f,1/3f));
            }
            ownTool=null;
            for(int i=0;i<6;i++)
            {
                var h=seen.Hands[i];var s=world.At(i);
                bool mine=s.Id==me,held=h.Has && s.Id!=0 && s.Mode==Mode.Deck;
                if(held && h.Tool==Tool.Mallet && h.Since<since[i])
                {
                    if(!mine)swung[i]=Time.time;
                    heard(i,h.Said);
                }
                since[i]=h.Since;
                bool mallet=held && h.Tool==Tool.Mallet;
                mallets[i].gameObject.SetActive(mallet && (!mine || outside));
                pushers[i].gameObject.SetActive(held && h.Tool==Tool.Pusher);
                if(!held)continue;
                var feet=mine?self.Pos.U():s.Pos.U();
                var turn=Quaternion.Euler(0,mine?yaw:s.Yaw,0);
                float t=(Time.time-swung[i])/.5f;               // 0 at the click, 1 once recovered.
                float tilt=t>1?18:t<.3f?Mathf.Lerp(18,92,t/.3f):Mathf.Lerp(92,18,(t-.3f)/.7f); // Degrees the mallet leans forward.
                if(mallet)
                {
                    mallets[i].localPosition=feet+turn*new Vector3(.24f,1.05f,.32f);
                    mallets[i].localRotation=turn*Quaternion.Euler(tilt,0,0);
                    if(!mine)Grip(i,mallets[i].TransformPoint(MalletGrips[0]),mallets[i].TransformPoint(MalletGrips[1]));
                    else if(!outside)
                    {
                        ownTool=ownMallet;
                        ownMallet.localPosition=new Vector3(.2f,-.4f,.52f); // Far enough out that both hands show.
                        ownMallet.localRotation=Quaternion.Euler(tilt,-6,-8);
                    }
                }
                else
                {
                    var target=feet+Vector3.up*(h.Down?0:.22f);
                    pushers[i].localPosition=target;pushers[i].localRotation=turn;
                    if(!mine)Grip(i,pushers[i].TransformPoint(PusherGrips[0]),pushers[i].TransformPoint(PusherGrips[1]));
                    else if(!outside)ownTool=pushers[i];
                }
            }
            ownMallet.gameObject.SetActive(ownTool==ownMallet);
        }
        void Grip(int slot,Vector3 left,Vector3 right)=>view.ReachRod(slot,left,right);
        // Where each hand holds a tool, in the tool's own metres. Left, then right.
        static readonly Vector3[] MalletGrips={new Vector3(0,.27f,0),new Vector3(0,.06f,0)},PusherGrips={new Vector3(0,.85f,.47f),new Vector3(0,1.08f,.32f)};
        Transform ownTool;             // What this player holds in first person, or null.
        // Whether this player's own hands are on a tool in first person, and which: the mallet moves with the camera and the pusher with the body.
        public bool Holding=>ownTool;
        public bool HoldingMallet=>ownTool==ownMallet;
        // One of those hands, in the world. side: 0 left, 1 right. held: middle of the grip. fingers, thumb: see SeaMotion.Palm.Round.
        public void OwnGrip(int side,out Vector3 held,out Vector3 fingers,out Vector3 thumb)
        {
            held=ownTool.TransformPoint((HoldingMallet?MalletGrips:PusherGrips)[side]);
            if(HoldingMallet){fingers=new Vector3(.6f-1.2f*side,0,.8f);thumb=Vector3.up;}   // Round the handle from either side, thumbs toward the head.
            else if(side==1){fingers=new Vector3(0,-.5f,1);thumb=Vector3.left;}              // Over the bar at the top.
            else {fingers=Vector3.right;thumb=PusherGrips[0]-PusherGrips[1];}                // Under the pole, thumb toward the blade.
            fingers=ownTool.TransformDirection(fingers);thumb=ownTool.TransformDirection(thumb);
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            if(ownMallet)Object.Destroy(ownMallet.gameObject);
            foreach(var m in paints)Object.Destroy(m);
            foreach(var m in meshes)Object.Destroy(m);
        }
    }
}
