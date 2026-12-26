using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    /// <summary>
    /// The view behind the main menu, at sunrise: the bell buoy that carries the options, seals on a rock, a whale's tail, gulls,
    /// a shark now and then, and Tin Minnow far off with her lines out. Sky, mountains and shores are one painted picture.
    /// It stands on the open sea, far from every coast, so nothing of Gull Inlet shows.
    /// Presentation only. TrialBuilder places it switched off, and SeaTrial shows it while nobody is connected.
    /// SeaTrial.MainMenu.cs writes the words on the boards. Tools/Menu makes the models and the picture. Guide: Docs/Main-Menu.md.
    /// </summary>
    public sealed class MenuScene : MonoBehaviour
    {
        public const int Quit=7,Boards=8;       // Boards 0 to 6 hang from top to bottom. The last is the small one on the float.
        const float Lens=31;                    // Height of the camera's view, degrees.
        const float Pitch=-5.4f;                // Slightly up, degrees.
        const float Half=.493f;                 // Half the width of a 16:9 view, one metre ahead of the camera.
        const float Span=1.05f,Foot=-.03f;      // Half the picture's width and its lower edge, one metre ahead. Same as in backdrop.py.
        const float SunSide=13.85f,SunHigh=6.2f; // Where the sun stands in the picture, degrees right of the view and above the sea.
        static readonly Vector3 Eye=new Vector3(0,2.3f,6000);    // The camera, world metres. It looks along +Z.
        static readonly float[] Tilts={1.4f,-1.5f,1.1f,-1.3f,1.2f,-1,1.4f,-4}; // Crooked nails, degrees, one for each board.
        // Foam behind the fin, front to back: metres behind it, half width in metres, thickness.
        static readonly float[] Back={-.7f,-.3f,.2f,1,2,3.4f,5},Wide={.08f,.25f,.35f,.42f,.5f,.6f,.7f},Froth={0,1.1f,1.4f,1.1f,.8f,.4f,0};

        /// <summary>A strip of white water on the sea, three points across. Drawn with the wake's own shader.</summary>
        sealed class Strip
        {
            public Mesh Mesh;public MeshRenderer Sheet;     // Its shape, and what draws it.
            public Vector3[] Points;                        // World metres.
            public Vector4[] Looks;                         // For SailingFoam.shader, as in SharkView: across, along, thickness, 1.
        }

        /// <summary>A ring of foam round something that stands in the water.</summary>
        struct Collar
        {
            public Strip Strip;
            public Transform About;                         // What it follows, or null when it stays at At.
            public Vector3 At;
            public float Wide,Deep;                         // Half its size across the view and along it, metres.
            public float Rise;                              // How high the foam climbs up it, metres.
        }

        public Transform buoy;                  // The model, set by TrialBuilder. Front along +Z.
        public Texture picture;                 // The far view. Set by TrialBuilder.
        public Shader backdrop;                 // Draws it. Set by TrialBuilder.
        Transform bell,clapper,shark,tail;      // Moving parts, and the animals that come with the buoy. tail: the whale's.
        readonly Transform[] boards=new Transform[Boards];
        readonly Vector3[] homes=new Vector3[Boards];   // Where each board hangs, in the buoy's metres.
        readonly Bounds[] shapes=new Bounds[Boards];    // Size of each board, in its own metres.
        readonly float[] lit=new float[Boards];         // How far each board has slid out, 0 to 1.
        MaterialPropertyBlock tint;             // Brightens the board under the pointer.
        Vector2 sway,push;                      // Lurch of the buoy after a click, degrees forward and sideways, and its speed.
        float swing,swingPush,level;            // Bell's swing in degrees and its speed. Smoothed height of the sea at the buoy, and its slope.
        Vector3 slope=Vector3.up;               // Smoothed direction of the sea's surface there.
        bool fresh=true;                        // The next frame is the first, so nothing is smoothed.
        readonly List<Transform> gulls=new List<Transform>(),wings=new List<Transform>(); // Each gull has two wings.
        readonly List<Transform> heads=new List<Transform>();   // Heads of the seals.
        Transform gear;                         // Rods, lines and floats of the distant boat.
        readonly List<Material> paints=new List<Material>();    // Made here, destroyed with the scene.
        readonly List<Strip> strips=new List<Strip>();          // Every piece of white water.
        readonly List<Collar> collars=new List<Collar>();
        Strip wash;                             // The one behind the shark's fin.
        Material foam;                          // The wake's material in the light of this scene.
        Mesh pane;                              // The picture's sheet, one metre ahead of the camera.
        ShipView painted;                       // The boat while she wears her menu colours, or null.
        HDAdditionalCameraData view;            // The camera while its edges are smoothed for the menu, or null.
        HDAdditionalCameraData.AntialiasingMode edges; // Its own setting.
        Ocean sea;                              // Whose sun this scene holds now, or null.
        bool sunKnown;Quaternion sunTurn;float sunWide; // The sun's own direction and width in degrees, once they are known.
        float passAt;                           // When the next shark comes, seconds of Time.time.
        AudioSource ding;

        /// <summary>A point on the water. far: metres ahead of the camera. across: -1 is the left edge of a 16:9 view, 1 the right.</summary>
        static Vector3 At(float far,float across)
        {
            return new Vector3(Eye.x+far*Half*across,0,Eye.z+far);
        }
        void Awake()
        {
            Transform Part(string name)
            {
                var t=buoy.Find(name);
                if(!t)throw new System.InvalidOperationException("The menu buoy has no "+name+". Run Tools/Menu/buoy.py.");
                return t;
            }
            for(int i=0;i<Boards;i++)
            {
                boards[i]=Part(i==Quit?"Board Quit":"Board "+i);
                homes[i]=boards[i].localPosition;shapes[i]=boards[i].GetComponent<MeshFilter>().sharedMesh.bounds;
            }
            tint=new MaterialPropertyBlock();
            bell=Part("Bell");clapper=Part("Clapper");shark=Part("Shark");tail=Part("Fluke");
            shark.SetParent(transform,true);tail.SetParent(transform,true);tail.localScale=Vector3.one*1.25f;
            // The models look along +Z like the buoy, so a half turn faces them to the camera.
            var stone=At(16.5f,.6f);
            void Rest(Transform piece,Vector3 at,float yaw){piece.SetParent(transform,true);piece.SetPositionAndRotation(stone+at,Quaternion.Euler(0,yaw,0));}
            Rest(Part("Rock"),Vector3.zero,180);
            for(int i=0;i<2;i++)
            {
                var seal=Part("Seal "+i);var head=Part("Seal "+i+" head");
                head.SetParent(seal,true);heads.Add(head);
                Rest(seal,i==0?new Vector3(-.15f,.5f,-.25f):new Vector3(.85f,.46f,0),i==0?-48:-120);
                if(i==1)seal.localScale=Vector3.one*.72f;
            }
            var bird=Part("Bird");
            Part("Bird wing 0").SetParent(bird,true);Part("Bird wing 1").SetParent(bird,true);
            bird.SetParent(transform,true);
            for(int i=0;i<3;i++)
            {
                var gull=i==0?bird:Instantiate(bird,transform);
                gulls.Add(gull);wings.Add(gull.Find("Bird wing 0"));wings.Add(gull.Find("Bird wing 1"));
            }
            PaintBackdrop();
            var glass=Part("Lamp").GetComponent<Renderer>().material; // Its own copy, so only the lantern glows.
            glass.SetFloat("_EmissiveExposureWeight",0);glass.SetVector("_EmissiveColor",new Vector4(1.6f,.8f,.25f,1));
            paints.Add(glass);
            ding=new GameObject("Menu bell").AddComponent<AudioSource>(); // On its own, so the last ring outlives the menu.
            ding.playOnAwake=false;ding.spatialBlend=0;
            passAt=Time.time+12;
        }
        // The picture stands twice on the same lines of sight: far off, and at the shoreline with only the land cut out. So the sea,
        // the boat and the animals pass before or behind the right parts of it.
        void PaintBackdrop()
        {
            if(!picture || !backdrop){Debug.LogWarning("The menu has no far view. Generate Sea Trial again.");return;}
            float high=Foot+2*Span*picture.height/picture.width; // Upper edge, one metre ahead.
            pane=new Mesh{name="Menu backdrop",vertices=new[]{new Vector3(-Span,Foot,1),new Vector3(Span,Foot,1),new Vector3(-Span,high,1),new Vector3(Span,high,1)},
                uv=new[]{Vector2.zero,Vector2.right,Vector2.up,Vector2.one},triangles=new[]{0,2,1, 1,2,3}};
            pane.RecalculateBounds();
            for(int cut=0;cut<2;cut++)
            {
                var paint=new Material(backdrop){name="Menu backdrop",hideFlags=HideFlags.DontSave};
                paint.SetTexture("_Picture",picture);paint.SetFloat("_Cut",cut);
                paint.renderQueue+=cut;                         // The land goes on top.
                paints.Add(paint);
                var sheet=new GameObject(cut==0?"Sky":"Land",typeof(MeshFilter),typeof(MeshRenderer));
                sheet.transform.SetParent(transform,false);sheet.transform.position=Eye;
                sheet.transform.localScale=Vector3.one*(cut==0?3000:165); // Metres away. The land's water line lies at 165.
                sheet.GetComponent<MeshFilter>().sharedMesh=pane;
                var draw=sheet.GetComponent<MeshRenderer>();
                draw.sharedMaterial=paint;draw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;draw.receiveShadows=false;
            }
        }
        // Holds the game's own sun low and gold. Every frame, because the weather may write its own light meanwhile.
        void Sunrise(Ocean ocean)
        {
            if(!ocean.sun)return;
            sea=ocean;var sun=ocean.sun;var data=sun.GetComponent<HDAdditionalLightData>();
            if(!sunKnown){sunKnown=true;sunTurn=sun.transform.rotation;sunWide=data.angularDiameter;} // Once, before any trip has turned it.
            sun.intensity=22000;sun.color=new Color(1,.62f,.32f).gamma; // Lux, and a linear colour.
            ocean.Tint();
            sun.transform.rotation=Quaternion.Euler(SunHigh,180+SunSide,0);
            data.angularDiameter=2.7f;                          // As wide as the painted disc, for a soft path on the water.
        }
        // Stronger blue and cream on Tin Minnow, because her own steel greys fade to nothing in the haze. on: false gives them back.
        void Paint(bool on)
        {
            foreach(var part in painted.hull.GetComponentsInChildren<Renderer>(true))
            {
                var finishes=part.sharedMaterials;          // HullBake names each after its finish.
                for(int i=0;i<finishes.Length;i++)
                {
                    string name=finishes[i]?finishes[i].name:"";
                    if(name!="Hull-Skin" && name!="Hull-House")continue;
                    // Linear colours, multiplied with the plating's texture.
                    tint.SetVector("_BaseColor",name=="Hull-Skin"?new Vector4(.2f,.65f,.95f,1):new Vector4(1,.93f,.78f,1));
                    part.SetPropertyBlock(on?tint:null,i);
                }
            }
        }
        // Gives the sun, the boat's own paint and the camera's setting back. The sea writes its strength and colour itself, as the weather may have changed behind the menu.
        void OnDisable()
        {
            if(view)view.antialiasing=edges;
            view=null;
            if(painted && painted.hull){Paint(false);painted=null;}
            if(!sea || !sea.sun)return;
            sea.sun.transform.rotation=sunTurn;
            sea.sun.GetComponent<HDAdditionalLightData>().angularDiameter=sunWide;
            sea.Relight();sea=null;
        }
        void OnDestroy()
        {
            foreach(var m in paints)Destroy(m);
            foreach(var s in strips)Destroy(s.Mesh);
            if(pane)Destroy(pane);
            if(ding)Destroy(ding.gameObject);
        }

        // Rigs the distant boat and lays the white water. Once, on the first showing.
        void Furnish(Ocean ocean)
        {
            var lit=Shader.Find("HDRP/Lit");
            var rod=NetRigView.Paint(paints,lit,"Menu rod",new Color(.75f,.35f,.08f));
            var cord=NetRigView.Paint(paints,lit,"Menu line",new Color(.85f,.82f,.7f),0);
            var cork=NetRigView.Paint(paints,lit,"Menu float",new Color(.9f,.25f,.04f),0);
            gear=NetRigView.Group(transform,"Lines out",Vector3.zero);
            for(int i=0;i<4;i++)
            {
                float side=i%2==0?-1:1,z=i<2?-1.2f:-4.6f,reach=i<2?4.2f:3.4f; // Which rail, place along it, and how far the rod leans out.
                var tip=new Vector3(side*(2.1f+reach),4.3f,z-1.2f);
                Rope(rod,.14f,new Vector3(side*2.1f,1.9f,z),new Vector3(side*(2.1f+reach*.55f),3.35f,z-.6f),tip);
                var end=new Vector3(tip.x+side*2.2f,-.75f,tip.z-5); // On the water, .8 m under the hull's middle.
                var mid=Vector3.Lerp(tip,end,.5f);mid.y-=.5f;
                Rope(cord,.11f,tip,mid,end);
                NetRigView.Part(gear,PrimitiveType.Sphere,cork,end,Vector3.one*.4f);
            }
            wash=Lay("Shark wash",Back.Length);
            void Round(Transform about,float x,float z,float wide,float deep,float rise=0)=>
                collars.Add(new Collar{Strip=Lay("Foam ring",33),About=about,At=At(16.5f,.6f)+new Vector3(x,0,z),Wide=wide,Deep=deep,Rise=rise});
            Round(buoy,0,0,1.9f,1.9f);Round(tail,0,0,.6f,.7f,.8f); // Flat foam cannot be seen that far off, so it climbs the tail and hides where the water cuts it.
            
            Round(null,0,0,1.95f,1.2f);Round(null,1.75f,.5f,1.05f,.85f);Round(null,-1.9f,-.3f,.5f,.45f); // The rock and its two small ones.
        }
        // A new strip of white water. rows: how many times it is three points across.
        Strip Lay(string name,int rows)
        {
            var strip=new Strip{Mesh=new Mesh{name=name},Points=new Vector3[rows*3],Looks=new Vector4[rows*3]};
            strip.Mesh.MarkDynamic();
            var corners=new List<int>();
            for(int n=0;n<rows*3-3;n++)if(n%3<2)corners.AddRange(new[]{n,n+1,n+3, n+3,n+1,n+4});
            strip.Mesh.vertices=strip.Points;strip.Mesh.SetUVs(0,strip.Looks);strip.Mesh.SetTriangles(corners,0);
            var piece=new GameObject(name,typeof(MeshFilter),typeof(MeshRenderer));
            piece.transform.SetParent(transform,false);piece.GetComponent<MeshFilter>().sharedMesh=strip.Mesh;
            strip.Sheet=piece.GetComponent<MeshRenderer>();
            strip.Sheet.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;strip.Sheet.receiveShadows=false;
            strips.Add(strip);return strip;
        }
        void Rope(Material paint,float thick,params Vector3[] path)
        {
            var line=NetRigView.Group(gear,"Line",Vector3.zero).gameObject.AddComponent<LineRenderer>();
            line.useWorldSpace=false;line.sharedMaterial=paint;line.widthMultiplier=thick;
            line.positionCount=path.Length;line.SetPositions(path);
        }

        /// <summary>Draws one frame. chosen: the board under the pointer, or -1.</summary>
        public void Show(Camera eye,Ocean ocean,ShipView ship,int chosen)
        {
            if(!gameObject.activeSelf){gameObject.SetActive(true);fresh=true;}
            if(!gear)Furnish(ocean);
            if(!foam && ocean.contact && ocean.contact.Foam)
            {
                foam=new Material(ocean.contact.Foam);
                foam.SetVector("_FoamLight",new Vector4(8200,6500,5000,1/1800f)); // Cream in this light, and the haze of "Menu sky".
                paints.Add(foam);foreach(var strip in strips)strip.Sheet.sharedMaterial=foam;
            }
            Sunrise(ocean);
            float dt=Mathf.Min(Time.deltaTime,.05f),t=Time.time;
            eye.fieldOfView=Lens;
            eye.transform.SetPositionAndRotation(Eye,Quaternion.Euler(Pitch,0,0));

            // Keeps the buoy the same distance from the left edge on wide and narrow screens.
            float across=.229f-Mathf.Tan(Lens*.5f*Mathf.Deg2Rad)*eye.aspect;
            var at=Eye+new Vector3(across,0,1)*16.1f;
            float height=ocean.DisplayPlane(at.N(),out var surface),ease=fresh?1:1-Mathf.Exp(-dt*3);
            level=Mathf.Lerp(level,height,ease);slope=Vector3.Slerp(slope,surface,ease);
            push+=(-26*sway-2.2f*push)*dt;sway+=push*dt;            // A heavy float: about one slow rock each second.
            at.y=level-.05f;
            buoy.SetPositionAndRotation(at,Quaternion.FromToRotation(Vector3.up,Vector3.Slerp(Vector3.up,slope,.6f))*
                Quaternion.Euler(0,168,0)*Quaternion.Euler(1+sway.x+1.2f*Mathf.Sin(t*.9f),0,-2.5f+sway.y+1.6f*Mathf.Sin(t*.7f)));
            swingPush+=(-60*swing-1.3f*swingPush-14*push.x)*dt;swing=Mathf.Clamp(swing+swingPush*dt,-32,32);
            bell.localRotation=Quaternion.Euler(swing,0,.5f*swing);
            clapper.localRotation=Quaternion.Euler(-.35f*swing,0,-.2f*swing); // Lags, so it meets the side of the bell.
            for(int i=0;i<Boards;i++)
            {
                lit[i]=Mathf.MoveTowards(lit[i],i==chosen?1:0,dt*7);
                float slide=Mathf.SmoothStep(0,1,lit[i]);           // Slides towards the viewer and grows a little.
                boards[i].localPosition=homes[i]+Vector3.forward*(.16f*slide);
                boards[i].localRotation=Quaternion.Euler(0,0,Tilts[i]*(1-slide)+.4f*Mathf.Sin(t*1.3f+i));
                boards[i].localScale=Vector3.one*(1+.05f*slide);
                tint.SetColor("_BaseColor",Color.Lerp(Color.white,new Color(1.45f,1.4f,1.25f),slide));
                boards[i].GetComponent<Renderer>().SetPropertyBlock(tint);
            }

            // Tin Minnow, far off, stern to the open sea.
            var berth=At(150,.435f);berth.y=.8f+.12f*Mathf.Sin(t*.8f);
            var turn=Quaternion.Euler(1.2f*Mathf.Sin(t*.6f),-68,2*Mathf.Sin(t*.75f));
            ship.Idle(berth,turn);
            if(!painted){painted=ship;Paint(true);}
            if(!view && eye.TryGetComponent(out view))
            {
                edges=view.antialiasing;view.antialiasing=HDAdditionalCameraData.AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            }
            gear.SetPositionAndRotation(berth,turn);
            Animals(t,ocean);
            Shark(t,ocean);
            foreach(var collar in collars)Lap(collar,t,ocean);
            fresh=false;
        }
        void Animals(float t,Ocean ocean)
        {
            for(int i=0;i<heads.Count;i++)heads[i].localRotation=Quaternion.Euler(0,30*Mathf.Sin(t*.23f+i*2),8*Mathf.Sin(t*.4f+i));
            // The whale: every 34 seconds its tail rises, stands for a moment and slides under.
            float turn=t%34,up=Mathf.SmoothStep(0,1,(turn-2)/3)*Mathf.SmoothStep(0,1,(16-turn)/5); // up: 1 stands clear, 0 is out of sight.
            if(tail.gameObject.activeSelf!=up>0)tail.gameObject.SetActive(up>0);
            if(up>0)
            {
                var p=At(56,.1f);p.y=ocean.DisplayHeight(p.N())-4.6f*(1-up);
                tail.SetPositionAndRotation(p,Quaternion.Euler(0,196,0)*Quaternion.Euler(-10-12*(1-up),0,3*Mathf.Sin(t*.7f)));
            }
            for(int i=0;i<gulls.Count;i++)
            {
                float round=t*(.2f-.03f*i)+i*1.9f,reach=4+2*i;      // Place round the circle in radians, and its radius in metres.
                var middle=At(30+15*i,.12f+.1f*i)+Vector3.up*(8.4f+1.7f*i);
                var way=new Vector3(-Mathf.Sin(round),0,Mathf.Cos(round)); // Along the circle, leaning into the turn.
                gulls[i].SetPositionAndRotation(middle+new Vector3(Mathf.Cos(round)*reach,.6f*Mathf.Sin(t*.5f+i),Mathf.Sin(round)*reach),
                    Quaternion.LookRotation(way)*Quaternion.Euler(0,0,16)*Quaternion.Euler(0,90,0)); // The beak is along the model's -X.
            }
            for(int i=0;i<wings.Count;i++)
            {
                float glide=Mathf.SmoothStep(0,1,Mathf.Sin(t*.6f+i/2)*3); // 1: wings held still.
                wings[i].localRotation=Quaternion.Euler((i%2==0?-1:1)*Mathf.Lerp(28,3,glide)*Mathf.Sin(t*9+i/2),0,0);
            }
        }
        // Foam that laps round something in the water.
        void Lap(in Collar collar,float t,Ocean ocean)
        {
            var strip=collar.Strip;
            strip.Sheet.enabled=foam && (!collar.About || collar.About.gameObject.activeSelf);
            if(!strip.Sheet.enabled)return;
            var middle=collar.About?collar.About.position:collar.At;
            middle.y=ocean.DisplayPlane(middle.N(),out var plane)+.03f;
            int rows=strip.Points.Length/3;
            for(int row=0;row<rows;row++)
            {
                float a=row*2*Mathf.PI/(rows-1),lap=.09f*Mathf.Sin(3*a+t*.9f)+.07f*Mathf.Sin(5*a-t*.6f); // lap: how far it reaches out here, metres.
                for(int k=-1;k<=1;k++)
                {
                    float far=.08f+(.2f+.5f*collar.Rise)*k+(k+1)*lap;                // Metres outside the edge.
                    var d=new Vector3((collar.Wide+far)*Mathf.Cos(a),0,(collar.Deep+far)*Mathf.Sin(a));
                    d.y=-Vector3.Dot(plane,d)/plane.y+collar.Rise*(1-k)/2*(.8f+.2f*Mathf.Sin(4*a+t*1.7f)); // Lies on the wave, or climbs.
                    strip.Points[row*3+k+1]=middle+d;
                    strip.Looks[row*3+k+1]=new Vector4(k,.8f,.8f+collar.Rise+.35f*Mathf.Sin(2*a+t*.3f),1);
                }
            }
            Pour(strip);
        }
        static void Pour(Strip strip){strip.Mesh.SetVertices(strip.Points);strip.Mesh.SetUVs(0,strip.Looks);strip.Mesh.RecalculateBounds();}
        // One shark crosses from the right every 40 to 70 seconds behind the seals and sinks away before it reaches the buoy.
        void Shark(float t,Ocean ocean)
        {
            const float Crossing=13;                                // Seconds from first sight to last.
            float way=(t-passAt)/Crossing;                          // 0 to 1 along the pass.
            bool here=way>=0 && way<1;
            if(shark.gameObject.activeSelf!=here){shark.gameObject.SetActive(here);wash.Sheet.gameObject.SetActive(here);}
            if(way>=1)passAt=t+Random.Range(27f,57f);
            if(!here)return;
            Vector3 from=At(24,1.25f),to=At(18,-.1f),along=(to-from).normalized,side=new Vector3(along.z,0,-along.x);
            var p=Vector3.Lerp(from,to,way)+side*(.4f*Mathf.Sin(t*.8f));
            float up=Mathf.SmoothStep(0,1,way*7)*Mathf.SmoothStep(0,1,(1-way)*6); // 1: the fin stands clear of the water.
            p.y=ocean.DisplayHeight(p.N())-1.15f*(1-up);
            // Its nose is along the model's -X.
            shark.SetPositionAndRotation(p,Quaternion.LookRotation(along)*Quaternion.Euler(0,90+4*Mathf.Sin(t*4),0));
            wash.Sheet.enabled=foam;
            for(int row=0;row<Back.Length;row++)
            {
                var spot=p-along*Back[row];
                spot.y=ocean.DisplayPlane(spot.N(),out var plane)+.042f;
                var lie=side;lie.y=-Vector3.Dot(plane,side)/plane.y; // Lies on the wave.
                for(int k=-1;k<=1;k++)
                {
                    int n=row*3+k+1;
                    wash.Points[n]=spot+lie*(k*Wide[row]);
                    wash.Looks[n]=new Vector4(k,.2f+(Back[row]-Back[0])/1.6f,up*Froth[row],1);
                }
            }
            Pour(wash);
        }
        public void Hide(){if(gameObject.activeSelf)gameObject.SetActive(false);}

        /// <summary>Hangs a board out, or takes it in when it has nothing to say.</summary>
        public void Hang(int board,bool used){if(boards[board] && boards[board].gameObject.activeSelf!=used)boards[board].gameObject.SetActive(used);}

        /// <summary>
        /// Where a board is on screen, in pixels from the top left: its middle, and the way from there to its right and lower edge.
        /// False while it cannot be seen.
        /// </summary>
        public bool Face(int board,Camera eye,out Vector2 middle,out Vector2 right,out Vector2 down)
        {
            middle=right=down=default;
            var b=boards[board];
            if(!b || !b.gameObject.activeInHierarchy)return false;
            var s=shapes[board];var front=s.center+Vector3.forward*s.extents.z;
            Vector2 Flat(Vector3 local){var p=eye.WorldToScreenPoint(b.TransformPoint(local));return new Vector2(p.x,Screen.height-p.y);}
            middle=Flat(front);
            right=Flat(front+Vector3.left*s.extents.x)-middle;     // The viewer looks at its front, so its left is their right.
            down=Flat(front+Vector3.down*s.extents.y)-middle;
            return true;
        }
        /// <summary>A click: the buoy lurches and the bell rings. volume: 0 to 1.</summary>
        public void Ring(AudioClip clip,float volume)
        {
            if(!ding)return;                                    // Never shown, such as while an editor tool has the camera.
            push+=new Vector2(-16,Random.Range(-9f,9f));swingPush+=190;
            ding.pitch=Random.Range(.97f,1.04f);ding.PlayOneShot(clip,volume);
        }
    }
}
