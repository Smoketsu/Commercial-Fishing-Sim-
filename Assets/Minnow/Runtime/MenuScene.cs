using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// The view behind the main menu: the bell buoy that carries the options, seals on a rock, gulls, a shark now and then, and
    /// Tin Minnow far off with her lines out. The coast, porpoises and whale are Gull Inlet's own, see InletView.Idle.
    /// Presentation only. TrialBuilder places it switched off, and SeaTrial shows it while nobody is connected.
    /// SeaTrial.MainMenu.cs writes the words on the boards. Tools/Menu/buoy.py makes the models. Guide: Docs/Main-Menu.md.
    /// </summary>
    public sealed class MenuScene : MonoBehaviour
    {
        public const int Quit=7,Boards=8;       // Boards 0 to 6 hang from top to bottom. The last is the small one on the float.
        const float Lens=31;                    // Height of the camera's view, degrees.
        const float Yaw=-22.8f;                 // Way the camera looks, degrees east of north.
        const float Pitch=-3.1f;                // Slightly up, degrees.
        const float Half=.493f;                 // Half the width of a 16:9 view, one metre ahead of the camera.
        static readonly Vector3 Eye=new Vector3(-10,2.6f,20);    // The camera, world metres.
        static readonly float[] Tilts={-1.6f,1.2f,-1,1.8f,-1.3f,.8f,-1.7f,3}; // Crooked nails, degrees, one for each board.
        static readonly Vector3 Ahead=Quaternion.Euler(0,Yaw,0)*Vector3.forward,Side=Quaternion.Euler(0,Yaw,0)*Vector3.right;
        // Foam behind the fin, front to back: metres behind it, half width in metres, thickness.
        static readonly float[] Back={-.7f,-.3f,.2f,1,2,3.4f,5},Wide={.08f,.25f,.35f,.42f,.5f,.6f,.7f},Froth={0,1.1f,1.4f,1.1f,.8f,.4f,0};

        public Transform buoy;                  // The model, set by TrialBuilder. Front along +Z.
        Transform bell,clapper,rock,shark;      // Its moving parts, and the two models that come with it.
        readonly Transform[] boards=new Transform[Boards];
        readonly Vector3[] homes=new Vector3[Boards];   // Where each board hangs, in the buoy's metres.
        readonly Bounds[] shapes=new Bounds[Boards];    // Size of each board, in its own metres.
        readonly float[] lit=new float[Boards];         // How far each board has slid out, 0 to 1.
        MaterialPropertyBlock tint;             // Brightens the board under the pointer.
        Vector2 sway,push;                      // Lurch of the buoy after a click, degrees forward and sideways, and its speed.
        float swing,swingPush,level;            // Bell's swing in degrees and its speed. Smoothed height of the sea at the buoy, and its slope.
        Vector3 slope=Vector3.up;               // Smoothed direction of the sea's surface there.
        bool fresh=true;                        // The next frame is the first, so nothing is smoothed.
        readonly List<Transform> gulls=new List<Transform>(),wings=new List<Transform>(); // Borrowed copies of the inlet's birds.
        readonly List<Transform> heads=new List<Transform>();   // Heads of the seals.
        Transform swimmer;                      // The seal in the water.
        Transform gear;                         // Rods, lines and floats of the distant boat.
        readonly List<Material> paints=new List<Material>();    // Made here, destroyed with the scene.
        Mesh wash;                              // White water of the shark.
        readonly Vector3[] points=new Vector3[21];
        readonly Vector4[] looks=new Vector4[21];               // For SailingFoam.shader, as in SharkView.
        MeshRenderer sheet;                     // Draws it.
        float passAt;                           // When the next shark comes, seconds of Time.time.
        AudioSource ding;

        /// <summary>A point on the water. far: metres ahead of the camera. across: -1 is the left edge of a 16:9 view, 1 the right.</summary>
        static Vector3 At(float far,float across)
        {
            var p=Eye+Ahead*far+Side*(far*Half*across);p.y=0;return p;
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
            bell=Part("Bell");clapper=Part("Clapper");rock=Part("Rock");shark=Part("Shark");
            rock.SetParent(transform,true);shark.SetParent(transform,true);
            var glass=Part("Lamp").GetComponent<Renderer>().material; // Its own copy, so only the lantern glows.
            glass.SetFloat("_EmissiveExposureWeight",0);glass.SetVector("_EmissiveColor",new Vector4(1.6f,.8f,.25f,1));
            paints.Add(glass);
            rock.SetPositionAndRotation(At(24,.1f)+Vector3.down*.1f,Quaternion.Euler(0,Yaw,0));
            ding=new GameObject("Menu bell").AddComponent<AudioSource>(); // On its own, so the last ring outlives the menu.
            ding.playOnAwake=false;ding.spatialBlend=0;
            passAt=Time.time+12;
        }
        void OnDestroy()
        {
            foreach(var m in paints)Destroy(m);
            if(wash)Destroy(wash);
            if(ding)Destroy(ding.gameObject);
        }

        // Borrows seals and gulls from the inlet, and rigs the distant boat. Once, on the first showing.
        void Furnish(InletView inlet,Ocean ocean)
        {
            Transform Copy(string name)
            {
                foreach(var piece in inlet.parts)
                {
                    if(piece.parent>=0 || piece.pivot.name!=name)continue;
                    var copy=Instantiate(piece.pivot,transform);
                    foreach(var part in copy.GetComponentsInChildren<Transform>(true))part.gameObject.SetActive(true);
                    copy.localScale=Vector3.one*1.15f;
                    return copy;
                }
                return null;
            }
            if(inlet)
            {
                for(int i=0;i<3;i++)
                {
                    var seal=Copy("Harbour seal "+(i==2?1:i+2)); // 2 and 3 are the resting pair.
                    if(!seal)continue;
                    var spot=At(i==0?24.2f:23.4f,i==0?.055f:.145f);spot.y=.89f;
                    seal.SetPositionAndRotation(spot,Quaternion.Euler(0,Yaw+(i==0?110:62),0));
                    if(i==2)swimmer=seal;
                    var head=seal.Find("Whiskers");
                    if(head)heads.Add(head);
                }
                for(int i=0;i<5;i++)
                {
                    var gull=Copy("Herring gull "+(3+i%4));
                    if(!gull)continue;
                    gulls.Add(gull);
                    foreach(Transform wing in gull)if(wing.name=="Primaries")wings.Add(wing);
                }
            }
            var lit=Shader.Find("HDRP/Lit");
            var rod=NetRigView.Paint(paints,lit,"Menu rod",new Color(.75f,.35f,.08f));
            var cord=NetRigView.Paint(paints,lit,"Menu line",new Color(.85f,.82f,.7f),0);
            var cork=NetRigView.Paint(paints,lit,"Menu float",new Color(.9f,.25f,.04f),0);
            gear=NetRigView.Group(transform,"Lines out",Vector3.zero);
            for(int i=0;i<4;i++)
            {
                float side=i%2==0?-1:1,z=i<2?-1.2f:-4.6f,reach=i<2?4.2f:3.4f; // Which rail, place along it, and how far the rod leans out.
                var tip=new Vector3(side*(2.1f+reach),4.3f,z-1.2f);
                Rope(rod,.1f,new Vector3(side*2.1f,1.9f,z),new Vector3(side*(2.1f+reach*.55f),3.35f,z-.6f),tip);
                var end=new Vector3(tip.x+side*2.2f,-.75f,tip.z-5); // On the water, .8 m under the hull's middle.
                var mid=Vector3.Lerp(tip,end,.5f);mid.y-=.5f;
                Rope(cord,.05f,tip,mid,end);
                NetRigView.Part(gear,PrimitiveType.Sphere,cork,end,Vector3.one*.4f);
            }
            wash=new Mesh{name="Menu shark wash"};wash.MarkDynamic();
            var corners=new List<int>();
            for(int n=0;n<18;n++)if(n%3<2)corners.AddRange(new[]{n,n+1,n+3, n+3,n+1,n+4});
            wash.vertices=points;wash.SetUVs(0,looks);wash.SetTriangles(corners,0);
            var foam=new GameObject("Shark wash",typeof(MeshFilter),typeof(MeshRenderer));
            foam.transform.SetParent(transform,false);foam.GetComponent<MeshFilter>().sharedMesh=wash;
            sheet=foam.GetComponent<MeshRenderer>();
            sheet.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;sheet.receiveShadows=false;
        }
        void Rope(Material paint,float thick,params Vector3[] path)
        {
            var line=NetRigView.Group(gear,"Line",Vector3.zero).gameObject.AddComponent<LineRenderer>();
            line.useWorldSpace=false;line.sharedMaterial=paint;line.widthMultiplier=thick;
            line.positionCount=path.Length;line.SetPositions(path);
        }

        /// <summary>Draws one frame. chosen: the board under the pointer, or -1.</summary>
        public void Show(Camera eye,Ocean ocean,ShipView ship,InletView inlet,int chosen)
        {
            if(!gameObject.activeSelf){gameObject.SetActive(true);fresh=true;}
            if(!gear)Furnish(inlet,ocean);
            float dt=Mathf.Min(Time.deltaTime,.05f),t=Time.time;
            eye.fieldOfView=Lens;
            eye.transform.SetPositionAndRotation(Eye,Quaternion.Euler(Pitch,Yaw,0));

            // Keeps the buoy the same distance from the left edge on wide and narrow screens.
            float across=.247f-Mathf.Tan(Lens*.5f*Mathf.Deg2Rad)*eye.aspect;
            var at=Eye+(Ahead+Side*across)*17.2f;
            float height=ocean.DisplayPlane(at.N(),out var surface),ease=fresh?1:1-Mathf.Exp(-dt*3);
            level=Mathf.Lerp(level,height,ease);slope=Vector3.Slerp(slope,surface,ease);
            push+=(-26*sway-2.2f*push)*dt;sway+=push*dt;            // A heavy float: about one slow rock each second.
            at.y=level;
            buoy.SetPositionAndRotation(at,Quaternion.FromToRotation(Vector3.up,Vector3.Slerp(Vector3.up,slope,.6f))*
                Quaternion.Euler(0,Yaw+180-20,0)*Quaternion.Euler(sway.x+1.2f*Mathf.Sin(t*.9f),0,3.5f+sway.y+1.6f*Mathf.Sin(t*.7f)));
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
            var berth=At(128,.7f);berth.y=.8f+.12f*Mathf.Sin(t*.8f);
            var turn=Quaternion.Euler(1.2f*Mathf.Sin(t*.6f),Yaw-62,2*Mathf.Sin(t*.75f));
            ship.Idle(berth,turn);
            gear.SetPositionAndRotation(berth,turn);
            Animals(t,ocean);
            Shark(t,ocean);
            fresh=false;
        }
        void Animals(float t,Ocean ocean)
        {
            for(int i=0;i<heads.Count;i++)heads[i].localRotation=Quaternion.Euler(8*Mathf.Sin(t*.4f+i),30*Mathf.Sin(t*.23f+i*2),0);
            if(swimmer)
            {
                var p=At(27,-.12f)+Side*(1.5f*Mathf.Sin(t*.11f));
                p.y=ocean.DisplayHeight(p.N())-.05f+.05f*Mathf.Sin(t*1.1f)-1.6f*Mathf.SmoothStep(0,1,Mathf.Sin(t*.17f)*4-3); // Dives now and then.
                swimmer.SetPositionAndRotation(p,Quaternion.Euler(-24,Yaw+30,0));
            }
            for(int i=0;i<gulls.Count;i++)
            {
                float round=t*(.16f+.02f*i)+i*1.9f;                 // Place round the circle, radians.
                var middle=At(44+6*i,.16f+.1f*i)+Vector3.up*(8.5f+1.4f*i);
                float reach=9+2*i;                                  // Its radius, metres.
                gulls[i].SetPositionAndRotation(middle+new Vector3(Mathf.Cos(round)*reach,.8f*Mathf.Sin(t*.5f+i),Mathf.Sin(round)*reach),
                    Quaternion.Euler(0,-round*Mathf.Rad2Deg,16));   // Along the circle, leaning into the turn.
            }
            for(int i=0;i<wings.Count;i++)
            {
                float side=Mathf.Sign(wings[i].localPosition.x),glide=Mathf.SmoothStep(0,1,Mathf.Sin(t*.6f+i/2)*3); // 1: wings held still.
                wings[i].localScale=Vector3.one;
                wings[i].localRotation=Quaternion.Euler(0,0,side*(8+Mathf.Lerp(30,2,glide)*Mathf.Sin(t*9+i/2)));
            }
        }
        // One shark crosses from the right every 40 to 70 seconds and sinks away before it reaches the seals.
        void Shark(float t,Ocean ocean)
        {
            const float Crossing=13;                                // Seconds from first sight to last.
            float way=(t-passAt)/Crossing;                          // 0 to 1 along the pass.
            bool here=way>=0 && way<1;
            if(shark.gameObject.activeSelf!=here){shark.gameObject.SetActive(here);sheet.gameObject.SetActive(here);}
            if(way>=1)passAt=t+Random.Range(27f,57f);
            if(!here)return;
            Vector3 from=At(22,1.3f),to=At(20,.32f),along=(to-from).normalized,side=new Vector3(along.z,0,-along.x);
            var p=Vector3.Lerp(from,to,way)+side*(.4f*Mathf.Sin(t*.8f));
            float up=Mathf.SmoothStep(0,1,way*7)*Mathf.SmoothStep(0,1,(1-way)*6); // 1: the fin stands clear of the water.
            p.y=ocean.DisplayHeight(p.N())-1.15f*(1-up);
            // Its nose is along the model's -X.
            shark.SetPositionAndRotation(p,Quaternion.LookRotation(along)*Quaternion.Euler(0,90+4*Mathf.Sin(t*4),0));
            if(!sheet.sharedMaterial && ocean.contact)sheet.sharedMaterial=ocean.contact.Foam;
            sheet.enabled=sheet.sharedMaterial;
            for(int row=0;row<Back.Length;row++)
            {
                var spot=p-along*Back[row];
                spot.y=ocean.DisplayPlane(spot.N(),out var plane)+.042f;
                var lie=side;lie.y=-Vector3.Dot(plane,side)/plane.y; // Lies on the wave.
                for(int k=-1;k<=1;k++)
                {
                    int n=row*3+k+1;
                    points[n]=spot+lie*(k*Wide[row]);
                    looks[n]=new Vector4(k,.2f+(Back[row]-Back[0])/1.6f,up*Froth[row],1);
                }
            }
            wash.SetVertices(points);wash.SetUVs(0,looks);wash.RecalculateBounds();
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
