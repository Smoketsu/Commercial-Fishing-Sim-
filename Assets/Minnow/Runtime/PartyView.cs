using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // The spots of light that the disco ball throws over the boat. Presentation only.
    // One lamp at the ball shines through a round picture of coloured dots and turns, as light does off a mirror ball.
    sealed class PartyView
    {
        const int Size=512,Dots=160;                         // Pixels across the picture, and dots in it.
        const float Cone=150;                                // Degrees across the lamp's light.
        const float Day=1.1f,Dark=7000;                      // Light of a dot 4 m away: times the daylight, and what it adds to that, lux.
        const float Reach=26;                                // Metres from the ball at which the light ends.
        static readonly Color[] Tints={new Color(1,.1f,.45f),new Color(.1f,.55f,1),new Color(1,.8f,.1f),new Color(.2f,1,.35f),new Color(.75f,.25f,1),Color.white};
        readonly Light lamp;
        readonly Texture2D dots;                             // The picture. Destroyed with the view.
        float turn;                                          // How far it has turned, degrees.

        public PartyView(Transform hull)
        {
            var paint=new Color32[Size*Size];                // Black between the dots, where no light comes through.
            for(int i=0;i<paint.Length;i++)paint[i]=new Color32(0,0,0,255);
            for(int k=0;k<Dots;k++)
            {
                // Evenly spread from the middle outward, up to the edge of the cone.
                float far=Mathf.Sqrt((k+.5f)/Dots)*.45f*Size,way=k*2.39996f; // Pixels from the middle, and which way.
                float x=Size/2f+Mathf.Cos(way)*far,y=Size/2f+Mathf.Sin(way)*far,r=4+2*(k%3); // Its middle and radius, pixels.
                Color tint=Tints[k%Tints.Length];
                for(int py=Mathf.FloorToInt(y-r);py<=y+r;py++)for(int px=Mathf.FloorToInt(x-r);px<=x+r;px++)
                {
                    float edge=Mathf.Clamp01(r-Mathf.Sqrt((px-x)*(px-x)+(py-y)*(py-y))); // 1 inside, with one soft pixel at the rim.
                    if(edge>0 && px>=0 && py>=0 && px<Size && py<Size)paint[py*Size+px]=Color.Lerp(Color.black,tint,edge);
                }
            }
            dots=new Texture2D(Size,Size,TextureFormat.RGBA32,true){name="Disco dots",wrapMode=TextureWrapMode.Clamp};
            dots.SetPixels32(paint);dots.Apply();
            lamp=new GameObject("Disco lights").AddComponent<Light>();
            lamp.transform.SetParent(hull,false);
            if(!lamp.TryGetComponent(out HDAdditionalLightData data))data=lamp.gameObject.AddComponent<HDAdditionalLightData>(); // HDRP's own light settings.
            lamp.type=LightType.Spot;lamp.spotAngle=Cone;data.innerSpotPercent=100;
            lamp.lightUnit=LightUnit.Candela;lamp.range=Reach;
            lamp.shadows=LightShadows.None;                  // So it also reaches the captain, through the roof.
            data.volumetricDimmer=0;data.SetCookie(dots);
        }
        // at: the ball, deck metres. daylight: what the sun gives now, lux, 0 at night. flash: 0 to 1, how brightly the crew's last moves light it up.
        // calm: this player wants fewer flashes, so the spots stand still. share: of the usual light, less for a lamp inside a room.
        public void Show(Vector3 at,float daylight,float flash,bool calm,float share=1)
        {
            lamp.gameObject.SetActive(true);
            if(!calm)turn+=Time.deltaTime*(25+90*flash);
            lamp.transform.localPosition=at;
            lamp.transform.localRotation=Quaternion.Euler(42,180,0)*Quaternion.Euler(0,0,turn); // Down onto the deck behind the house.
            lamp.intensity=(daylight*Day+Dark)*16*(1+1.5f*flash)*share; // At 4 m a lamp gives a sixteenth of its candela.
        }
        public void Hide(){if(lamp)lamp.gameObject.SetActive(false);}
        public void Dispose(){if(lamp)Object.Destroy(lamp.gameObject);Object.Destroy(dots);}
    }
}
