using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Pots
{
    // Disposable scene viewer. Local input is a stand-in for two station owners.
    // In external mode the network adapter supplies host poses via Present().
    public sealed class NorthboundPotTrial : MonoBehaviour
    {
        public Transform hull;
        public bool external;
        public Material paint;   // Lit material to copy for every colour. Null keeps the unlit practice look.
        public Transform art;    // Detailed pot to show instead of the drawn frame. Null keeps the frame.
        public System.Func<string,Transform,Vector3,float,Transform> add; // Copies a detailed model by name, see ShipView.AddGear. Null keeps plain shapes.
        internal bool bare;      // The main game hangs its own bait, see BaitView.
        internal Transform Cage=>pot; // The pot itself, which turns about its middle. Null before Awake.
        internal static readonly Vector3 Lamp = At(1.72,1.02,18.62);      // Lens of the guide's signal lamp, on a post beside the table.
        Transform hook;          // Detailed hauling block. "block" is then only the coloured cap on it.
        Transform deck, pot, block, flag, cameraRig, catchLoad, bait;
        LineRenderer mainLine, guideLine;
        readonly LineRenderer[] legs = new LineRenderer[4];
        CrabHaulHost host;
        CrabHaulHost.Pose view;
        int epoch, brake, guide;
        PotKeyboard keyboard;
        Material steel, amber, red, green;
        static Vector3 At(double s, double u, double f = 20) => new Vector3((float)s,(float)u,(float)f);

        Material Paint(Color color)
        {
            if(paint)
            {
                var lit=new Material(paint);lit.SetColor("_BaseColor",color);
                return lit;
            }
            var mat = new Material(Shader.Find("HDRP/Unlit") ?? Shader.Find("Unlit/Color"));
            if (mat.HasProperty("_UnlitColor")) mat.SetColor("_UnlitColor", color);
            else mat.color = color;
            return mat;
        }
        Transform Node(Transform parent, string label)
        {
            var t = new GameObject(label).transform;
            t.SetParent(parent, false);
            return t;
        }
        Transform Box(Transform parent, Vector3 pos, Vector3 size, Material material, PrimitiveType shape = PrimitiveType.Cube)
        {
            var t = GameObject.CreatePrimitive(shape).transform;
            t.SetParent(parent, false);
            t.localPosition = pos;
            t.localScale = size;
            Destroy(t.GetComponent<Collider>());
            t.GetComponent<Renderer>().sharedMaterial = material;
            return t;
        }
        LineRenderer Rope(string label, Material mat)
        {
            var line = Node(deck,label).gameObject.AddComponent<LineRenderer>();
            line.useWorldSpace = false;
            line.positionCount = 2;
            line.startWidth = line.endWidth = .022f;
            line.sharedMaterial = mat;
            return line;
        }
        // Lays crab on the bottom of the pot, for when it comes up full. name: their detailed model.
        public void Fill(string name)
        {
            foreach(Transform old in catchLoad)Destroy(old.gameObject);
            for(int j=0;j<28;j++) // Two layers of 14, each spread evenly from the middle.
            {
                double far=.24*System.Math.Sqrt(j%14),way=j*2.4; // Metres from the middle, and the direction.
                var spot=At(far*System.Math.Cos(way),(j%3==0 ? -.33:-.41)+j/14*.14,far*System.Math.Sin(way));
                if(add?.Invoke(name,catchLoad,spot,j*83))continue;
                Box(catchLoad,At(0,-.28,0),At(1.91,.26,1.91),red); // Pot practice, and scenes without that model.
                break;
            }
        }
        void Awake()
        {
            steel = Paint(new Color(.085f,.16f,.2f));
            amber = Paint(new Color(.99f,.57f,.05f));
            red = Paint(new Color(.84f,.12f,.04f));
            green = Paint(new Color(.08f,.86f,.46f));
            deck = hull != null ? hull : Node(transform,"A2 R6 proxy / transom");
            if (hull == null)
            {
                Box(deck,At(0,-.18,17),At(9,.36,34),steel);
                Box(deck,At(3.1,.78),At(2.31,.14,2.36),amber);
                Box(deck,At(4.5,.53),At(.26,1.06,3),red);
                Box(deck,At(1.54,.595,18.31),At(.27,1.19,.23),red);
                Box(deck,At(1,.64,18.91),At(.23,1.28,.21),amber);
            }
            pot = Node(deck,"003 / 400 kg");
            if(art)art.SetParent(pot,false);
            for (int side = 0; side < 4; side++)
            {
                legs[side] = Rope("Bridle",amber);
                if(art)continue;
                var face = Node(pot,"Mesh");
                face.localRotation = Quaternion.Euler(0,90*side,0);
                Box(face,At(-1,0,-1),At(.08,.90,.08),amber);
                if(external && side%2!=0)
                {
                    // Leave an entrance in the netting on the two transverse faces.
                    for(int j=0;j<16;j++)
                    {
                        float a=j*Mathf.PI/8;
                        var edge=At(.39*Mathf.Cos(a),.274*Mathf.Sin(a),-1);
                        Box(face,edge,At(.16,.042,.05),amber).localRotation=Quaternion.Euler(0,0,90+a*Mathf.Rad2Deg);
                        var strand=Box(face,At(.31*Mathf.Cos(a),.222*Mathf.Sin(a),-.786),At(.016,.016,.455),steel);
                        strand.localRotation=Quaternion.LookRotation(At(-.16*Mathf.Cos(a),-.104*Mathf.Sin(a),.428));
                    }
                }
                for (int j = -6; j <= 6; j++)
                    if(!external || side%2==0 || Mathf.Abs(j)>=3)
                    Box(face,At(j/6f,0,-1),At(.022,.85,.022),steel);
                for (int j = -3; j <= 3; j++)
                    if(!external || side%2==0 || Mathf.Abs(j)>=2)
                    Box(face,At(0,.143*j,-1),At(2.07,.04,.04),Mathf.Abs(j)==3 ? amber : steel);
            }
            catchLoad=Node(pot,"Catch");
            Fill("KingCrabFar");
            bait=Box(pot,At(0,0,0),At(.24,.5,.24),amber);
            for(int j=-6;j<=6 && !art;j++)
            {
                Box(pot,At(j/6f,.414,0),At(.019,.018,2),steel);
                Box(pot,At(0,.414,j/6f),At(2,.018,.019),steel);
                Box(pot,At(0,-.417,j/6f),At(2,.018,.021),steel);
            }
            hook = add?.Invoke("HookBlock",deck,Vector3.zero,0);
            flag = add == null ? Box(deck,At(1.9,1.02,19.04),At(.12,.27,.12),red) : Box(deck,Lamp,At(.084,.046,.084),red,PrimitiveType.Cylinder);
            block = Box(deck,Vector3.zero,hook ? At(.11,.055,.215) : At(.31,.38,.27),amber);
            mainLine = Rope("Hoist",amber);
            guideLine = Rope("Guide",red);
            if (external) return;
            cameraRig = Node(transform,"Trial camera");
            var cam = cameraRig.gameObject.AddComponent<Camera>();
            cam.fieldOfView = 52;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(.08f,.22f,.28f);
            Restart(true);
        }
        void OnDestroy()
        {
            if (hull != null)
            {
                if (pot) Destroy(pot.gameObject);
                if (block) Destroy(block.gameObject);
                if (hook) Destroy(hook.gameObject);
                if (flag) Destroy(flag.gameObject);
                if (mainLine) Destroy(mainLine.gameObject);
                if (guideLine) Destroy(guideLine.gameObject);
                foreach (var l in legs) if (l) Destroy(l.gameObject);
            }
            keyboard?.Dispose();
            Destroy(steel); Destroy(amber); Destroy(red); Destroy(green);
        }
        void Restart(bool replay)
        {
            host = new CrabHaulHost(++epoch,replay);
            if (keyboard == null) keyboard = new PotKeyboard();
            keyboard.Begin(0);
            if (!replay)
            {
                brake = host.Claim(PotStation.Brake,0,epoch,true);
                guide = host.Claim(PotStation.Guide,1,epoch,true);
            }
            Present(host.Read());
        }
        void Update()
        {
            if (external || host == null) return;
            var k = Keyboard.current;
            if (k != null)
            {
                if (k.rKey.wasPressedThisFrame) Restart(true);
                if (k.digit2Key.wasPressedThisFrame) Restart(false);

            }
            while (host.Tick < keyboard.Due && !host.Complete)
            {

                if (!host.Replay)
                {
                    int seq = host.Tick + 1;
                    var keys = keyboard.Sample(host.Tick);
                    host.Input(PotStation.Brake,0,epoch,brake,seq,true,(keys & PotKeys.Brake)!=0);
                    bool pull=(keys & PotKeys.Pull)!=0;
                    host.Input(PotStation.Guide,1,epoch,guide,seq,true,pull,!pull && host.Read().Seated && (keys & PotKeys.Latch)!=0);
                }
                if (!host.Advance()) break;
            }
            Present(host.Read());
            cameraRig.position = deck.TransformPoint(At(5.4,view.U+1.65,13.5));
            cameraRig.LookAt(pot.position);
        }
        // p: where everything is. empty: the pot comes up without a catch.
        public void Present(CrabHaulHost.Pose p,bool empty=false)
        {
            view = p;
            if (hull == null)
            {
                deck.localPosition = At(0,p.Heave,0);
                deck.localRotation = Quaternion.Euler(0,0,(float)p.Roll*Mathf.Rad2Deg);
            }
            pot.localPosition = At(p.S,p.U);
            pot.localRotation = Quaternion.Euler(0,0,(float)p.Angle*Mathf.Rad2Deg);
            var top = At(p.HookS,p.HookU); // Middle of the hauling block, where the line runs.
            block.localPosition = hook ? top + Vector3.up*.22f : top;
            if (hook) hook.localPosition = top;
            var eye = At(p.EyeS,p.EyeU);
            bool full=p.Phase!=SetPhase.HaulOnly;
            bool loaded=!full || p.Phase>=SetPhase.Power; // On its way up with a catch.
            catchLoad.gameObject.SetActive(loaded && !empty);
            bait.gameObject.SetActive(!loaded && !bare);
            mainLine.enabled=!full || p.Feed>=1;
            guideLine.enabled=!full || p.TransferAt>=0 && p.Tick-p.TransferAt>=150;
            mainLine.positionCount=13;
            for(int j=0;j<=12;j++)
            {
                float f=j/12f;
                float slack=Mathf.Clamp((float)p.Paid-Vector3.Distance(top,eye),0,3);
                mainLine.SetPosition(j,Vector3.Lerp(top,eye,f)+Vector3.right*(slack*f*(1-f)));
            }

            for (int i = 0; i < 4; i++)
            {
                legs[i].SetPosition(0,pot.localPosition + pot.localRotation*At(i<2?-.98:.98,.40,i%2==0?-.98:.98));
                legs[i].SetPosition(1,eye);
            }
            guideLine.SetPosition(0,At(1,1.28,18.91));
            guideLine.SetPosition(1,pot.localPosition + pot.localRotation*At(-1.025,0,-1.09));
            guideLine.sharedMaterial = p.GuideLoad > 0 ? amber : steel;
            block.GetComponent<Renderer>().sharedMaterial = p.Braking ? red : amber;
            flag.GetComponent<Renderer>().sharedMaterial = p.Secured ? green : p.Seated ? amber : red;
        }
        void OnGUI()
        {
            if (external || host == null) return;
            GUI.matrix = Matrix4x4.Scale(Vector3.one * Mathf.Clamp(Screen.width/1000f,0.8f,2f));
            GUI.Box(new Rect(10,10,690,102),host.Replay ? "Northbound / recorded controls" : "Northbound / local pair");
            GUI.Label(new Rect(22,34,620,22),"R replay    2 manual    Space hold brake, release to lower    F guide    E latch");
            GUI.Label(new Rect(22,56,620,22),$"{view.Tick*.02f:F2} s    {view.Tension:F0} N    brake {view.Braking}    guide {view.GuideLoad:F0} N    seated {view.Seated}    secured {view.Secured}");
            GUI.Label(new Rect(22,78,660,22),$"Solver peaks    rail {view.PeakRail:F0} N    table {view.PeakTable:F0} N    brake tick {view.BrakeTick}");
            GUI.matrix = Matrix4x4.identity;
        }
    }
}
