using System;
using System.Collections.Generic;
using Minnow.Pots;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws the Northbound in the main game: the R6 model, the pot at the rail, pots in the water, and crab baskets.
    // The pot and the moving table are the ones from the pot practice. This class reads the state and never changes it.
    sealed class NorthboundView
    {
        // Parts of the R6 model that stand still in a pose of work. The game draws moving ones instead.
        static readonly string[] still={"Load","Line","Table"};
        // The rollers and rams of that table are inside these bigger parts, and would hang in the air when the moving table tilts.
        static readonly string[] shared={"Hauling gear","Hauler - guide and drum"};
        static readonly Bounds under=new Bounds(new Vector3(3.05f,.55f,20.015f),new Vector3(2.3f,.92f,2.27f)); // Room they fill, model metres.
        readonly List<Mesh> cut=new List<Mesh>(); // Copies of those parts without them.
        static readonly Vector3 craneTip=new Vector3(3.92f,5.47f,20.01f); // End of the crane, model metres.
        const float follow=.08f;          // Seconds between two packets. A guest's pot moves smoothly over this time.

        public readonly NorthboundDents Dents; // Bends and scrapes her hull where she was hit.
        public readonly Transform Root;   // Everything of hers. Switched off while another boat sails.
        public readonly List<Renderer> Charts=new List<Renderer>(); // Glass of her chart screens: on the dash, and over the windows with the detailed bridge. Their own picture is a fixed drawing of another place, so SeaTrial.ShowBridgeChart covers it or hides the glass.
        public readonly GameObject Openings; // Unseen walls around her rooms that let the sea show through doors and windows. On only while the view's exclusion sheet is.
        readonly Transform model;         // Same axes, but measured forward from the transom like the R6 files.
        readonly GameObject potRig;       // The pot, its lines and the hook. Off while the rail is clear.
        readonly NorthboundPotTrial pot;
        readonly NorthboundSetter table;
        readonly LineRenderer fall;       // Rope from the crane to the hook.
        readonly Transform[] palms=new Transform[2],elbows=new Transform[2]; // Where this player's gloves and elbows go on a carried basket, left then right.
        readonly Transform valve;         // Handle on the return pipe. It stands across the pipe while blocked.
        readonly Transform cap;           // Red cap of the button marked DO NOT PRESS. Null in an older scene.
        readonly Transform[] buoys=new Transform[NorthboundShip.PotCount];
        readonly Transform[] baskets=new Transform[NorthboundShip.Baskets];
        readonly Transform[] bars=new Transform[NorthboundShip.Baskets]; // Latch across each place in the live wells.
        readonly Transform[] loose=new Transform[10]; // Keepers on the sorting table. Each stands for two.
        readonly Transform[] back=new Transform[CrabTable.Most];  // Crab that must go back. The females carry eggs.
        readonly List<GameObject> crab=new List<GameObject>(); // Every crab on the table and in the baskets, for Dress to replace.
        MarketFish? dressed;              // Which crab those are. Null before the first.
        readonly ShipView gear;           // Copies the detailed models.
        readonly Material shell;          // Colour of a plain crab, in a scene without the models.
        readonly bool[] seen=new bool[CrabTable.Most];            // That one was drawn in the last frame.
        readonly BaitView bait;           // The bait bench and everything that goes with it.
        readonly Transform ring;          // Where this player's hand is over the table.
        readonly Renderer ringLook;
        readonly Material free,hurt;      // Colours of that ring.
        readonly Mesh circle;             // Shape of the ring.
        readonly Mesh around;             // Shape of Openings.
        readonly Mesh panes;              // Window glass of the lower house.
        readonly Light[] lamps;           // The lamps of her rooms, from NorthboundWalkBuilder.
        readonly float[] full;            // Candela of each in clear weather.
        float level=1;                    // Share of that they give now.
        readonly List<Material> paints=new List<Material>();
        readonly Material source;         // Plain painted metal that every colour here is copied from.
        CrabHaulHost.Pose from,to,shown;  // Pot pose at the last packet, in the newest packet, and on screen.
        float changed;                    // Unscaled time in seconds when "to" arrived.

        Material Paint(Color colour)
        {
            var m=new Material(source);m.SetColor("_BaseColor",colour);
            paints.Add(m);return m;
        }
        internal static Transform Node(Transform parent,string name,Vector3 at)
        {
            var t=new GameObject(name).transform;
            t.SetParent(parent,false);t.localPosition=at;return t;
        }
        internal static Transform Part(Transform parent,Vector3 at,Vector3 size,Material paint,PrimitiveType shape=PrimitiveType.Cube)
        {
            var go=GameObject.CreatePrimitive(shape);
            Object.Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(parent,false);go.transform.localPosition=at;go.transform.localScale=size;
            go.GetComponent<Renderer>().sharedMaterial=paint;
            return go.transform;
        }
        // A copy of mesh on the model. at: model metres.
        Transform Solid(string name,Mesh mesh,Material paint,Vector3 at)
        {
            var t=Node(model,name,at);
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=paint;
            return t;
        }
        // Four upright walls around each box, without floor or roof, so that a look down a stairwell stays dry.
        // boxes: least and most x, least and most z, least and most y of each, model metres.
        static Mesh Around(float[,] boxes)
        {
            var points=new List<Vector3>();var corners=new List<int>(); // Corners of the walls, and four of them to each wall.
            for(int b=0;b<boxes.GetLength(0);b++)
            {
                int first=points.Count; // First point of this box. Even points are at the bottom.
                for(int i=0;i<4;i++) // Once around it.
                    for(int top=4;top<6;top++)points.Add(new Vector3(boxes[b,i==1 || i==2?1:0],boxes[b,top],boxes[b,i<2?2:3]));
                for(int i=0;i<8;i+=2)corners.AddRange(new[]{first+i,first+i+1,first+(i+3)%8,first+(i+2)%8});
            }
            var mesh=new Mesh{name="Around her rooms"};
            mesh.SetVertices(points);mesh.SetIndices(corners,MeshTopology.Quads,0);
            return mesh;
        }
        // One flat pane in each window of the lower house. Its material shows both sides.
        static Mesh Panes()
        {
            var points=new List<Vector3>();var normals=new List<Vector3>();var corners=new List<int>(); // Corners, the way they face, and four of them to a pane.
            for(int i=0;i<NorthboundFit.Panes.Length;i++)
            {
                Vector3 at=NorthboundFit.Panes[i],along=i<8?Vector3.forward*.5f:Vector3.right*.4f,up=Vector3.up*.34f; // Middle, half length and half height. The edges are inside the wall.
                if(i<4 || i>=8)along=-along; // Port and forward panes run the other way, so that their corners go clockwise seen from outside.
                foreach(var p in new[]{at-along-up,at-along+up,at+along+up,at+along-up})
                {
                    corners.Add(points.Count);points.Add(p);normals.Add(i<8?Vector3.right*Mathf.Sign(at.x):Vector3.forward);
                }
            }
            var mesh=new Mesh{name="House panes"};
            mesh.SetVertices(points);mesh.SetNormals(normals);mesh.SetUVs(0,new Vector2[points.Count]);mesh.SetIndices(corners,MeshTopology.Quads,0);
            return mesh;
        }
        // Bottom of a basket at place i in the wells, model metres. The middle of a well comes from Stations.json. Inside it is 1.72 by 1.8
        // metres, so four baskets stand side by side, the two at the aisle first. The model's water is at -1.74, so the crab are under it and the
        // rims, at -1.72, just show. The grab bars over each well begin at -1.71.
        static Vector3 Seat(int i)
        {
            int well=i%NorthboundShip.Wells,spot=i/NorthboundShip.Wells; // spot: 0 and 1 at the aisle, 2 and 3 outboard. Even ones are aft.
            return new Vector3((well<2?-1:1)*(spot<2?1.74f:2.54f),-2.04f,(well%2==0?16.91f:18.83f)+(spot%2==0?-.42f:.42f));
        }

        // prefab: the ship saved by NorthboundWalkBuilder. paint: a plain HDRP/Lit material. hull: the moving boat. gear: copies the detailed pot.
        public NorthboundView(GameObject prefab,Material paint,Transform hull,ShipView gear)
        {
            source=paint;this.gear=gear;
            Root=Node(hull,"Northbound",Vector3.zero);
            model=Node(Root,"Model metres",new Vector3(0,0,-NorthboundHull.Mid));
            bool detailed=gear.MissingGear()==null; // An older scene lacks some models, so her plain controls stay.
            foreach(Transform part in Object.Instantiate(prefab,model,false).transform)
            {
                if(part.name.StartsWith("Crew - ") || Array.IndexOf(still,part.name)>=0 || detailed && NorthboundFit.Gone(part.name))part.gameObject.SetActive(false);
                if(Array.IndexOf(shared,part.name)>=0 || detailed && NorthboundFit.Touches(part.name))LeaveOut(part,detailed);
                if(part.name.StartsWith("Display - chart") && part.TryGetComponent(out Renderer screen))Charts.Add(screen);
            }
            lamps=Array.FindAll(model.GetComponentsInChildren<Light>(true),l=>l.name=="Cabin lamp");
            full=Array.ConvertAll(lamps,l=>l.intensity);

            if(detailed)
            {
                NorthboundFit.Place(gear.AddGear,model);
                var box=gear.AddGear("RaveButton",model,NorthboundHull.RaveBox.U()+Vector3.forward*NorthboundHull.Mid,180); // It faces port, toward the captain.
                if(box)cap=box.Find("Cap");
                var bridge=Array.Find(model.GetComponentsInChildren<MeshRenderer>(true),r=>r.name=="Glass - bridge"); // Her own window glass.
                if(bridge)Solid("Glass - house",panes=Panes(),bridge.sharedMaterial,Vector3.zero).GetComponent<Renderer>().shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                if(Charts.Count>0)OverheadChart(Charts[0]);
                var lead=Node(model,"Hauler rope",Vector3.zero).gameObject.AddComponent<LineRenderer>(); // From the drum over the sheave.
                lead.useWorldSpace=false;lead.startWidth=lead.endWidth=.022f;lead.numCornerVertices=2;lead.sharedMaterial=Paint(new Color(.42f,.27f,.14f));
                lead.positionCount=NorthboundFit.Lead.Length;lead.SetPositions(NorthboundFit.Lead);
            }
            var clear=new Material(Resources.Load<Shader>("Northbound/SeaThroughOpenings")){name="Sea through openings"};paints.Add(clear);
            Openings=Solid("Sea through openings",around=Around(NorthboundHull.SeaWalls),clear,Vector3.zero).gameObject;
            Openings.GetComponent<Renderer>().shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            Openings.SetActive(false);
            Dents=new NorthboundDents(model);
            table=new NorthboundSetter(model,Paint,false,gear.AddGear);
            potRig=Node(model,"Pot at the rail",Vector3.zero).gameObject;
            potRig.SetActive(false); // Its Awake must see the fields below.
            pot=potRig.AddComponent<NorthboundPotTrial>();
            pot.external=true;pot.hull=potRig.transform;pot.paint=paint;
            pot.art=gear.AddGear("CrabPot",potRig.transform,Vector3.down*.45f); // Its base is at zero, and the pot turns about its middle.
            pot.add=gear.AddGear;pot.bare=true;
            gear.AddGear("SignalLamp",model,NorthboundPotTrial.Lamp); // Stays when the rail is clear. The pot's rig lights it.
            potRig.SetActive(true);

            Material amber=Paint(new Color(1,.48f,.03f)),pale=Paint(new Color(.79f,.86f,.83f)),dark=Paint(new Color(.07f,.09f,.1f)),
                red=Paint(new Color(.84f,.12f,.04f));
            shell=Paint(new Color(.62f,.14f,.07f));
            fall=Node(model,"Crane fall",Vector3.zero).gameObject.AddComponent<LineRenderer>();
            fall.useWorldSpace=false;fall.positionCount=2;fall.startWidth=fall.endWidth=.022f;fall.sharedMaterial=dark;
            for(int side=0;side<2;side++){palms[side]=Node(Root,"Palm",Vector3.zero);elbows[side]=Node(Root,"Elbow",Vector3.zero);}
            valve=Node(model,"Return valve",NorthboundFit.Valve);
            if(!gear.AddGear("ReturnHandle",valve,Vector3.zero))Part(valve,Vector3.zero,new Vector3(.05f,.06f,.42f),red);
            for(int i=0;i<buoys.Length;i++)
            {
                var b=buoys[i]=Node(Root,"Pot buoy "+(i+1),Vector3.zero);
                if(gear.AddGear("PotBuoy",b,Vector3.zero))continue;
                Part(b,Vector3.zero,new Vector3(.5f,.7f,.5f),red,PrimitiveType.Sphere);
                Part(b,Vector3.up*.95f,new Vector3(.05f,1.5f,.05f),dark);
                Part(b,new Vector3(.2f,1.5f,0),new Vector3(.4f,.28f,.02f),amber); // Flag, so it shows over a swell.
            }
            for(int i=0;i<baskets.Length;i++)
            {
                var b=baskets[i]=Node(Root,"Crab basket "+(i+1),Vector3.zero);
                bool plain=!gear.AddGear("CrabBasket",b,Vector3.zero);
                if(plain)Part(b,Vector3.up*.04f,new Vector3(.62f,.06f,.62f),dark);
                foreach(int side in new[]{-1,1})
                {
                    if(!plain)break;
                    foreach(int end in new[]{-1,1})Part(b,new Vector3(side*.3f,.17f,end*.3f),new Vector3(.035f,.3f,.035f),pale); // Corner posts.
                    foreach(float height in new[]{.16f,.3f})
                    {
                        Part(b,new Vector3(side*.3f,height,0),new Vector3(.03f,.04f,.62f),pale);
                        Part(b,new Vector3(0,height,side*.3f),new Vector3(.62f,.04f,.03f),pale);
                    }
                }
                bars[i]=gear.AddGear("WellLatch",model,Seat(i)+Vector3.up*.36f) ?? Part(model,Seat(i)+Vector3.up*.36f,new Vector3(.75f,.05f,.08f),amber);
            }
            circle=Minnow.Heron.ShrimpView.Shape.Ring();
            bait=new BaitView(model,Root,pot.Cage,Paint,gear,circle);
            for(int i=0;i<loose.Length;i++)
            {
                loose[i]=Node(model,"Keeper",new Vector3(2.3f+i%5*.36f,.91f,19.85f+i/5*.6f)); // A big male at full size, against .58 and .7 below.
                loose[i].localRotation=Quaternion.Euler(0,i*97,0);
            }
            for(int k=0;k<back.Length;k++)
            {
                back[k]=Node(model,CrabTable.Female(k)?"Female crab":"Small crab",Vector3.zero);
                back[k].localScale=Vector3.one*(CrabTable.Female(k)?.7f:.58f);
            }
            free=Paint(new Color(1,.8f,.2f));hurt=Paint(new Color(.9f,.1f,.05f));
            ring=Solid("Hand",circle,free,Vector3.zero);ringLook=ring.GetComponent<Renderer>();
            Clear();
        }
        // Puts the crab of this water on the table and in the baskets and the pot. Again when she sails in the other's water.
        void Dress()
        {
            if(dressed==NorthboundShip.Kind)return;
            dressed=NorthboundShip.Kind;
            foreach(var old in crab)Object.Destroy(old);
            crab.Clear();
            bool jonah=dressed==MarketFish.JonahCrab,own=jonah && gear.HasGear("JonahCrab") && gear.HasGear("JonahCrabFar") && gear.HasGear("JonahCrabEggs"); // Its own models are in this scene. An older one shows the shrimp table's brown crab.
            string near=!jonah?"KingCrab":own?"JonahCrab":"TableCrab",far=!jonah?"KingCrabFar":own?"JonahCrabFar":"TableCrab"; // The detailed model and the simple one.
            // One more of them. Null in a scene that is older than the models.
            Transform Add(string name,Transform parent,Vector3 at,float yaw)
            {
                var one=gear.AddGear(name,parent,at,yaw);
                if(one)crab.Add(one.gameObject);
                return one;
            }
            foreach(var b in baskets)
                for(int n=0;n<18;n++) // Eighteen crab in two layers stand for the whole basket.
                {
                    var lying=Add(far,b,new Vector3((n%3-1)*.18f,.08f+n%2*.06f+n/9*.1f,(n/3%3-1)*.18f),n*97);
                    if(lying)lying.localScale*=own?1:.6f; // So that they fit. Jonah crab are small enough.
                    else crab.Add(Part(b,new Vector3((n%3-1)*.18f,.14f+n%2*.06f+n/9*.1f,(n/3%3-1)*.18f),new Vector3(.19f,.09f,.15f),shell,PrimitiveType.Sphere).gameObject);
                }
            foreach(var keeper in loose)
            {
                var close=Add(near,keeper,Vector3.zero,0);
                if(near==far || !close)continue;
                var simple=Add(far,keeper,Vector3.zero,0);
                if(!simple)continue;
                var levels=close.gameObject.AddComponent<LODGroup>();
                // Share of the screen's height that it fills. The simple one takes over about 1.5 m away, and is never hidden.
                levels.SetLODs(new[]{new LOD(.2f,close.GetComponentsInChildren<Renderer>()),new LOD(0,simple.GetComponentsInChildren<Renderer>())});
                levels.RecalculateBounds();
            }
            for(int k=0;k<back.Length;k++)
            {
                Add(near,back[k],Vector3.zero,0); // Always the detailed one, because a hand turns its belly up.
                if(CrabTable.Female(k))Add(own?"JonahCrabEggs":"KingCrabEggs",back[k],Vector3.zero,0); // Her broad flap and the eggs under it.
            }
            pot.Fill(far);
        }
        // A second glass with the live chart, on the monitor over the windows. BridgeGlow has its standby picture just behind it.
        // dash: the chart glass on the dash, .642 by .408 metres, facing straight aft.
        void OverheadChart(Renderer dash)
        {
            var frame=Node(model,"Overhead chart",new Vector3(1.146f,4.198f,9.42f)); // Middle of the glass on the dash.
            var glass=Object.Instantiate(dash,dash.transform.parent);
            glass.transform.SetParent(frame,true);
            frame.localPosition=NorthboundFit.OverheadChart;frame.localRotation=NorthboundFit.OverheadTurn;
            frame.localScale=new Vector3(.74f/.642f,.47f/.408f,1);
            Charts.Add(glass);
        }
        // Leaves out the triangles of one part that lie wholly in "under". With detailed, also those that NorthboundFit replaces, and moves what it moves.
        void LeaveOut(Transform part,bool detailed)
        {
            var filter=part.GetComponent<MeshFilter>();
            if(!filter || !filter.sharedMesh || !filter.sharedMesh.isReadable)return;
            var mesh=Object.Instantiate(filter.sharedMesh);cut.Add(mesh);
            bool rollers=Array.IndexOf(shared,part.name)>=0; // This part holds pieces of the old table.
            var at=Array.ConvertAll(mesh.vertices,v=>model.InverseTransformPoint(part.TransformPoint(v))); // Its points, model metres.
            if(detailed)mesh.vertices=Array.ConvertAll(at,p=>part.InverseTransformPoint(model.TransformPoint(p+NorthboundFit.Shift(part.name,p))));
            for(int k=0;k<mesh.subMeshCount;k++)
            {
                var corners=mesh.GetTriangles(k);
                var rest=new List<int>(corners.Length); // Corners that stay, three to a triangle.
                for(int i=0;i<corners.Length;i+=3)
                {
                    Vector3 a=at[corners[i]],b=at[corners[i+1]],c=at[corners[i+2]];
                    if(rollers && under.Contains(a) && under.Contains(b) && under.Contains(c) ||
                        detailed && NorthboundFit.Replaced(part.name,a,b,c))continue;
                    for(int j=0;j<3;j++)rest.Add(corners[i+j]);
                }
                mesh.SetTriangles(rest,k);
            }
            filter.sharedMesh=mesh;
        }
        // on: the cap stays 9 mm down, along the slope of Tools/Quay/models.py RaveButton, until the next press.
        public void PressRave(bool on){if(cap)cap.localPosition=on?new Vector3(-.0033f,-.0084f,0):Vector3.zero;}
        public CrabHaulHost.Pose Pose=>shown;           // The pot at the rail as the last frame drew it.
        public float HookClock=>bait.Clock;             // See BaitView.Clock.
        public void Strike(int seat)=>bait.Strike(seat); // seat: this player's crew slot.
        // This player carries a basket or a jar of bait in the last frame drawn. The main game puts its gloves there, see FishView.HoldLoad.
        public bool Carrying {get;private set;}
        public Transform Palm(int side)=>palms[side];   // side: 0 left, 1 right.
        public Transform Elbow(int side)=>elbows[side];
        public Transform Basket(int i)=>baskets[i];     // i: its place in NorthboundShip.Live.
        // Nothing loose aboard: before the first packet, and in the menu.
        public void Clear()
        {
            Pot(null,false);Carrying=false;bait.Clear();
            foreach(var set in new[]{buoys,baskets,bars,loose,back})foreach(var t in set)t.gameObject.SetActive(false);
            ring.gameObject.SetActive(false);Array.Clear(seen,0,seen.Length);
        }
        // Keeps her rooms as bright as in clear weather while the camera opens up in a storm, or their walls turn white. share: Ocean.RoomLight.
        public void Dim(float share)
        {
            if(Mathf.Abs(share-level)<.002f)return; // Too little to see.
            level=share;
            for(int i=0;i<lamps.Length;i++)lamps[i].intensity=full[i]*share;
        }
        // s: the working deck now. smooth: s came in a packet, so ease the pot between two of them.
        // world, self, me: the crew on this screen. sea: the drawn water. seat: this player's crew slot, or -1.
        // hand: where their hand is over the sorting table, model metres, or null away from it. chop: the same over the bait bench.
        // aim: they lie in the pot with the hook in their crosshair.
        public void Show(NorthboundShip s,bool smooth,Snapshot world,Sailor self,ulong me,Ocean sea,int seat,System.Numerics.Vector2? hand,System.Numerics.Vector2? chop,bool aim)
        {
            if(s==null){Clear();return;}
            Dress();
            Pot(s,smooth);
            for(int i=0;i<buoys.Length;i++)
            {
                bool down=s.Pots[i].State==CrabPotState.Down;
                buoys[i].gameObject.SetActive(down);
                if(!down)continue;
                var at=s.Pots[i].Point;
                buoys[i].SetPositionAndRotation(new Vector3(at.X,sea.DisplayHeight(at),at.Z),
                    Quaternion.Euler(7*Mathf.Sin(Time.time*1.3f+i),i*70,6*Mathf.Sin(Time.time*1.1f+i*2)));
            }
            for(int i=0;i<loose.Length;i++)loose[i].gameObject.SetActive(i*NorthboundShip.PerBasket<s.Table*loose.Length);
            Throwbacks(s.Back,seat,hand,world,self,me);
            valve.localRotation=Quaternion.Euler(0,s.Blocked?90:0,0);
            foreach(var bar in bars)bar.gameObject.SetActive(false);
            Carrying=bait.Show(s,world,self,me,chop,shown,aim,palms,elbows);
            for(int i=0;i<baskets.Length;i++)
            {
                var b=s.Live[i];var t=baskets[i];
                t.gameObject.SetActive(b.Place!=BasketPlace.None);
                var turn=Quaternion.identity;Vector3 at=b.Point.U();
                var shift=Vector3.back*NorthboundHull.Mid; // Model metres to deck metres.
                if(b.Place==BasketPlace.Well)
                {
                    at=Seat(b.Where)+shift;
                    bars[b.Where].gameObject.SetActive(b.Latched);
                }
                else if(b.Place==BasketPlace.Receiver)at=new Vector3(1.95f,-1.79f,24.15f)+shift;
                else if(b.Place==BasketPlace.Hands)
                {
                    var who=world.At(b.Where);
                    if(who.Id==me)who=self;
                    turn=Quaternion.Euler(0,who.Yaw,0);
                    var feet=who.Pos.U();
                    at=feet+turn*new Vector3(0,.9f,.5f);
                    if(who.Id==me && me!=0)
                    {
                        Carrying=true;
                        for(int side=0;side<2;side++) // Palms flat on its sides, just under the rim.
                        {
                            int sign=2*side-1;
                            palms[side].SetLocalPositionAndRotation(feet+turn*new Vector3(sign*.315f,1.14f,.48f),turn);
                            elbows[side].SetLocalPositionAndRotation(feet+turn*new Vector3(sign*.6f,1.16f,-.08f),turn);
                        }
                    }
                    turn*=Quaternion.Euler(0,90,0); // Its rope handles point fore and aft, so the palms have bare sides.
                }
                t.localPosition=at;t.localRotation=turn;
            }
        }
        // Crab that must go back, and this player's hand. The rest: see Show.
        void Throwbacks(CrabTable table,int seat,System.Numerics.Vector2? hand,Snapshot world,Sailor self,ulong me)
        {
            bool show=table.Count>0 && hand is System.Numerics.Vector2 h && h.X>CrabTable.Left-.1f && h.Y>CrabTable.Aft-.1f && h.Y<CrabTable.Fore+.1f;
            ring.gameObject.SetActive(show);
            if(show)
            {
                ring.localPosition=new Vector3(hand.Value.X,CrabTable.Top+SortTable.Over,hand.Value.Y);
                ringLook.sharedMaterial=seat>=0 && table.Hurt(seat)?hurt:free;
            }
            float near=1-Mathf.Exp(-16*Time.deltaTime); // Share of the way to a new place in this frame.
            for(int k=0;k<back.Length;k++)
            {
                var s=table.Strays[k];
                back[k].gameObject.SetActive(s.On);
                if(!s.On){seen[k]=false;continue;}
                var spot=s.Seat==seat && seat>=0 && hand!=null?hand.Value:s.At; // Your own hand moves at once.
                float past=Mathf.Max(0,spot.X-4.6f);              // Metres beyond the rail, where it drops into the sea.
                float up=s.Seat>=0?.12f:s.Air>0?.25f-2.2f*past*past:.05f; // Above the keepers: in a hand, in flight, or lying on them.
                var at=new Vector3(spot.X,CrabTable.Top+up,spot.Y);
                var way=Quaternion.Euler(0,s.Yaw*Mathf.Rad2Deg,0);
                if(s.Seat>=0) // Held up nose first with the belly toward the holder's eyes, where the eggs show.
                {
                    var who=world.At(s.Seat);
                    if(who.Id==me)who=self;
                    var away=new Vector3(spot.X-who.Pos.X,0,spot.Y-who.Pos.Z-NorthboundHull.Mid).normalized; // Level, from the holder to the crab.
                    way=Quaternion.LookRotation(Vector3.up+away*.7f,away-Vector3.up*.7f);
                }
                back[k].localPosition=seen[k]?Vector3.Lerp(back[k].localPosition,at,near):at;
                back[k].localRotation=seen[k]?Quaternion.Slerp(back[k].localRotation,way,near):way;
                seen[k]=true;
            }
        }
        // The pot on the rail, or only the idle table when s is null or the rail is clear.
        void Pot(NorthboundShip s,bool smooth)
        {
            bool busy=s!=null && s.Rail>=0;
            potRig.SetActive(busy);
            if(!busy){shown=to=default;table.Show(default);fall.enabled=false;return;}
            var p=s.Pose;
            if(smooth)
            {
                if(p.Generation!=to.Generation)from=to=p;
                else if(p.Tick!=to.Tick){from=shown;to=p;changed=Time.unscaledTime;}
                p=Blend(from,to,Mathf.Clamp01((Time.unscaledTime-changed)/follow));
            }
            shown=p;
            table.Show(p);pot.Present(p,!s.Laden);
            // The crane carries the pot only over the rail. Up from the bottom the hauler block does.
            fall.enabled=p.Phase==SetPhase.Landing;
            fall.SetPosition(0,craneTip);fall.SetPosition(1,new Vector3((float)p.HookS,(float)p.HookU,20));
        }
        // b with everything that moves placed between a and b. t: 0 at a, 1 at b.
        static CrabHaulHost.Pose Blend(CrabHaulHost.Pose a,CrabHaulHost.Pose b,float t)
        {
            double Mix(double x,double y)=>x+(y-x)*t;
            b.S=Mix(a.S,b.S);b.U=Mix(a.U,b.U);b.Angle=Mix(a.Angle,b.Angle);b.Tilt=Mix(a.Tilt,b.Tilt);
            b.EyeS=Mix(a.EyeS,b.EyeS);b.EyeU=Mix(a.EyeU,b.EyeU);b.HookS=Mix(a.HookS,b.HookS);b.HookU=Mix(a.HookU,b.HookU);
            b.BuoyS=Mix(a.BuoyS,b.BuoyS);b.BuoyU=Mix(a.BuoyU,b.BuoyU);b.BuoyF=Mix(a.BuoyF,b.BuoyF);
            b.GaffS=Mix(a.GaffS,b.GaffS);b.GaffU=Mix(a.GaffU,b.GaffU);b.GaffF=Mix(a.GaffF,b.GaffF);
            return b;
        }
        public void Dispose()
        {
            Dents.Dispose();
            if(Root)Object.Destroy(Root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
            foreach(var m in cut)Object.Destroy(m);
            Object.Destroy(circle);Object.Destroy(around);Object.Destroy(panes);
        }
    }
}
