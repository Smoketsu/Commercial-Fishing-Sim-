using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using static UnityEngine.Object;

namespace Minnow.Heron
{
    // One geometry bundle for both players. The source meshes use a Z reflection for Unity.
    // Without a parent this is the practice scene, which also moves the camera, crew and hull.
    // With a parent the main game already does that, and this only draws the boat and her machinery.
    sealed class HeronView
    {
        readonly Transform root,deck;
        readonly Dictionary<string,Transform> parts=new Dictionary<string,Transform>();
        readonly Transform[] boxes=new Transform[96],doors=new Transform[12],red=new Transform[12],
            green=new Transform[12],crew=new Transform[6],arms=new Transform[2],hands=new Transform[2],rollers=new Transform[6];
        readonly List<Mesh> meshes=new List<Mesh>();
        readonly Light[] lamps=new Light[4],bridge=new Light[2],work=new Light[4];
        Material instruments;
        bool? lit;
        readonly HeronSuit[] suits=new HeronSuit[6];
        readonly Camera eyes;
        readonly Material paint;
        readonly Texture2D palette;
        Texture2D atlas;                      // The bundle's own picture, unpacked here. Null when the scene has it as an asset.
        Material uniform,glass;
        int used;
        // bundle: the model's shapes. skin: its wear and decals as an ordinary picture, or null to unpack the bundle's own, which is slow and takes four times the memory.
        void Import(HeronBundle bundle,Texture2D skin)
        {
            palette.SetPixels32(bundle.Swatches);palette.Apply(false,true);
            paint.SetTexture("_BaseColorMap",palette);
            uniform=new Material(paint);
            if(bundle.Skin!=null){
                if(!skin){
                    skin=atlas=new Texture2D(2,2,TextureFormat.RGBA32,true,false){name="Heron wear and decals",anisoLevel=4};
                    if(!ImageConversion.LoadImage(atlas,bundle.Skin,true))throw new InvalidDataException("Bad B3.2 JPEG");
                    atlas.filterMode=FilterMode.Trilinear;
                }
                paint.SetTexture("_BaseColorMap",skin);
                if(instruments){
                    instruments.SetTexture("_BaseColorMap",skin);
                    instruments.SetTexture("_EmissiveColorMap",skin);
                }
            }
            foreach(var part in bundle.Parts){
                var obj=new GameObject(part.Name);
                obj.transform.SetParent(deck,false);
                obj.transform.localPosition=part.Offset;
                parts.Add(part.Name,obj.transform);
                if(detailed && HeronFit.Gone(part.Name)){obj.SetActive(false);continue;} // Never shown, so it needs no mesh.
                var mesh=new Mesh{name=part.Name,indexFormat=IndexFormat.UInt32,vertices=part.Points,normals=part.Normals,uv=part.Uv,triangles=part.Triangles};
                mesh.RecalculateBounds();meshes.Add(mesh);
                obj.AddComponent<MeshFilter>().sharedMesh=mesh;
                var look=obj.AddComponent<MeshRenderer>();look.sharedMaterial=paint;
                if(instruments && part.Lit!=null){
                    mesh.subMeshCount=2;
                    mesh.SetTriangles(part.Plain,0,false);
                    mesh.SetTriangles(part.Lit,1,false);
                    look.sharedMaterials=new[]{paint,instruments};
                }
                if(part.Name=="drum")Unwind(obj.transform,mesh);
                mesh.UploadMeshData(true);
            }
        }

