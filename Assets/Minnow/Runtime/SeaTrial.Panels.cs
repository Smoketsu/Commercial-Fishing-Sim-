using System.Collections.Generic;
using UnityEngine;
using Box=Minnow.DeckLayout.Box;

namespace Minnow
{
    // The look of every prompt and readout at sea and on the quay: outlined words, round icons and pictures of keys, without boxes.
    // Core/PromptLine.cs splits a prompt into keys and words, Core/KeyArt.cs paints the keys. Guide: Docs/Prompts.md.
    public sealed partial class SeaTrial
    {
        readonly DeckLayout layout=new DeckLayout();
        GUIStyle type;
        readonly GUIContent measure=new GUIContent();
        static readonly Color paper=new Color(.98f,.98f,.94f),seaGlass=new Color(.45f,.93f,.81f),
            honey=new Color(1,.77f,.34f),signalRed=new Color(1,.41f,.34f),deep=new Color(.035f,.105f,.145f);
        readonly Texture2D[] glyphs=new Texture2D[DeckGlyphs.Count];
        readonly Texture2D[] keyArt=new Texture2D[4]; // One picture for each KeyShape.
        Texture2D disc;                               // A white circle, tinted for the icons.
        const float KeyRoom=6;                        // Space inside a key, on both sides of its letters.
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
        static Texture2D Bake(string name,int wide,int high,Color32[] pixels)
        {
            var tex=new Texture2D(wide,high,TextureFormat.RGBA32,true)
            {
                name=name,hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear
            };
            tex.SetPixels32(pixels);tex.Apply(true,true);
            return tex;
        }
        void PrepareKeys()
        {
            for(int shape=0;shape<keyArt.Length;shape++)
            {
                var paint=KeyArt.Raster((KeyShape)shape); // Four bytes for each pixel.
                var pixels=new Color32[paint.Length/4];
                for(int i=0;i<pixels.Length;i++)pixels[i]=new Color32(paint[4*i],paint[4*i+1],paint[4*i+2],paint[4*i+3]);
                keyArt[shape]=Bake("Key "+(KeyShape)shape,KeyArt.Wide((KeyShape)shape)*KeyArt.Scale,KeyArt.High*KeyArt.Scale,pixels);
            }
            const int n=96;                               // Width of the circle's picture, pixels.
            var round=new Color32[n*n];
            for(int i=0;i<round.Length;i++)
            {
                float x=i%n+.5f-n/2,y=i/n+.5f-n/2;        // From the middle.
                round[i]=new Color32(255,255,255,(byte)(255*Mathf.Clamp01(n/2-1-Mathf.Sqrt(x*x+y*y))));
            }
            disc=Bake("Icon disc",n,n,round);
        }
        void DisposeGlyphs()
        {
            foreach(var tex in glyphs)if(tex)Destroy(tex);
            foreach(var tex in keyArt)if(tex)Destroy(tex);
            if(disc)Destroy(disc);
        }
        // The colours for one kind of line. accent: seaGlass for calm, honey for soon, signalRed for now. Gives the words' colour.
        static Color Tone(Color accent,out Color badge)
        {
            bool red=accent.g<.5f,amber=!red && accent.b<.5f; // signalRed has little green, honey has little blue.
            badge=red?new Color(.86f,.25f,.16f):amber?new Color(.93f,.54f,.11f):new Color(.12f,.54f,.53f);
            return red?new Color(1,.73f,.65f):amber?new Color(1,.82f,.48f):paper;
        }
        void Disc(float x,float y,float size,Color color)
        {
            var old=GUI.color;color.a*=old.a;GUI.color=color;
            GUI.DrawTexture(new Rect(x-size/2,y-size/2,size,size),disc);GUI.color=old;
        }
        // A round icon. x, y: its middle. size: across, with its dark rim.
        void Symbol(DeckIcon icon,float x,float y,float size,Color badge,int bearing)
        {
            Disc(x,y,size,deep);Disc(x,y,size-6,badge);
            float mark=size*.66f;                         // The drawing inside.
            var old=GUI.color;var c=paper;c.a*=old.a;GUI.color=c;
            GUI.DrawTexture(new Rect(x-mark/2,y-mark/2,mark,mark),glyphs[DeckGlyphs.Slot(icon,bearing)]);
            GUI.color=old;
        }
        float TextWidth(string line,int size)
        {
            type.fontSize=size;measure.text=line;
            return type.CalcSize(measure).x;
        }
        // Width of a readout's line as Line draws it, with the pictures of its keys.
        float LineWidth(string text,int size)
        {
            var parts=PromptLine.Read(text);
            return PromptLine.HasKeys(parts)?Actions(parts,0,0,size,default,false):TextWidth(text,size);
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
        void PrintTime(Box b,float x,string label,int size,Color color)
        {
            int first=label.Length-5;
            Print(new Rect(x,b.Y,82,b.H),label.Substring(0,first).TrimEnd(),size,color);
            x=b.X+b.W-84;
            for(int i=first;i<label.Length;i++)
            {
                char c=label[i];
                Print(new Rect(x,b.Y,19,b.H),c==':'?":":figures[c-'0'],size,color);
                x+=c==':'?8:15;
            }
        }
        // Words with a dark outline, so they read over sky, water and deck. They are drawn eight times around and once on top.
        // shortcut: nine draws for each text, move to a font shader if the readouts ever show up in the frame time.
        void Outlined(Rect bounds,GUIContent words,GUIStyle style,Color color)
        {
            float rim=style.fontSize>=16?2.6f:2;          // Width of the outline.
            var dark=deep;dark.a=contrast;                // The player's setting.
            style.normal.textColor=dark;
            for(int i=0;i<8;i++)
            {
                float a=i*Mathf.PI/4;                     // Direction of this copy.
                GUI.Label(new Rect(bounds.x+rim*Mathf.Cos(a),bounds.y+rim*Mathf.Sin(a),bounds.width,bounds.height),words,style);
            }
            style.normal.textColor=color;
            GUI.Label(bounds,words,style);
        }
        void Print(Rect bounds,string line,int size,Color color)
        {
            float width=TextWidth(line,size);             // Also puts the line in measure and the size in type.
            while(size>14 && width>bounds.width)width=TextWidth(line,--size);
            type.clipping=width>bounds.width?TextClipping.Clip:TextClipping.Overflow; // The outline may stand out a little.
            Outlined(bounds,measure,type,color);
        }

        static bool IsMouse(string key,out KeyShape shape)
        {
            shape=key=="LMB"?KeyShape.Left:key=="RMB"?KeyShape.Right:key=="MMB"?KeyShape.Middle:KeyShape.Cap;
            return shape!=KeyShape.Cap;
        }
        // What is written on a key: the player's own key.
        static string Face(string key)=>Keys.Say(key+"  ").TrimEnd();
        // Draws or measures one key and gives its width. x: its left edge. mid: height of its middle. size: text size of the line.
        float DrawKey(string key,float x,float mid,int size,bool draw)
        {
            float scale=size/27f,high=KeyArt.High*scale;  // A full-size key goes with text of size 27.
            if(IsMouse(key,out var shape))
            {
                float across=KeyArt.MouseWide*scale;
                if(draw)GUI.DrawTexture(new Rect(x,mid-high/2,across,high),keyArt[(int)shape]);
                return across;
            }
            string face=Face(key);
            int letters=Mathf.Max(11,Mathf.RoundToInt(21*scale)); // Text size on the key.
            float text=TextWidth(face,letters),wide=Mathf.Max(KeyArt.CapWide*scale,text+2*(KeyRoom+4)*scale);
            if(!draw)return wide;
            float end=KeyArt.CapEnd*scale,part=(float)KeyArt.CapEnd/KeyArt.CapWide; // One end of the key, on screen and in the picture.
            void Piece(float left,float across,float from,float share)=>
                GUI.DrawTextureWithTexCoords(new Rect(left,mid-high/2,across,high),keyArt[0],new Rect(from,0,share,1));
            // The middle goes first and reaches two screen pixels under both ends. However Unity rounds the pieces, no gap can show.
            float under=2/GUI.matrix.m00;
            Piece(x+end-under,wide-2*(end-under),part,1-2*part);Piece(x,end,0,part);Piece(x+wide-end,end,1-part,part);
            type.normal.textColor=deep;type.clipping=TextClipping.Overflow;
            GUI.Label(new Rect(x+(wide-text)/2,mid-high/2-2.5f*scale,text,high),measure,type);
            return wide;
        }
        // Draws or measures a prompt with pictures of its keys, and gives its width.
        float Actions(List<PromptPart> parts,float x,float mid,int size,Color color,bool draw)
        {
            float start=x,space=size*.42f;                // Left edge of the line, and the space between a key and its words.
            void Words(string words)
            {
                float across=TextWidth(words,size);
                if(draw){type.clipping=TextClipping.Overflow;Outlined(new Rect(x,mid-size,across,size*2),measure,type,color);}
                x+=across;
            }
            for(int i=0;i<parts.Count;i++)
            {
                if(i>0)x+=size*1.1f;                      // Space between two actions.
                if(parts[i].Before.Length>0){Words(parts[i].Before);x+=space;}
                foreach(string key in parts[i].Keys)x+=DrawKey(key,x,mid,size,draw)+space*.4f; // Keys pressed together stand close.
                if(parts[i].Keys.Length>0)x+=space*.6f;
                Words(Keys.Say(parts[i].Words));
            }
            return x-start;
        }
        // One line of a readout: pictures for its keys if it has any, or else only words.
        void Line(Rect bounds,string text,int size,Color color)
        {
            var parts=PromptLine.Read(text);
            if(!PromptLine.HasKeys(parts)){Print(bounds,Keys.Say(text),size,color);return;}
            while(size>12 && Actions(parts,0,0,size,color,false)>bounds.width)size--;
            Actions(parts,bounds.x,bounds.y+bounds.height/2,size,color,true);
        }
        // One readout. accent: how urgent it is, as for Tone. bearing: where an arrow points, in eighths of a turn. fill: a bar, 0 to 1.
        void Panel(Box b,string label,Color accent,DeckIcon icon=DeckIcon.None,int bearing=0,int size=19,float fill=-1)
        {
            var words=Tone(accent,out var badge);
            float x=b.X+4;                                // Left edge of the words.
            if(icon!=DeckIcon.None)
            {
                float round=Mathf.Min(b.H,42);            // Width of the icon.
                Symbol(icon,b.X+round/2,b.Y+b.H*.5f,round,badge,bearing);
                x=b.X+round+8;
            }
            if(icon==DeckIcon.Time && DeckGlyphs.EndsInClock(label))PrintTime(b,x,label,size,words);
            else Line(new Rect(x,b.Y,b.X+b.W-x-4,b.H),label,size,words);
            if(fill<0)return;
            float left=x,room=Mathf.Min(b.X+b.W-x-4,LineWidth(label,size)); // The bar's place, as wide as the words.
            Solid(left-2,b.Y+b.H-6,room+4,8,deep);Solid(left,b.Y+b.H-4,room*Mathf.Clamp01(fill),4,badge);
        }
        void Tile(float x,float y,float w,float h,string label,Color accent,DeckIcon icon=DeckIcon.None,int size=19,float fill=-1)
        {
            if(layout.Place(x,y,w,h,out var b))Panel(b,label,accent,icon,0,size,fill);
        }
        void PinWorld(Vector3 point,string text,Color tint,bool directional=true)
        {
            var p=eyes.WorldToScreenPoint(point);
            float x=p.x/GUI.matrix.m00,y=layout.Height-p.y/GUI.matrix.m11;
            if(!directional && (p.z<.05f || p.z>24 || x<0 || x>layout.Width || y<0 || y>layout.Height))return;
            float width=Mathf.Min(342,TextWidth(text,17)+(directional?50:12));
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
        // A prompt at a fixed place. x, mid: its middle.
        void Centred(string text,float x,float mid,int size)
        {
            var parts=PromptLine.Read(text);
            Actions(parts,x-Actions(parts,0,0,size,paper,false)/2,mid,size,paper,true);
        }
        // The prompt under the middle of the view. fill: progress of a held key, 0 to 1, or below nought for none.
        // Shows the keys of the live action. fill: progress bar, 0 to 1, below 0 for none. top: where its upper edge goes, as a share of the picture's height.
        bool ActionHint(string text,float fill=-1,float top=.66f)
        {
            if(string.IsNullOrWhiteSpace(text) || wheel)return false;
            var parts=PromptLine.Middle(text);
            int size=27;                                  // Text size. Smaller only when the prompt is too wide.
            float w;                                      // Width of the prompt.
            while((w=Actions(parts,0,0,size,paper,false))>640 && size>16)size--;
            if(!layout.Place((layout.Width-w)/2,layout.Height*top,w,46,out var b))return false;
            Actions(parts,b.X,b.Y+23,size,paper,true);
            if(fill>=0)
            {
                Tone(seaGlass,out var badge);
                Solid(b.X-2,b.Y+46,b.W+4,9,deep);Solid(b.X,b.Y+48,b.W*Mathf.Clamp01(fill),5,badge);
            }
            return true;
        }
    }
}
