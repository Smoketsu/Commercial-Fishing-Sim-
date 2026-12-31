using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Draws the birds of BirdLife: with a detailed model where there is one, else with the shapes of BirdShape, which share one material.
    public sealed class BirdView : MonoBehaviour
    {
        const float Far=380,FarLow=200;    // How far birds are drawn, metres. FarLow on low graphics.
        const int Flock=30;                // Birds over each of Schools. Enough to find them by from 200 m off.
        const float Ripple=120;            // Within this distance birds follow the drawn waves, metres.
        const float Fine=25,FineLow=12;    // Nearer birds get the full model, metres. Farther ones get its light copy. FineLow on low graphics.
        // Kinds with a detailed model: those that ShipView.GearNames lists by their BirdKind name. The light copy has "Far" after the name. The
        // model itself is the flying body, facing +Z. Its children: LeftWing and RightWing, which turn about Z at the shoulder, and Sitting,
        // the whole bird sitting, left out for kinds that never float. Null until the first frame.
        HashSet<BirdKind> models;
        public ShipView Ship;              // Holds the detailed models. Without them every bird is drawn in code.
        // Schools with a flock diving over them: a number that stays with the school, and its middle. ShowBirds fills it with the skipjack of
        // Noio Bay. Leave out other schools, which FishView gives three gulls of their own.
        public readonly List<(int Number,V Point)> Schools=new List<(int Number,V Point)>();
        // Pelicans that raid the boat. FlyRaiders fills it.
        public readonly List<Sighting> Raiders=new List<Sighting>();
        // What was drawn last, for finding the bird a player looks at.
        public IReadOnlyList<Sighting> Seen=>seen;
        readonly List<Sighting> seen=new List<Sighting>();

        // One drawn bird.
        sealed class Puppet
        {
            public Transform Body,Left,Right; // Left and Right: the wings.
            public (BirdKind Kind,bool Fine,bool Sits) Look; // What it shows. Fine: the full model. Sits: wings folded. Never changes.
            public bool Model;             // A detailed model, not drawn in code.
            public int Frame;              // The last frame it was needed.
        }
        // A bird keeps its puppet while it is in sight, so nothing is switched or moved about when another one comes or goes.
        readonly Dictionary<int,Puppet> shown=new Dictionary<int,Puppet>(); // By Sighting.Id.
        readonly Dictionary<(BirdKind Kind,bool Fine,bool Sits),Stack<Puppet>> spare=new Dictionary<(BirdKind Kind,bool Fine,bool Sits),Stack<Puppet>>(); // Hidden ones, for reuse.
        readonly List<int> gone=new List<int>(); // Birds that went out of sight this frame.
        readonly Dictionary<BirdKind,(Mesh Body,Mesh Sitting,Mesh Wing,Vector3 Shoulder)> shapes=new Dictionary<BirdKind,(Mesh Body,Mesh Sitting,Mesh Wing,Vector3 Shoulder)>();
        readonly List<Object> made=new List<Object>(); // Freed with this view.
        Material paint;                                // Shared by all birds.

        // life: the trip's birds. time: trip time, seconds. eye: the camera. boat: middle of the boat.
        public void Show(BirdLife life,float time,Vector3 eye,V boat,Ocean ocean,bool low)
        {
            if(models==null)
            {
                models=new HashSet<BirdKind>();
                foreach(var type in BirdType.All)if(Ship && Ship.HasGear(type.Kind.ToString()))models.Add(type.Kind);
            }
            seen.Clear();
            life.Near(eye.N(),low?FarLow:Far,time,boat,seen);
            seen.AddRange(Raiders);
            foreach(var school in Schools)life.Feed(school.Number,school.Point,time,seen,Flock);
            float fine=low?FineLow:Fine;
            foreach(var bird in seen)
            {
                if(bird.Afloat && bird.Point.Y<-1)continue;                       // Under water.
                bool sits=bird.Afloat || bird.Perched;                            // Shown with folded wings.
                Vector3 at=bird.Point.U();
                bool near=(at-eye).sqrMagnitude<Ripple*Ripple;                    // Close enough to notice the waves.
                if(near && at.y<12 && !bird.Perched)
                {
                    float sea=ocean.DisplayHeight(bird.Point);                    // Height of the drawn water there, metres.
                    at.y=bird.Afloat?sea+at.y:Mathf.Max(at.y,sea+.8f);
                }
                var look=(bird.Kind,models.Contains(bird.Kind) && (at-eye).sqrMagnitude<fine*fine,sits);
                if(!shown.TryGetValue(bird.Id,out var puppet) || puppet.Look!=look)
                {
                    if(puppet!=null)Rest(puppet);
                    shown[bird.Id]=puppet=Take(look);
                }
                puppet.Frame=Time.frameCount;
                // BirdLife lifts a sitting bird to suit the shape drawn in code. A model floats with its waterline at 0, and its belly is .07 of its length below that.
                if(sits && puppet.Model)at.y-=(bird.Perched?.06f:.05f)*BirdType.Of(bird.Kind).Length;
                puppet.Body.SetPositionAndRotation(at,Quaternion.LookRotation(bird.Heading.U())*Quaternion.Euler(0,0,-bird.Bank*Mathf.Rad2Deg));
                if(sits)continue;                                          // Its wings are folded into the body.
                float lift=bird.Wing*Mathf.Rad2Deg;
                puppet.Right.localRotation=Quaternion.Euler(0,0,lift);
                puppet.Left.localRotation=Quaternion.Euler(0,0,-lift);
            }
            foreach(var pair in shown)if(pair.Value.Frame!=Time.frameCount)gone.Add(pair.Key);
            foreach(int id in gone){Rest(shown[id]);shown.Remove(id);}
            gone.Clear();
        }
        void Rest(Puppet puppet)
        {
            puppet.Body.gameObject.SetActive(false);
            if(!spare.TryGetValue(puppet.Look,out var free))spare[puppet.Look]=free=new Stack<Puppet>();
            free.Push(puppet);
        }
        // A free puppet with this look.
        Puppet Take((BirdKind Kind,bool Fine,bool Sits) look)
        {
            if(spare.TryGetValue(look,out var free) && free.Count>0)
            {
                var old=free.Pop();old.Body.gameObject.SetActive(true);
                return old;
            }
            string name=look.Fine?look.Kind.ToString():look.Kind+"Far";
            if(models.Contains(look.Kind) && Ship.HasGear(name))
            {
                var bird=Ship.AddGear(name,transform,Vector3.zero);
                foreach(var part in bird.GetComponentsInChildren<Renderer>(true))part.shadowCastingMode=ShadowCastingMode.Off;
                var ready=new Puppet{Look=look,Model=true,Body=bird,Left=bird.Find("LeftWing"),Right=bird.Find("RightWing")};
                bird.GetComponent<Renderer>().enabled=!look.Sits;               // The model itself is the flying body.
                ready.Left.gameObject.SetActive(!look.Sits);ready.Right.gameObject.SetActive(!look.Sits);
                var sitting=bird.Find("Sitting");
                if(sitting)sitting.gameObject.SetActive(look.Sits);
                return ready;
            }
            var shape=Shape(look.Kind);
            var body=Part(BirdType.Of(look.Kind).Name,look.Sits?shape.Sitting:shape.Body,transform);
            var puppet=new Puppet{Look=look,Body=body};
            if(look.Sits)return puppet;                                         // Its wings are folded into the body.
            puppet.Right=Part("Right wing",shape.Wing,body);puppet.Left=Part("Left wing",shape.Wing,body);
            puppet.Right.localPosition=shape.Shoulder;
            puppet.Left.localPosition=Vector3.Scale(shape.Shoulder,new Vector3(-1,1,1));
            puppet.Left.localScale=new Vector3(-1,1,1);                           // Only the drawn wing needs turning over. A model has two.
            return puppet;
        }
        Transform Part(string title,Mesh mesh,Transform parent)
        {
            var go=new GameObject(title);go.transform.SetParent(parent,false);
            go.AddComponent<MeshFilter>().sharedMesh=mesh;
            var look=go.AddComponent<MeshRenderer>();
            look.sharedMaterial=paint;look.shadowCastingMode=ShadowCastingMode.Off;
            return go.transform;
        }
        (Mesh Body,Mesh Sitting,Mesh Wing,Vector3 Shoulder) Shape(BirdKind kind)
        {
            if(shapes.TryGetValue(kind,out var ready))return ready;
            var shape=new BirdShape(BirdType.Of(kind));var sitting=new BirdShape(BirdType.Of(kind),true);
            // points: three for each triangle. colors: one for each point.
            Mesh Build(List<V> points,List<BirdShape.Paint> colors)
            {
                var at=new Vector3[points.Count];var up=new Vector3[at.Length];var soft=BirdShape.Soft(points); // up: shading directions.
                var uv=new Vector2[at.Length];var ids=new int[at.Length];
                for(int i=0;i<at.Length;i++)
                {
                    at[i]=points[i].U();up[i]=soft[i].U();ids[i]=i;
                    uv[i]=new Vector2(((int)colors[i]+.5f)/BirdShape.Paints,((int)kind+.5f)/BirdType.All.Length);
                }
                var mesh=new Mesh{name=BirdType.Of(kind).Name,vertices=at,normals=up,uv=uv,triangles=ids};
                made.Add(mesh);
                return mesh;
            }
            return shapes[kind]=(Build(shape.Body,shape.BodyPaint),Build(sitting.Body,sitting.BodyPaint),Build(shape.Wing,shape.WingPaint),shape.Shoulder.U());
        }
        void Awake()
        {
            // One pixel for each color: a column for each part, a row for each kind.
            var picture=new Texture2D(BirdShape.Paints,BirdType.All.Length,TextureFormat.RGBA32,false){filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp};
            foreach(var type in BirdType.All)
                for(int i=0;i<BirdShape.Paints;i++)
                {
                    int c=type.Colors[i];
                    // Real white feathers reflect about six tenths of the light. Pure white would lose its shape in the sun, and dark colors stay as they are.
                    byte Feather(int v){v&=255;return (byte)(v*(1-.17f*v*v/65025f));}
                    picture.SetPixel(i,(int)type.Kind,new Color32(Feather(c>>16),Feather(c>>8),Feather(c),255));
                }
            picture.Apply(false,true);
            paint=new Material(Shader.Find("HDRP/Lit"));
            paint.SetTexture("_BaseColorMap",picture);paint.SetFloat("_Smoothness",.2f);
            made.Add(picture);made.Add(paint);
        }
        void OnDestroy(){foreach(var o in made)Destroy(o);}
    }
}
