using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// The look every menu shares: dark panels with round corners, painted boards to press, large words in Lilita One and small ones
    /// in Nunito. All of it works only inside OnGUI. Sizes are in the units of the current GUI.matrix. Guide: Docs/Menus.md.
    /// </summary>
    public static class MenuLook
    {
        // Ink: heads and feet of a panel. Panel: its middle. Card: a box on it. Line: thin lines. Cream, Soft: main and quiet words.
        public static readonly Color Ink=Hex(0x09202B),Panel=Hex(0x0F2C38),Card=Hex(0x173D4B),Line=Hex(0x2B5868),
            Cream=Hex(0xFBF3DC),Soft=Hex(0xB9CCD0),Gold=Hex(0xFFC457),Good=Hex(0x73EDCF),Bad=Hex(0xFF8A78);
        // Boards. Teal: ordinary. Orange: the one main thing to do on a screen. Blue: the page that is open. Red: leaves or deletes.
        public static readonly Color Teal=Hex(0x1F8A87),Orange=Hex(0xC4620F),Blue=Hex(0x2F52A0),Red=Hex(0x9C3426);
        static Color Hex(int rgb)=>new Color((rgb>>16&255)/255f,(rgb>>8&255)/255f,(rgb&255)/255f);

        static Texture2D disc;                  // A white circle. Its quarters are the corners of every box.
        static GUIStyle big,small;              // Lilita One and Nunito.
        static GUIStyle grip;                   // The part of a slider that is dragged. Drawn here, so it has no picture of its own.
        static GUISkin skin;                    // For scroll bars, text boxes and plain GUILayout labels.
        static Texture2D dark,lit;              // One dot each: a text box, and one being typed in.

        /// <summary>Unity's own controls in the same look. Set it as GUI.skin while a menu is drawn.</summary>
        public static GUISkin Skin {get {Ready();return skin;}}
        static void Ready()
        {
            if(skin && disc)return;
            const int n=128;                    // Width of the circle, pixels.
            disc=new Texture2D(n,n,TextureFormat.RGBA32,true){name="Menu corner",hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear};
            var dots=new Color32[n*n];
            for(int i=0;i<dots.Length;i++)
            {
                float x=i%n+.5f-n/2,y=i/n+.5f-n/2; // From the middle.
                dots[i]=new Color32(255,255,255,(byte)(255*Mathf.Clamp01(n/2-Mathf.Sqrt(x*x+y*y))));
            }
            disc.SetPixels32(dots);disc.Apply(true,true);
            Texture2D Dot(Color c)
            {
                var t=new Texture2D(1,1){hideFlags=HideFlags.HideAndDontSave};
                t.SetPixel(0,0,c);t.Apply();return t;
            }
            dark=Dot(new Color(.02f,.06f,.085f));lit=Dot(new Color(.05f,.17f,.2f));
            Font Load(string name)
            {
                var font=Resources.Load<Font>(name);
                if(!font)Debug.LogWarning(name+" is missing from Runtime/Resources, so the menus use the standard font.");
                return font;
            }
            skin=Object.Instantiate(GUI.skin);skin.hideFlags=HideFlags.HideAndDontSave;
            small=new GUIStyle(GUI.skin.label){font=Load("Nunito-Bold"),wordWrap=true,richText=false,padding=new RectOffset(),margin=new RectOffset(),clipping=TextClipping.Overflow};
            big=new GUIStyle(small){font=Load("LilitaOne"),wordWrap=false};
            grip=new GUIStyle{fixedWidth=24,fixedHeight=24};
            var label=skin.label;label.font=small.font;label.fontSize=17;label.wordWrap=true;label.richText=true;label.normal.textColor=Lettering(Cream);
            var field=skin.textField;field.font=small.font;field.fontSize=19;field.border=new RectOffset();field.padding=new RectOffset(10,10,6,6);
            field.normal.background=field.hover.background=dark;field.focused.background=lit;
            field.normal.textColor=field.hover.textColor=field.focused.textColor=Lettering(Cream);
        }

        public static void Fill(Rect at,Color c)
        {
            var old=GUI.color;c.a*=old.a;GUI.color=c;GUI.DrawTexture(at,Texture2D.whiteTexture);GUI.color=old;
        }
        /// <summary>A box with round corners. round: their radius. top, foot: which corners are round. The others stay square.</summary>
        public static void Box(Rect at,Color c,float round=14,bool top=true,bool foot=true)
        {
            if(Event.current.type!=EventType.Repaint)return;
            Ready();
            at=Rect.MinMaxRect(Snap(at.x),Snap(at.y),Snap(at.xMax),Snap(at.yMax));
            float s=GUI.matrix.m00;             // Pixels to a unit.
            float r=Mathf.Min(Snap(round),Mathf.Floor(Mathf.Min(at.width,at.height)*s/2+.01f)/s),up=top?r:0,down=foot?r:0; // Height of the two rows with corners.
            var old=GUI.color;c.a*=old.a;GUI.color=c;
            void Corner(float x,float y,float u,float v)=>GUI.DrawTextureWithTexCoords(new Rect(x,y,r,r),disc,new Rect(u,v,.5f,.5f));
            if(top)
            {
                Corner(at.x,at.y,0,.5f);Corner(at.xMax-r,at.y,.5f,.5f);
                GUI.DrawTexture(new Rect(at.x+r,at.y,at.width-2*r,r),Texture2D.whiteTexture);
            }
            GUI.DrawTexture(new Rect(at.x,at.y+up,at.width,at.height-up-down),Texture2D.whiteTexture);
            if(foot)
            {
                Corner(at.x,at.yMax-r,0,0);Corner(at.xMax-r,at.yMax-r,.5f,0);
                GUI.DrawTexture(new Rect(at.x+r,at.yMax-r,at.width-2*r,r),Texture2D.whiteTexture);
            }
            GUI.color=old;
        }
        /// <summary>GUILayout inside a box. It starts on a whole pixel, which Snap counts on.</summary>
        public static void Area(Rect at){at.x=Snap(at.x);at.y=Snap(at.y);GUILayout.BeginArea(at);}
        static Rect Inset(Rect r,float by)=>new Rect(r.x+by,r.y+by,r.width-2*by,r.height-2*by);

        /// <summary>
        /// The colour to give a style so that its words come out in c. A built game takes the colour of words for a linear one and
        /// shows them darker, which gamma undoes. The Unity Editor shows them as they are.
        /// </summary>
        public static Color Lettering(Color c)=>Application.isEditor?c:c.gamma;
        /// <summary>A place moved to whole screen pixels, so that two pictures side by side leave no gap. Only without rotation.</summary>
        public static float Snap(float at){float s=GUI.matrix.m00;return Mathf.Round(at*s)/s;}
        static void Write(GUIStyle style,Rect at,string text,int size,Color c,TextAnchor side)
        {
            if(Event.current.type!=EventType.Repaint)return;
            style.fontSize=size;style.normal.textColor=Lettering(c);style.alignment=side;
            GUI.Label(at,text,style);
        }
        /// <summary>Large words on one line. They shrink when there is not enough room.</summary>
        public static void Head(Rect at,string text,int size,Color c,TextAnchor side=TextAnchor.MiddleLeft)
        {
            Ready();
            float wide=HeadWidth(text,size);
            if(wide>at.width)size=Mathf.Max(8,Mathf.FloorToInt(size*at.width/wide));
            Write(big,at,text,size,c,side);
        }
        /// <summary>Small words. They wrap at the edge of the box.</summary>
        public static void Say(Rect at,string text,Color c,int size=17,TextAnchor side=TextAnchor.UpperLeft){Ready();Write(small,at,text,size,c,side);}
        static readonly GUIContent measure=new GUIContent();
        public static float HeadWidth(string text,int size){Ready();big.fontSize=size;measure.text=text;return big.CalcSize(measure).x;}
        /// <summary>Height of small words in a column this wide.</summary>
        public static float SayHeight(string text,float width,int size=17){Ready();small.fontSize=size;measure.text=text;return small.CalcHeight(measure,width);}
        /// <summary>A name on the left and a value on the right of one line.</summary>
        public static void Pair(Rect at,string name,string value,Color c,int size=21)
        {
            Say(at,name,Soft,17,TextAnchor.MiddleLeft);Head(at,value,size,c,TextAnchor.MiddleRight);
        }

        /// <summary>A painted board to press. Gives true on the frame it is pressed. A board that is off is faded.</summary>
        public static bool Board(Rect at,string text,Color paint,int size=20,bool on=true)
        {
            bool was=GUI.enabled;GUI.enabled=was && on;
            bool hot=GUI.enabled && at.Contains(Event.current.mousePosition);
            bool pressed=GUI.Button(at,GUIContent.none,GUIStyle.none);
            var old=GUI.color;
            if(!GUI.enabled){var faded=old;faded.a*=.45f;GUI.color=faded;}
            GUI.enabled=true;                   // Unity fades controls that are off once more by itself.
            var face=hot?Color.Lerp(paint,Color.white,.16f):paint;
            Box(at,face,10);Box(Inset(at,4),Cream,7);Box(Inset(at,5.5f),face,5.5f);
            Head(new Rect(at.x+12,at.y,at.width-24,at.height),text,size,Cream,TextAnchor.MiddleCenter);
            GUI.color=old;GUI.enabled=was;
            return pressed;
        }
        /// <summary>The same board in a GUILayout column.</summary>
        public static bool Board(string text,float high=42,Color? paint=null)
        {
            GUILayout.Space(3);
            bool pressed=Board(GUILayoutUtility.GetRect(60,high,GUILayout.ExpandWidth(true)),text,paint??Teal,18);
            GUILayout.Space(3);
            return pressed;
        }
        /// <summary>A card to pick from a few. The picked one has a gold edge.</summary>
        public static bool Pick(Rect at,bool picked,bool on=true)
        {
            bool was=GUI.enabled;GUI.enabled=was && on;
            bool hot=GUI.enabled && at.Contains(Event.current.mousePosition);
            bool pressed=GUI.Button(at,GUIContent.none,GUIStyle.none);
            GUI.enabled=was;
            if(picked)Box(at,Gold,16);
            Box(picked?Inset(at,4):at,hot && !picked?Color.Lerp(Card,Color.white,.08f):Card,picked?12:16);
            return pressed;
        }
        /// <summary>A few short choices side by side. Gives the picked one.</summary>
        public static int Row(Rect at,int picked,string[] names,int size=18)
        {
            float wide=(at.width-6*(names.Length-1))/names.Length; // Of one board.
            for(int i=0;i<names.Length;i++)
                if(Board(new Rect(at.x+i*(wide+6),at.y,wide,at.height),names[i],i==picked?Blue:Teal,size))picked=i;
            return picked;
        }
        public static int Row(int picked,params string[] names)
        {
            GUILayout.Space(3);
            picked=Row(GUILayoutUtility.GetRect(60,40,GUILayout.ExpandWidth(true)),picked,names);
            GUILayout.Space(3);
            return picked;
        }
        /// <summary>A heading in a GUILayout column.</summary>
        public static void Title(string text,Color? c=null)
        {
            GUILayout.Space(8);
            Head(GUILayoutUtility.GetRect(60,30,GUILayout.ExpandWidth(true)),text,23,c??Gold);
        }
        /// <summary>An on and off switch in a GUILayout column.</summary>
        public static bool Switch(bool on,string text)
        {
            var at=GUILayoutUtility.GetRect(60,36,GUILayout.ExpandWidth(true));
            if(GUI.Button(at,GUIContent.none,GUIStyle.none))on=!on;
            var track=new Rect(at.xMax-52,at.y+5,52,26);
            Box(track,on?Teal:Ink,13);
            Box(new Rect(on?track.xMax-24:track.x+2,track.y+2,22,22),on?Cream:Soft,11);
            Say(new Rect(at.x,at.y,at.width-64,at.height),text,Cream,17,TextAnchor.MiddleLeft);
            return on;
        }
        /// <summary>A slider in a GUILayout column. shown: the value as the player reads it, or null for a percentage of max.</summary>
        public static float Slide(string text,float value,float min,float max,string shown=null)
        {
            var at=GUILayoutUtility.GetRect(60,56,GUILayout.ExpandWidth(true));
            Say(new Rect(at.x,at.y,at.width-90,28),text,Cream,17,TextAnchor.MiddleLeft);
            Head(new Rect(at.xMax-90,at.y,90,28),shown??Mathf.RoundToInt(value/max*100)+"%",18,Gold,TextAnchor.MiddleRight);
            var bar=new Rect(at.x,at.y+30,at.width,24);
            Ready();
            value=GUI.HorizontalSlider(bar,value,min,max,GUIStyle.none,grip);
            float x=bar.x+(bar.width-24)*Mathf.InverseLerp(min,max,value); // Left edge of the grip.
            Box(new Rect(bar.x,bar.y+8,bar.width,8),Ink,4);Box(new Rect(bar.x,bar.y+8,x-bar.x+12,8),Teal,4);
            Box(new Rect(x,bar.y,24,24),Cream,12);
            return value;
        }
        /// <summary>Goes over a whole panel after it is drawn, so clicks that miss a button do not reach what is under it.</summary>
        public static void Catch(Rect panel)
        {
            var e=Event.current;
            if((e.isMouse || e.type==EventType.ScrollWheel) && panel.Contains(e.mousePosition))e.Use();
        }
    }
}
