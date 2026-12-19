using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Mounted on the displayed hull. The glass texture is a local effect,
    // shared by every view of this boat and independent of screen resolution.
    public sealed class WindshieldView : MonoBehaviour
    {
        public Shader wetPane;
        readonly Transform[] links=new Transform[6];
        Transform blades;
        Texture2D film;
        Mesh panes;
        MeshRenderer draw;
        Material water;
        int revision=-1;

        void Awake()
        {
            blades=transform.Find(WetGlass.Rail);
            for(int i=0;i<links.Length;i++)links[i]=transform.Find(WetGlass.Link(i));
            if(!wetPane || !wetPane.isSupported)return;
            var go=new GameObject("Windshield water");
            go.transform.SetParent(transform,false);
            film=new Texture2D(WetGlass.Stride,WetGlass.Height,TextureFormat.R8,false,true)
            {
                name="Foredeck spray",wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Bilinear
            };
            water=new Material(wetPane);
            water.SetTexture("_Film",film);
            var vertices=new Vector3[12];
            var uv=new Vector2[12];
            var triangles=new int[18];
            for(int pane=0;pane<3;pane++)
            {
                int start=pane*4;
                for(int j=0;j<4;j++)
                {
                    int x=j%2,y=j/2;
                    V p=WetGlass.Centre(pane)+WetGlass.Normal*.003f
                        +V.UnitX*((2*x-1)*WetGlass.HalfWidth)+WetGlass.Up*((2*y-1)*WetGlass.HalfHeight);
                    vertices[start+j]=p.U();
                    uv[start+j]=new Vector2((pane+x)/3f,y);
                }
                int t=pane*6;
                triangles[t]=start;triangles[t+1]=start+1;triangles[t+2]=start+2;
                triangles[t+3]=start+2;triangles[t+4]=start+1;triangles[t+5]=start+3;
            }
            panes=new Mesh{name="Front panes",vertices=vertices,uv=uv,triangles=triangles};
            go.AddComponent<MeshFilter>().sharedMesh=panes;
            draw=go.AddComponent<MeshRenderer>();
            draw.enabled=false;
            draw.sharedMaterial=water;
            draw.shadowCastingMode=ShadowCastingMode.Off;
            draw.receiveShadows=false;
            draw.motionVectorGenerationMode=MotionVectorGenerationMode.ForceNoMotion;
        }
        public void Show(WetGlass state)
        {
            if(!isActiveAndEnabled || state.Revision==revision)return;
            revision=state.Revision;
            if(blades)blades.localPosition=state.Offset.U();
            var rotation=Quaternion.AngleAxis(state.Angle,WetGlass.Normal.U());
            foreach(var link in links)if(link)link.localRotation=rotation;
            if(!draw)return;
            draw.enabled=state.Wet;
            if(!state.Wet)return;
            film.SetPixelData(state.Film,0);
            film.Apply(false,false);
        }
        void OnDisable()
        {
            revision=-1;
            if(draw)draw.enabled=false;
            if(blades)blades.localPosition=Vector3.zero;
            foreach(var link in links)if(link)link.localRotation=Quaternion.identity;
        }
        void OnDestroy()
        {
            if(water)Destroy(water);
            if(panes)Destroy(panes);
            if(film)Destroy(film);
        }
    }
}
