using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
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
        Texture2D atlas;
        Material uniform,glass;
        int used;
        static Vector3 ReadPoint(BinaryReader reader)=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
        void Import(TextAsset source)
        {
            var swatches=new Dictionary<int,int>();
            var colors=new Color32[256*256];
            using var input=new MemoryStream(source.bytes);
            using var stream=new GZipStream(input,CompressionMode.Decompress);
            using var r=new BinaryReader(stream);
            if(r.ReadUInt32()!=0x314D3342)throw new InvalidDataException("Expected B3M1");
            for(int length=r.ReadByte();length>0;length=r.ReadByte()){
                var name=System.Text.Encoding.ASCII.GetString(r.ReadBytes(length));
                var offset=ReadPoint(r);
                int count=r.ReadInt32();
                if(count<=0||count>1000000||count%3!=0)throw new InvalidDataException(name);
                var vertices=new Vector3[count];
                var normals=new Vector3[count];
                var uv=new Vector2[count];
                var triangles=new int[count];
                for(int i=0;i<count;i++){
                    vertices[i]=ReadPoint(r);
                    normals[i]=new Vector3(r.ReadSByte(),r.ReadSByte(),r.ReadSByte())/127f;
                    var color=new Color32(r.ReadByte(),r.ReadByte(),r.ReadByte(),255);
                    // Matte inner trim on the wheelhouse posts reduces grazing sun glare.
                    if(name=="13_Bridge_base"&&vertices[i].y>1.97f&&vertices[i].z>15.9f&&color.r>180)
                        color=new Color32(120,133,133,255);
                    int rgb=color.r<<16|color.g<<8|color.b;
                    if(!swatches.TryGetValue(rgb,out int index)){
                        index=swatches.Count;swatches.Add(rgb,index);colors[index]=color;
                    }
                    uv[i]=new Vector2((index%256+.5f)/256,(index/256+.5f)/256);
                    triangles[i]=i%3==0?i:i%3==1?i+1:i-1;
                }
                if(fitted&&name=="02_Rescue")DropRing(vertices,offset,triangles);
                if(detailed)HeronFit.Leave(name,vertices,offset,triangles);
                var mesh=new Mesh{name=name,indexFormat=IndexFormat.UInt32,vertices=vertices,normals=normals,uv=uv,triangles=triangles};
                mesh.RecalculateBounds();meshes.Add(mesh);
                var obj=new GameObject(name);
                obj.transform.SetParent(deck,false);
                obj.transform.localPosition=offset;
                obj.AddComponent<MeshFilter>().sharedMesh=mesh;
                obj.AddComponent<MeshRenderer>().sharedMaterial=paint;
                if(detailed && HeronFit.Gone(name))obj.SetActive(false);
                parts.Add(name,obj.transform);
            }
            HeronSuit.Reserve(colors);palette.SetPixels32(colors);palette.Apply(false,true);
            paint.SetTexture("_BaseColorMap",palette);
            uniform=new Material(paint);
            // Optional UV32 extension. Empty tail is the B3.1 vertex palette.
            int first=stream.ReadByte();
            if(first>=0){
                if(first!='U'||r.ReadByte()!='V'||r.ReadByte()!='3'||r.ReadByte()!='2')
                    throw new InvalidDataException("Unknown B3 surface bundle");
                int size=r.ReadInt32();
                if(size<1||size>24000000)throw new InvalidDataException("Invalid atlas");
                atlas=new Texture2D(2,2,TextureFormat.RGBA32,true,false){name="Heron wear and decals",anisoLevel=4};
                if(!ImageConversion.LoadImage(atlas,r.ReadBytes(size),true))throw new InvalidDataException("Bad B3.2 JPEG");
                atlas.filterMode=FilterMode.Trilinear;
                paint.SetTexture("_BaseColorMap",atlas);
                foreach(var mesh in meshes){
                    var coords=new Vector2[mesh.vertexCount];
                    for(int i=0;i<coords.Length;i++)coords[i]=new Vector2(r.ReadUInt16()/65535f,r.ReadUInt16()/65535f);
                    mesh.uv=coords;
                }
            }
            if(instruments && atlas){
                instruments.SetTexture("_BaseColorMap",atlas);
                instruments.SetTexture("_EmissiveColorMap",atlas);
                Backlight("05_Helm",true);
                Backlight("Navigation",false);
            }
            foreach(var mesh in meshes)mesh.UploadMeshData(true);
        }

        // The main game has its own life ring that the crew can throw. Leave the printed one out of the stern post.
        static void DropRing(Vector3[] vertices,Vector3 offset,int[] triangles)
        {
            var ring=HeronHull.Rack.U()+Vector3.forward*HeronHull.Mid;
            for(int i=0;i<triangles.Length;i+=3){
                var gap=(vertices[triangles[i]]+vertices[triangles[i+1]]+vertices[triangles[i+2]])/3+offset-ring;
                float radius=new Vector2(gap.x,gap.y).magnitude;
                if(Mathf.Abs(gap.z)<.075f&&radius>.17f&&radius<.32f)triangles[i+1]=triangles[i+2]=triangles[i];
            }
        }

        // Repartition existing triangles only. Keep the surround, needle and buttons matte.
        void Backlight(string id,bool dial)
        {
            var part=parts[id];
            var mesh=part.GetComponent<MeshFilter>().sharedMesh;
            var index=mesh.triangles;
            var uv=mesh.uv;
            var surface=new List<int>(index.Length);
            var face=new List<int>();
            for(int i=0;i<index.Length;i+=3){
                var p=(uv[index[i]]+uv[index[i+1]]+uv[index[i+2]])/3;
                var dst=HeronOptics.Backlit(dial,p.x,p.y)?face:surface;
                dst.Add(index[i]);dst.Add(index[i+1]);dst.Add(index[i+2]);
            }
            if(face.Count!=(dial?120:4)*3){
                Debug.LogWarning("Unexpected B3.3 dial or display UVs in "+id);
                return;
            }
            mesh.subMeshCount=2;
            mesh.SetTriangles(surface,0,false);
            mesh.SetTriangles(face,1,false);
            part.GetComponent<MeshRenderer>().sharedMaterials=new[]{paint,instruments};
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
        // camera: moved only in the practice scene. source: the mesh bundle. coat, pane, dials: materials to copy.
        // hull: the main game's drawn hull, or null in the practice scene. detailed: see the field.
        public HeronView(Camera camera,TextAsset source,Material coat,Material pane,Material dials,Transform hull=null,bool detailed=false)
        {
            fitted=hull;this.detailed=detailed;eyes=camera;
            if(!fitted)eyes.fieldOfView=74;
            root=new GameObject("Heron motion").transform;if(hull)root.SetParent(hull,false);
            deck=new GameObject("B3 model").transform;deck.SetParent(root,false);deck.localPosition=Vector3.back*9;
            palette=new Texture2D(256,256,TextureFormat.RGBA32,false){filterMode=FilterMode.Point};
            paint=new Material(coat);
            if(dials)instruments=new Material(dials);
            Import(source);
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
            trawl?.Dispose();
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
        public FishSights Fish; // Where the fish it draws are listed. Null in the practice scene.
        TrawlView trawl;                      // Built when a boat with a trawl is first drawn. The practice scene has none.
        void Gear(HeronWatch w)
        {
            bool trawling=w.Trawl!=null&&w.Trawl.On; // The trawl is on the drum, not the ring net.
            float shoot=trawling?HeronTrawl.ShootSeconds:4,haul=trawling?HeronTrawl.HaulSeconds:6; // Winch seconds.
            float spin=w.NetPhase==1?(shoot-w.NetTime)*3:w.NetPhase==3?-(haul-w.NetTime)*3:0;
            var drum=parts["drum"];
            var hub=new Vector3(-2.07f,1.15f,1.07f);
            drum.localRotation=Quaternion.Euler(spin*Mathf.Rad2Deg,0,0);
            drum.localPosition=hub-drum.localRotation*hub;
            var net=parts["wing"];
            net.gameObject.SetActive(w.NetPhase!=0&&!trawling);
            if(w.NetPhase!=0&&!trawling){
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
            bool raw=w.Raw>0&&!(w.Trawl!=null&&w.Trawl.Table.Busy); // Fish waits on the sorting table. TrawlView draws shrimp there.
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
        // What this player's own hands hold in the last frame drawn. The main game puts its gloves there, see FishView.HoldLoad.
        public enum Load {None,Crate,Pusher}
        public Load Carried {get;private set;}
        // side: 0 left, 1 right. Hand: middle of what that hand holds. Elbow: where its arm comes from. Both turn with the load.
        public Transform Hand(int side)=>hands[side];
        public Transform Elbow(int side)=>arms[side];
        public void Draw(HeronWatch w,int me,float yaw,float pitch,bool outside)
        {
            Carried=Load.None;
            if(!fitted)root.SetPositionAndRotation(new Vector3(w.X,w.Heave,w.Z),Quaternion.Euler(-w.Pitch,w.Heading,w.Roll));
            Power(w.Power);
            Gear(w);Cargo(w);
            if(w.Trawl!=null){
                trawl??=new TrawlView(deck,paint,AddGear,Fish);
                trawl.Show(w,me,yaw,pitch,SeaLevel);
            }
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
                    var point=feet+rot*new Vector3(0,h.Duck?.52f:1.06f,.65f);
                    Box(point.x,point.y,point.z,angle);
                }
                if(i!=me)continue;
                var tool=Pusher(w,i);bool push=tool; // The pusher in these hands.
                var way=push?tool.localRotation:rot; // How the arms are turned. A pusher follows the camera slowly.
                bool free=!outside&&h.Stun<=0;
                bool grip=free&&!fitted;                 // The simple hands of the practice scene.
                bool crate=fitted&&h.Box;                // Gloves lie flat on its sides, thumbs along the rim. The practice hands are blocks beside it.
                if(free&&fitted&&(push||h.Box))Carried=push?Load.Pusher:Load.Crate;
                for(int j=0;j<2;j++){
                    int sign=2*j-1;
                    float y=(h.Duck?.58f:1.12f)-(h.Box?0:.27f);
                    float top=h.Duck?.61f:1.15f;         // Height of the gloves on a crate, just under its rim.
                    var end=crate&&!push?feet+way*new Vector3(sign*.242f,top,.59f):push?tool.localPosition+way*TrawlView.Grip(sign):feet+way*new Vector3(sign*.33f,y,h.Box?.55f:.32f); // Rises with a lifted blade.
                    var begin=feet+way*(push?new Vector3(sign*.28f,1.2f,-.25f):crate?new Vector3(sign*.56f,top+.02f,0):new Vector3(sign*.39f,y+.09f,0));
                    hands[j].SetLocalPositionAndRotation(end,way);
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