        Transform wound;                      // The net on the drum, apart from the drum itself. Null before the model is in.
        static readonly Vector3 hub=new Vector3(-2.07f,1.15f,1.07f); // Middle of the net drum.
        // Takes the wound net out of the drum's mesh and makes it a part of its own, so that TrawlView can show its own instead. drum: that part. mesh: its shapes.
        void Unwind(Transform drum,Mesh mesh)
        {
            const float left=-2.92f,right=-1.22f,bare=.45f; // Inner faces of the drum's two cheeks, and a radius that the steel between them does not reach, metres.
            var points=mesh.vertices;
            var net=new List<int>();var steel=new List<int>(); // Triangles of each.
            var all=mesh.triangles;
            for(int i=0;i<all.Length;i+=3)
            {
                float across=0,far=0;            // Middle of the triangle along the axle, and how far from that it reaches. The model's net is a row of discs, so their sides start at the axle.
                for(int k=0;k<3;k++){var p=points[all[i+k]]-hub;across+=(p.x+hub.x)/3;far=Mathf.Max(far,new Vector2(p.y,p.z).magnitude);}
                var to=across>left && across<right && far>bare?net:steel;
                for(int k=0;k<3;k++)to.Add(all[i+k]);
            }
            mesh.SetTriangles(steel,0,false);
            var cloth=new Mesh{name="Wound net",indexFormat=IndexFormat.UInt32,vertices=points,normals=mesh.normals,uv=mesh.uv};
            cloth.SetTriangles(net,0);cloth.UploadMeshData(true);meshes.Add(cloth);
            wound=new GameObject("Wound net").transform;wound.SetParent(drum,false);
            wound.gameObject.AddComponent<MeshFilter>().sharedMesh=cloth;wound.gameObject.AddComponent<MeshRenderer>().sharedMaterial=paint;
        }
        Light Fixture(string name,Vector3 position,float range,Color tint)
        {
            var obj=new GameObject(name);
            obj.transform.SetParent(deck,false);
            obj.transform.localPosition=position;
            var bulb=obj.AddComponent<Light>();
            bulb.type=LightType.Point;
            if(!obj.GetComponent<HDAdditionalLightData>())obj.AddComponent<HDAdditionalLightData>();
            bulb.lightUnit=LightUnit.Candela;
            bulb.range=range;
            bulb.color=tint;
            bulb.shadows=LightShadows.None;
            return bulb;
        }

