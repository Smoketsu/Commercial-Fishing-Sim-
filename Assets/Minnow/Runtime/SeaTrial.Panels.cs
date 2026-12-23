using UnityEngine;
using Box=Minnow.DeckLayout.Box;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly DeckLayout layout=new DeckLayout();
        GUIStyle type;
        readonly GUIContent measure=new GUIContent();
        static readonly Color paper=new Color(.98f,.98f,.94f),seaGlass=new Color(.45f,.93f,.81f),
            honey=new Color(1,.77f,.34f),signalRed=new Color(1,.41f,.34f),deep=new Color(.035f,.105f,.145f);
        readonly Texture2D[] glyphs=new Texture2D[DeckGlyphs.Count];
        static void Solid(float x,float y,float w,float h,Color c)
        {
            Color old=GUI.color;
            c.a*=old.a;GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=old;
        }
        void PrepareGlyphs()
        {
            const int n=DeckGlyphs.Pixels;
            var pixels=new Color32[n*n];
            for(int slot=1;slot<glyphs.Length;slot++)
            {
                var alpha=DeckGlyphs.Raster(slot);
                for(int i=0;i<alpha.Length;i++)pixels[i]=new Color32(255,255,255,alpha[i]);
                var tex=new Texture2D(n,n,TextureFormat.RGBA32,true,true)
                {
                    name="Deck glyph "+slot,hideFlags=HideFlags.HideAndDontSave,
                    wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear
                };
                tex.SetPixels32(pixels);
                tex.Apply(true,true);
                glyphs[slot]=tex;
            }
        }
        void DisposeGlyphs()
        {
            foreach(var tex in glyphs)if(tex)Destroy(tex);
        }
        void Symbol(DeckIcon icon,float x,float y,Color color,int bearing)
        {
            const float size=DeckGlyphs.Size;
            var old=GUI.color;
            color.a*=old.a;
            GUI.color=color;
            GUI.DrawTexture(new Rect(x-size/2,y-size/2,size,size),glyphs[DeckGlyphs.Slot(icon,bearing)]);
            GUI.color=old;
        }
        float TextWidth(string line,int size)
        {
            type.fontSize=size;measure.text=line;
            return type.CalcSize(measure).x;
        }
        // Preserve the station or exposure deadline when an unusually wide callsign would clip it.
        string Tagged(ulong id,string suffix,float room)
        {
            string name=NameOf(id);
            if(name.Length>9 && TextWidth(name+suffix,14)>room)
                name=name.Substring(0,5)+"…"+name.Substring(name.Length-3);
            return name+suffix;
        }
        static readonly string[] figures={"0","1","2","3","4","5","6","7","8","9"};
        void PrintTime(Box b,float x,string label,int size)
        {
            int first=label.Length-5;
            Print(new Rect(x,b.Y,82,b.H),label.Substring(0,first).TrimEnd(),size,paper);
            x=b.X+b.W-84;
            for(int i=first;i<label.Length;i++)
            {
                char c=label[i];
                Print(new Rect(x,b.Y,19,b.H),c==':'?":":figures[c-'0'],size,paper);
                x+=c==':'?8:15;
            }
        }
        void Print(Rect bounds,string line,int size,Color color)
        {
            while(size>14 && TextWidth(line,size)>bounds.width)size--;
            type.fontSize=size;type.normal.textColor=color;
            GUI.Label(bounds,line,type);
        }
        void Panel(Box b,string label,Color accent,DeckIcon icon=DeckIcon.None,int bearing=0,int size=19,float fill=-1,string key=null)
        {
            var backing=deep;backing.a=contrast;
            Solid(b.X,b.Y,b.W,b.H,backing);Solid(b.X,b.Y,4,b.H,accent);
            float x=b.X+14;
            if(icon!=DeckIcon.None)
            {
                Symbol(icon,b.X+DeckGlyphs.Centre,b.Y+b.H*.5f,accent,bearing);
                x=b.X+DeckGlyphs.TextLeft;
            }
            if(key!=null)
            {
                float w=Mathf.Max(30,TextWidth(key,17)+14);
                Solid(x,b.Y+(b.H-28)/2,w,28,accent);
                Print(new Rect(x+7,b.Y,w-10,b.H),key,17,deep);
                x+=w+12;
            }
            if(icon==DeckIcon.Time)PrintTime(b,x,label,size);
            else Print(new Rect(x,b.Y,b.X+b.W-x-10,b.H),label,size,paper);
            if(fill>=0)Solid(b.X,b.Y+b.H-4,b.W*Mathf.Clamp01(fill),4,accent);
        }
        void Tile(float x,float y,float w,float h,string label,Color accent,DeckIcon icon=DeckIcon.None,int size=19,float fill=-1)
        {
            if(icon!=DeckIcon.Time)label=Keys.Say(label); // A clock has a fixed layout and no keys.
            if(layout.Place(x,y,w,h,out var b))Panel(b,label,accent,icon,0,size,fill);
        }
        void PinWorld(Vector3 point,string text,Color tint,bool directional=true)
        {
            var p=eyes.WorldToScreenPoint(point);
            float x=p.x/GUI.matrix.m00,y=layout.Height-p.y/GUI.matrix.m11;
            if(!directional && (p.z<.05f || p.z>24 || x<0 || x>layout.Width || y<0 || y>layout.Height))return;
            float width=Mathf.Min(342,TextWidth(text,17)+(directional?58:26));
            var rel=eyes.transform.InverseTransformPoint(point);
            int dir=DeckDisplay.Arrow(rel.x,rel.z);
            if(p.z<=.05f){x=rel.x<0?12:layout.Width-12;y=layout.Height*.56f;}
            if(layout.Place(x-width/2,y-38,width,33,out var b))
            {
                var c=tint;
                if(!directional)c.a=Mathf.Clamp01((24-p.z)/8);
                var old=GUI.color;
                if(!directional && p.z>16)
                {
                    if(c.a<.12f)return;
                    old.a=c.a;
                    GUI.color=old;
                }
                Panel(b,text,c,directional?DeckIcon.Arrow:DeckIcon.None,dir,17);
                GUI.color=Color.white;
            }
        }
        bool ActionHint(string text,float fill=-1)
        {
            if(string.IsNullOrWhiteSpace(text) || wheel)return false;
            string key=null;
            int at=text.IndexOf("  ",System.StringComparison.Ordinal);
            if(at>0 && at<=11)
            {
                string token=text.Substring(0,at);
                if(token.Length==1 || token=="LMB" || token=="RMB" || token.StartsWith("Hold ") || token=="Space" || token=="Release E" || token=="Release LMB")
                {
                    key=token;text=text.Substring(at).TrimStart();
                }
            }
            // The two parts are looked up separately, because a second pass would swap a changed key back.
            text=Keys.Say(text);
            if(key!=null)key=Keys.Say(key+"  ").TrimEnd(); // The spaces mark it as a key, not a word.
            float w=Mathf.Min(560,TextWidth(text,21)+36+(key==null?0:Mathf.Max(30,TextWidth(key,17)+14)+12));
            if(!layout.Place((layout.Width-w)/2,layout.Height*.66f,w,46,out var b))return false;
            Panel(b,text,seaGlass,DeckIcon.None,0,21,fill,key);
            return true;
        }
    }
}