        void Power(bool on)
        {
            if(lit==on)return;
            lit=on;
            if(instruments)instruments.SetColor("_EmissiveColor",on?Color.white*3500f:Color.black);
            foreach(var lamp in lamps){
                lamp.intensity=on?18800:4800;
                lamp.color=on?new Color(.76f,.90f,1):new Color(1,.26f,.08f);
            }
            foreach(var fill in bridge)fill.intensity=on?8400:720;
            foreach(var lamp in work)lamp.intensity=on?14500:640;
            Glass(on?(Color?)null:new Color(1,.26f,.08f).linear*900,"HeronHold","HeronEngine"); // The emergency light's red.
        }
        // Gives the lamp glass of detailed models another glow. nits: its linear colour times its brightness, or null for the material's own. ids: the models.
        void Glass(Color? nits,params string[] ids)
        {
            var look=new MaterialPropertyBlock();
            if(nits.HasValue)look.SetVector("_EmissiveColor",nits.Value); // SetColor would convert the bright linear colour once more.
            foreach(string id in ids){
                var model=deck.Find(id);      // Null in an older scene.
                if(model)foreach(var part in model.GetComponentsInChildren<Renderer>(true))part.SetPropertyBlock(nits.HasValue?look:null);
            }
        }
        bool? decklit;                        // Whether the glass of the deck lamps glows. Null before the first call.
        // Lights the glass of the detailed deck lamps, or darkens it while the deck light is off. The mast's lanterns always glow.
        public void DeckLamps(bool on)
        {
            if(decklit==on)return;
            decklit=on;
            Glass(on?(Color?)null:Color.black,"HeronWheelhouse","HeronGantry");
        }
        readonly bool fitted;                 // Drawn on the main game's hull.
        readonly bool detailed;               // HeronFit will put detailed fittings aboard, so leave out the plain ones.
        public Transform Deck=>deck;          // Parent of every part. Model metres, Z from the transom.
        // camera: moved only in the practice scene. bundle, skin: see Import. coat, pane, dials: materials to copy.
        // hull: the main game's drawn hull, or null in the practice scene. detailed: see the field.
        public HeronView(Camera camera,HeronBundle bundle,Texture2D skin,Material coat,Material pane,Material dials,Transform hull=null,bool detailed=false)
        {
            fitted=hull;this.detailed=detailed;eyes=camera;
            if(!fitted)eyes.fieldOfView=74;
            root=new GameObject("Heron motion").transform;if(hull)root.SetParent(hull,false);
            deck=new GameObject("B3 model").transform;deck.SetParent(root,false);deck.localPosition=Vector3.back*9;
            palette=new Texture2D(256,256,TextureFormat.RGBA32,false){filterMode=FilterMode.Point};
            paint=new Material(coat);
            if(dials)instruments=new Material(dials);
            Import(bundle,skin);
            if(parts.TryGetValue("Wheelhouse_glazing",out var panes)){
                // Regenerate the scene to bind the HDRP transparent material.
                if(pane){
                    glass=new Material(pane);
                    panes.GetComponent<MeshRenderer>().sharedMaterial=glass;
                    panes.GetComponent<MeshRenderer>().shadowCastingMode=ShadowCastingMode.Off;
                }else panes.gameObject.SetActive(false);
            }
            Transform Copy(string id)=>Instantiate(parts[id],deck,false);
            for(int i=0;i<96;i++)boxes[i]=Copy("boxP"+i%4);
            for(int i=0;i<12;i++){doors[i]=Copy("swing");red[i]=Copy("warning");green[i]=Copy("toggle");}
            for(int i=0;i<6;i++){
                crew[i]=Copy("crewPlan");
                var suit=new Mesh{name="Oilskins "+i};
                meshes.Add(suit);crew[i].GetComponent<MeshFilter>().sharedMesh=suit;
                crew[i].GetComponent<MeshRenderer>().sharedMaterial=uniform;
                suits[i]=new HeronSuit(suit);
                rollers[i]=parts["Steel_Roll"+i/3+i%3];
            }
            // Hidden until Draw needs them. Nobody works the deck in port, so they would hang through the stern.
            for(int i=0;i<2;i++){hands[i]=Copy("palm");arms[i]=Copy("arm");hands[i].gameObject.SetActive(false);arms[i].gameObject.SetActive(false);}
            foreach(string id in new[]{"swing","camLever","toggle","warning","link","arm","palm","crewPlan","boxP0","boxP1","boxP2","boxP3"})
                parts[id].gameObject.SetActive(false);
            // Forward-facing consoles need light from aft, below the roof lip.
            var warm=new Color(1,.9f,.76f);
            var cool=new Color(.84f,.94f,1);
            bridge[0]=Fixture("Helm",new Vector3(-.82f,2.91f,14.08f),2.06f,warm);
            bridge[1]=Fixture("Plotter",new Vector3(.93f,2.91f,14.08f),2.06f,warm);
            work[0]=Fixture("Sort and cut",new Vector3(-1.22f,2.16f,5.44f),2.75f,cool);
            work[1]=Fixture("Pack",new Vector3(-1.22f,2.16f,7.84f),2.75f,cool);
            work[2]=Fixture("Feed",new Vector3(.82f,2.2f,8.12f),2.55f,warm);
            work[3]=Fixture("Winch",new Vector3(-.36f,2.32f,2.59f),2.88f,warm);
            for(int i=0;i<lamps.Length;i++)
                lamps[i]=Fixture("Hold lamp",new Vector3(0,-.31f,3.9f+3*i),5,cool);
            Power(true);
        }
        public void Dispose()
        {
            foreach(var mesh in meshes)Destroy(mesh);
            trawl?.Dispose();poles?.Dispose();
            if(instruments)Destroy(instruments);
            Destroy(palette);Destroy(paint);Destroy(uniform);if(atlas)Destroy(atlas);if(glass)Destroy(glass);
            if(root)Destroy(root.gameObject);
        }
        static void Set(Transform obj,float x,float y,float z,float yaw=0,float tilt=0)
        {
            obj.gameObject.SetActive(true);
            obj.SetLocalPositionAndRotation(new Vector3(x,y,z),Quaternion.Euler(0,yaw,tilt));
        }
        void Box(float x,float y,float z,float yaw=0,float tilt=0)=>Set(boxes[used++],x,y,z,yaw,tilt);
        void Visible(string id,bool show)=>parts[id].gameObject.SetActive(show);
        void Lift(string id,float y){
            var obj=parts[id];var p=obj.localPosition;p.y=y;obj.localPosition=p;
        }
        public System.Func<Vector3,float> SeaLevel; // Height of the drawn sea at a world point. Null in the practice scene.
        public System.Func<string,Transform,Vector3,float,Transform> AddGear; // Copies a detailed model, see ShipView. Null in the practice scene.
        public FishView.Rig Rod; // A rod of the main game, whose splashes the fish in the nets copy. Null in the practice scene.
        public FishSights Fish; // Where the fish it draws are listed. Null in the practice scene.
        TrawlView trawl;                      // Built when a boat with a trawl is first drawn. The practice scene has none.
        PoleView poles;                       // The poles and the bait well. Built when they are first drawn, in Noio Bay.
        void Gear(HeronWatch w)
        {
            bool trawling=w.Trawl!=null&&w.Trawl.On; // The trawl is on the drum, not the ring net.
            float shoot=trawling?HeronTrawl.ShootSeconds:HeronWatch.RingShoot,haul=trawling?HeronTrawl.HaulSeconds:HeronWatch.RingHaul; // Winch seconds.
            // Turn of the net drum, radians. Aboard it follows the net that runs over it. Only the practice scene, which draws no such net, turns it by the clock.
            float spin=trawl!=null&&w.Trawl!=null?trawl.Turned:w.NetPhase==1?-(shoot-w.NetTime)*3:w.NetPhase==3?(haul-w.NetTime)*3:0;
            var drum=parts["drum"];
            drum.localRotation=Quaternion.Euler(spin*Mathf.Rad2Deg,0,0);
            drum.localPosition=hub-drum.localRotation*hub;
            if(wound)wound.gameObject.SetActive(w.Trawl==null); // Aboard, TrawlView draws the net on the drum, coil by coil.
            var net=parts["wing"];
            bool plain=w.NetPhase!=0&&w.Trawl==null; // Only the practice scene shows the ring as one stiff model. Aboard, TrawlView draws it.
            net.gameObject.SetActive(plain);
            if(plain){
                // Lie on the swell. The floats stand only 11 cm proud, so a level ring would sink into every crest.
                var ring=deck.TransformPoint(-10,0,2);
                var turn=Quaternion.Euler(0,w.Heading,0);
                Vector3 Rim(Vector3 way){ // The sea's surface at the edge of the ring, in this direction.
                    var p=ring+turn*way*HeronShip.RingRadius;
                    p.y=SeaLevel!=null?SeaLevel(p):.11f*Mathf.Sin(w.Time);return p;
                }
                Vector3 fore=Rim(Vector3.forward),aft=Rim(Vector3.back),right=Rim(Vector3.right),left=Rim(Vector3.left);
                net.position=(fore+aft+right+left)/4;
                net.rotation=Quaternion.LookRotation(fore-aft,Vector3.Cross(fore-aft,right-left));
            }
            net.localScale=Vector3.one*(w.NetPhase==1?1-w.NetTime/shoot:w.NetPhase==3?w.NetTime/haul:1);
            bool raw=w.Raw>0&&!(w.Trawl!=null&&(w.Trawl.Table.Busy||w.Trawl.Shuck.Busy)); // Fish waits on the sorting table. TrawlView draws shrimp and scallops there.
            Set(parts["shoal"],raw?-2.38f:-2.08f,1.008f,raw?5.17f:w.Sorted>0?6.67f:8.17f);
            Visible("shoal",(w.Trawl==null||w.Trawl.Bench.Count==0||w.Trawl.BenchKind==(MarketFish)(byte)ShrimpGround.Kind)&&(raw||w.Sorted+w.Cut>0&&!(w.Trawl!=null&&w.Trawl.ShrimpNext))); // TrawlView draws the real fish and the shrimp of a box.
            bool stop=w.Locked||w.Damage||w.Fault!=0||!w.Power;
            Visible("light0",stop);Visible("light1",!stop&&!w.CanFeed);Visible("light2",w.CanFeed);
            Visible("slot0",w.Waiting>0);Visible("slot1",w.Waiting>1);
            Lift("gate0",w.CanFeed?.8f:1.01f);Lift("gate1",w.Waiting>0&&w.Drop<=0&&w.Fault!=1?-1.54f:-1.31f);
            float a=w.Wind*4*Mathf.PI;
            parts["crank"].localRotation=Quaternion.Euler(a*Mathf.Rad2Deg,0,0);
            parts["brake"].localRotation=Quaternion.Euler(w.Brake?69:0,0,0);
            parts["grip"].localPosition=new Vector3(1.073f,-1.767f-.153f*Mathf.Sin(a),8.67f+.153f*Mathf.Cos(a));
            Visible("Steel_Hold",!w.Panel);Visible("Mist_Hold",!w.Panel);
            foreach(var roller in rollers)roller.localRotation=Quaternion.Euler(0,0,w.Drop*1146);
        }
        void Cargo(HeronWatch w)
        {
            used=0;
            for(int i=0;i<12;i++){
                int side=HeronDeck.Side(i);float z=HeronDeck.BayZ[i];
                Set(doors[i],1.084f*side,0,z-.34f,-side*159*w.Gate[i]);
                Set(w.Shut[i]?green[i]:red[i],1.023f*side,-1.209f,z+.329f);
                (w.Shut[i]?red[i]:green[i]).gameObject.SetActive(false);
                for(int j=0;j<w.Count[i];j++)
                    Box(side*(j<4?1.917f:1.398f),-1.958f+j%4*.294f,z,side<0?180:0);
            }
            for(int j=0;j<2;j++){
                float y=-1.45f+j*.46f;
                if(j==w.Waiting-1)y=w.Fault==1?-1.105f-.345f*w.Wind:Mathf.Lerp(y,.88f,w.Drop);
                Lift("skid"+j,y);Visible("skid"+j,j<w.Waiting);
                if(j<w.Waiting)Box(1.57f,y+.147f,8.67f,0,w.Fault==1?6.3f*(1-w.Wind):0);
            }
            foreach(var b in w.Loose)if(b.On)Box(b.X,HeronDeck.Floor+b.Y,b.Z,0,b.Tilt);
        }
        // The pusher that crew slot seat holds in the last frame drawn, or null.
        public Transform Pusher(HeronWatch w,int seat)=>w.Trawl==null?null:trawl?.Held(w.Trawl,seat);
        // The needle that crew slot seat mends the net with, see MendView.Held.
        public Transform Needle(HeronWatch w,int seat)=>w.Trawl==null?null:trawl?.Needle(w.Trawl,seat);
        // The same for a fishing pole, see PoleView.Grip.
        public Transform Pole(HeronWatch w,int seat)=>w.Poles==null?null:poles?.Held(w.Poles,seat);
        // What this player's own hands hold in the last frame drawn. The main game puts its gloves there, see FishView.HoldLoad.
        public enum Load {None,Crate,Pusher,Pole}
        public Load Carried {get;private set;}
        // side: 0 left, 1 right. Hand: middle of what that hand holds. Elbow: where its arm comes from. Both turn with the load.
        public Transform Hand(int side)=>hands[side];
        public Transform Elbow(int side)=>arms[side];
        // Middle of the crate that crew member h carries, deck metres. yaw: where they face, degrees.
        public static Vector3 Crate(Hand h,float yaw)=>new Vector3(h.Pos.X,h.Pos.Y,h.Pos.Z)+Quaternion.Euler(0,yaw,0)*new Vector3(0,h.Duck?.52f:1.06f,.65f);
        public void Draw(HeronWatch w,int me,float yaw,float pitch,bool outside)
        {
            Carried=Load.None;
            if(!fitted)root.SetPositionAndRotation(new Vector3(w.X,w.Heave,w.Z),Quaternion.Euler(-w.Pitch,w.Heading,w.Roll));
            Power(w.Power);
            Cargo(w);
            if(w.Trawl!=null){
                trawl??=new TrawlView(deck,paint,AddGear,Fish,Rod,SeaLevel);
                trawl.Show(w,me,yaw,pitch,SeaLevel);
            }
            Gear(w);                             // After TrawlView, which tells how far the drum has turned.
            if(w.Poles!=null){
                poles??=new PoleView(deck,paint,AddGear);
                poles.Show(w,me,yaw,SeaLevel);
            }
            poles?.Visible(w.Poles!=null);
            if(me<0||!w.Crew[me].Active) // Off the deck the loop below never reaches the arms.
                for(int j=0;j<2;j++){arms[j].gameObject.SetActive(false);hands[j].gameObject.SetActive(false);}
            for(int i=0;i<6;i++){
                var h=w.Crew[i];var p=h.Pos;
                bool show=!fitted&&h.Active&&(i!=me||outside)&&!(outside&&h.Lower);
                crew[i].gameObject.SetActive(show);
                if(!h.Active)continue;
                float angle=i==me?yaw:h.Yaw;
                if(show){
                    suits[i].Draw(w,i);
                    Set(crew[i],p.X,p.Y,p.Z,angle);
                    crew[i].localScale=new Vector3(1,h.Stun>0?.4f:h.Duck?.65f:1,1);
                }
                var rot=Quaternion.Euler(0,angle,0);
                var feet=new Vector3(p.X,p.Y,p.Z);
                if(h.Box){
                    var point=Crate(h,angle);
                    Box(point.x,point.y,point.z,angle);
                }
                if(i!=me)continue;
                var tool=Pusher(w,i);bool push=tool; // The pusher in these hands.
                var pole=Pole(w,i);                  // Or the fishing pole.
                var way=push?tool.localRotation:rot; // How the arms are turned. A pusher follows the camera slowly.
                bool free=!outside&&h.Stun<=0;
                bool grip=free&&!fitted;                 // The simple hands of the practice scene.
                bool crate=fitted&&h.Box;                // Gloves lie flat on its sides, thumbs along the rim. The practice hands are blocks beside it.
                if(free&&fitted&&(push||pole||h.Box))Carried=push?Load.Pusher:pole?Load.Pole:Load.Crate;
                for(int j=0;j<2;j++){
                    int sign=2*j-1;
                    float y=(h.Duck?.58f:1.12f)-(h.Box?0:.27f);
                    float top=h.Duck?.61f:1.15f;         // Height of the gloves on a crate, just under its rim.
                    var end=crate&&!push?feet+way*new Vector3(sign*.242f,top,.59f):push?tool.localPosition+way*TrawlView.Grip(sign):feet+way*new Vector3(sign*.33f,y,h.Box?.55f:.32f); // Rises with a lifted blade.
                    if(pole)end=pole.localPosition+pole.localRotation*PoleView.Grip(sign);
                    var begin=feet+way*(push||pole?new Vector3(sign*.28f,1.2f,-.25f):crate?new Vector3(sign*.56f,top+.02f,0):new Vector3(sign*.39f,y+.09f,0));
                    hands[j].SetLocalPositionAndRotation(end,pole?pole.localRotation:way);
                    arms[j].SetLocalPositionAndRotation(begin,Quaternion.FromToRotation(Vector3.up,end-begin));
                    arms[j].localScale=new Vector3(1,(end-begin).magnitude,1);
                    arms[j].gameObject.SetActive(grip);
                    hands[j].gameObject.SetActive(grip);
                }
                if(fitted)continue;
                if(outside){
                    eyes.transform.position=root.position+Quaternion.Euler(0,w.Heading-yaw-45,0)*new Vector3(0,10,-20);
                    eyes.transform.LookAt(root.position);
                }else{
                    var eye=feet+Vector3.up*(h.Stun>0?.68f:h.Duck?1.04f:1.63f);
                    eyes.transform.SetPositionAndRotation(deck.TransformPoint(eye),root.rotation*Quaternion.Euler(pitch,yaw,0));
                }
            }
            while(used<boxes.Length)boxes[used++].gameObject.SetActive(false);
        }
    }
}
