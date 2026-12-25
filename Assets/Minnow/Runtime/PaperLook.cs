using System;
using System.Collections.Generic;
using UnityEngine;

namespace Minnow
{
    /// <summary>
    /// The look of the desk between trips: sheets of paper on a sea chart, slab letters for names and money, stamps, and one crimson
    /// button for the thing to do next. The menu during a trip has the navy look of MenuLook.cs. All of it works only inside OnGUI,
    /// and sizes are in the units of the current GUI.matrix. Guide: Docs/Menus.md.
    /// </summary>
    public static class PaperLook
    {
        // Ink: words, lines and the bar at the top. Crimson: the main button, stamps and warnings. White, Card, Kraft: papers.
        // Green: money that is yours. Faint: words that matter less.
        public static readonly Color Ink=Hex(0x2C2A27),Crimson=Hex(0xB5264F),White=Hex(0xFFFDF3),Card=Hex(0xFDF8E8),Kraft=Hex(0xC99A5B),
            Green=Hex(0x2C7A45),Faint=Hex(0x7A7468),Sand=Hex(0xF7F1DD),Note=Hex(0xFFE58A);
        public static Color Hex(int rgb)=>new Color((rgb>>16&255)/255f,(rgb>>8&255)/255f,(rgb&255)/255f);

        /// <summary>Slab: names and prices. Plain: everything else. Hand: written with a pen.</summary>
        public enum Type { Slab, Plain, Hand }
        internal static IEnumerable<string> Fonts=>files; // Their names, for loading them ahead.
        static readonly string[] files={"AlfaSlabOne","BarlowCondensed-SemiBold","Kalam-Bold"}; // Fonts in Runtime/Resources, in the order of Type.
        static GUIStyle[] types;                 // One style for each Type.
        static GUIStyle shade,field;             // The soft shadow under a sheet, and a number that can be typed.
        static Texture2D soft,ring,sideways,upward; // The shadow's picture, a circle line, and two that fade in to the right and to the top.
        static readonly GUIContent measure=new GUIContent();
        static void Ready()
        {
            if(types!=null && soft)return;
            types=new GUIStyle[files.Length];
            for(int i=0;i<files.Length;i++)
            {
                var font=Resources.Load<Font>(files[i]);
                if(!font)Debug.LogWarning(files[i]+" is missing from Runtime/Resources, so the desk uses the standard font.");
                types[i]=new GUIStyle{font=font,richText=false,clipping=TextClipping.Overflow};
            }
            field=new GUIStyle(types[0]){alignment=TextAnchor.MiddleCenter,clipping=TextClipping.Clip};
            field.normal.textColor=field.hover.textColor=field.focused.textColor=MenuLook.Lettering(Ink);
            // size: width of the picture, pixels. alpha: how solid each pixel is, from its place.
            Texture2D Draw(int size,Func<float,float,float> alpha)
            {
                var t=new Texture2D(size,size,TextureFormat.RGBA32,true){hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear};
                var dots=new Color32[size*size];
                for(int i=0;i<dots.Length;i++)dots[i]=new Color32(255,255,255,(byte)(255*Mathf.Clamp01(alpha(i%size+.5f-size/2,i/size+.5f-size/2))));
                t.SetPixels32(dots);t.Apply(true,true);return t;
            }
            const int edge=24;                   // Pixels over which the shadow fades out.
            soft=Draw(64,(x,y)=>
            {
                float u=Mathf.Max(0,Mathf.Abs(x)-(32-edge)),v=Mathf.Max(0,Mathf.Abs(y)-(32-edge)); // How far into the fading edge.
                float left=Mathf.Clamp01(1-Mathf.Sqrt(u*u+v*v)/edge);return left*left;
            });
            ring=Draw(512,(x,y)=>12-Mathf.Abs(Mathf.Sqrt(x*x+y*y)-242)); // A line 24 pixels wide.
            sideways=Draw(2,(x,y)=>x+.5f);upward=Draw(2,(x,y)=>y+.5f);
            shade=new GUIStyle{border=new RectOffset(edge,edge,edge,edge)};shade.normal.background=soft;
        }

        static void Write(GUIStyle style,Rect at,string text,int size,Color c,TextAnchor side,bool wrap)
        {
            if(Event.current.type!=EventType.Repaint)return;
            style.fontSize=size;style.normal.textColor=MenuLook.Lettering(c);style.alignment=side;style.wordWrap=wrap;
            GUI.Label(at,text,style);
        }
        /// <summary>Words on one line. They shrink when there is not enough room.</summary>
        public static void Say(Rect at,string text,int size,Color c,Type type=Type.Plain,TextAnchor side=TextAnchor.MiddleLeft)
        {
            float wide=Width(text,size,type);
            if(wide>at.width)size=Mathf.Max(8,Mathf.FloorToInt(size*at.width/wide));
            Write(types[(int)type],at,text,size,c,side,false);
        }
        /// <summary>Words that wrap at the edge of the box.</summary>
        public static void Lines(Rect at,string text,int size,Color c,TextAnchor side=TextAnchor.UpperLeft){Ready();Write(types[1],at,text,size,c,side,true);}
        public static float Width(string text,int size,Type type=Type.Plain)
        {
            Ready();
            var style=types[(int)type];style.fontSize=size;style.wordWrap=false;measure.text=text;return style.CalcSize(measure).x;
        }
        /// <summary>Height of wrapped words in a column this wide.</summary>
        public static float High(string text,float width,int size)
        {
            Ready();
            types[1].fontSize=size;types[1].wordWrap=true;measure.text=text;return types[1].CalcHeight(measure,width);
        }

        /// <summary>A plain box of one color. Its edges sit on whole pixels, so boxes that touch leave no line between them.</summary>
        public static void Fill(Rect at,Color c)
        {
            if(GUI.matrix.m01==0){MenuLook.Fill(Whole(at),c);return;}
            float dot=Mathf.Min(Dot,at.width,at.height); // Width of the fading edge, half inside the box and half outside.
            at=new Rect(at.x+dot/2,at.y+dot/2,at.width-dot,at.height-dot);
            MenuLook.Fill(at,c);Fade(at,dot,c,true);
        }
        /// <summary>A picture on a turned sheet. paper: the sheet's colour, which its edges fade into. fit: how the picture fills the box.</summary>
        public static void Print(Rect at,Texture picture,Color paper,ScaleMode fit=ScaleMode.StretchToFill)
        {
            GUI.DrawTexture(at,picture,fit);
            float dot=Dot;                       // Width of the fading edge, inside the picture.
            Fade(new Rect(at.x+dot,at.y+dot,at.width-2*dot,at.height-2*dot),dot,paper,false);
        }
        // One pixel of the screen, in the units drawn with now.
        static float Dot=>1/new Vector2(GUI.matrix.m00,GUI.matrix.m10).magnitude;
        // Four strips around a turned box, so its edges do not show steps. wide: their width. outward: solid at the box, or else at the far side.
        static void Fade(Rect at,float wide,Color c,bool outward)
        {
            if(Event.current.type!=EventType.Repaint)return;
            Ready();
            Rect Part(bool across,bool flip)     // The part of the picture that goes from clear to solid.
            {
                float from=flip?.75f:.25f,size=flip?-.5f:.5f;
                return across?new Rect(from,0,size,1):new Rect(0,from,1,size);
            }
            var old=GUI.color;c.a*=old.a;GUI.color=c;
            GUI.DrawTextureWithTexCoords(new Rect(at.x-wide,at.y,wide,at.height),sideways,Part(true,!outward));
            GUI.DrawTextureWithTexCoords(new Rect(at.xMax,at.y,wide,at.height),sideways,Part(true,outward));
            GUI.DrawTextureWithTexCoords(new Rect(at.x,at.y-wide,at.width,wide),upward,Part(false,outward));
            GUI.DrawTextureWithTexCoords(new Rect(at.x,at.yMax,at.width,wide),upward,Part(false,!outward));
            GUI.color=old;
        }
        // The box on whole pixels. A turned one stays as it is, because its edges do not follow the pixels.
        static Rect Whole(Rect r)=>GUI.matrix.m01!=0?r:Rect.MinMaxRect(MenuLook.Snap(r.x),MenuLook.Snap(r.y),MenuLook.Snap(r.xMax),MenuLook.Snap(r.yMax));
        /// <summary>Four lines around a box. thick: their width, inside the box.</summary>
        public static void Frame(Rect at,Color c,float thick=2)
        {
            at=Whole(at);
            if(GUI.matrix.m01==0)thick=Mathf.Max(1/GUI.matrix.m00,MenuLook.Snap(thick)); // The same on all four sides, and never thinner than a pixel.
            float lap=GUI.matrix.m01==0?0:Dot; // How far the sides of a turned frame reach under its top and foot, so their soft ends leave no faint line.
            Fill(new Rect(at.x,at.y,at.width,thick),c);Fill(new Rect(at.x,at.yMax-thick,at.width,thick),c);
            Fill(new Rect(at.x,at.y+thick-lap,thick,at.height-2*thick+2*lap),c);Fill(new Rect(at.xMax-thick,at.y+thick-lap,thick,at.height-2*thick+2*lap),c);
        }
        /// <summary>A sheet of paper with a soft shadow.</summary>
        public static void Sheet(Rect at,Color c)
        {
            if(Event.current.type!=EventType.Repaint)return;
            Ready();
            var old=GUI.color;GUI.color=new Color(.16f,.12f,.04f,.5f*old.a);
            shade.Draw(new Rect(at.x-16,at.y-6,at.width+32,at.height+36),false,false,false,false);
            GUI.color=old;Fill(at,c);
        }
        /// <summary>Everything drawn before Dispose is turned and scaled about a point.</summary>
        public readonly struct Turned : IDisposable
        {
            readonly Matrix4x4 before;           // GUI.matrix to put back.
            // about: the point that stays in place. degrees: clockwise. scale: 1 keeps the size.
            public Turned(Vector2 about,float degrees,float scale=1)
            {
                before=GUI.matrix;
                GUI.matrix=before*Matrix4x4.TRS(about,Quaternion.Euler(0,0,degrees),new Vector3(scale,scale,1))*Matrix4x4.Translate(-about);
            }
            public void Dispose()=>GUI.matrix=before;
        }
        /// <summary>Gives true on the frame it is pressed. fill: its colour, or none for an outlined one. A button that is off is faded.</summary>
        public static bool Button(Rect at,string text,int size,Color? fill=null,bool on=true)
        {
            bool was=GUI.enabled;GUI.enabled=was && on;
            bool hot=GUI.enabled && at.Contains(Event.current.mousePosition); // Under the pointer.
            bool pressed=GUI.Button(at,GUIContent.none,GUIStyle.none);
            var old=GUI.color;
            if(!GUI.enabled){var faded=old;faded.a*=.5f;GUI.color=faded;}
            GUI.enabled=true;                    // Unity fades controls that are off once more by itself.
            var face=fill??Card;                 // Its colour now.
            Fill(at,hot?Color.Lerp(face,fill==null?Kraft:Color.white,.2f):face);
            if(fill==null)Frame(at,Ink,3);
            Say(new Rect(at.x+10,at.y,at.width-20,at.height),text,size,fill==null?Ink:Color.white,Type.Plain,TextAnchor.MiddleCenter);
            GUI.color=old;GUI.enabled=was;
            return pressed;
        }
        /// <summary>A rubber stamp. middle: where it is hit. degrees: how crooked.</summary>
        public static void Stamp(Vector2 middle,string text,int size,Color c,float degrees=-7)
        {
            using(new Turned(middle,degrees))
            {
                float wide=Width(text,size,Type.Slab)+34,high=size*1.5f;
                var at=new Rect(middle.x-wide/2,middle.y-high/2,wide,high);
                Frame(at,c,6);Say(at,text,size,c,Type.Slab,TextAnchor.MiddleCenter);
            }
        }
        /// <summary>A bar that fills up. part: 0 to 1.</summary>
        public static void Bar(Rect at,float part)
        {
            Fill(new Rect(at.x,at.y,at.width*Mathf.Clamp01(part),at.height),Green);Frame(at,Ink,3);
        }
        /// <summary>A circle drawn on the chart. radius: to the middle of the line.</summary>
        public static void Ring(Vector2 middle,float radius,Color c)
        {
            Ready();
            float r=radius*256/242;              // Half the picture's width.
            var old=GUI.color;GUI.color=c;GUI.DrawTexture(new Rect(middle.x-r,middle.y-r,2*r,2*r),ring);GUI.color=old;
        }
        /// <summary>A dashed line.</summary>
        public static void Dashes(Vector2 from,Vector2 to,Color c)
        {
            float far=Vector2.Distance(from,to);
            if(far<1)return;
            using(new Turned(from,Mathf.Atan2(to.y-from.y,to.x-from.x)*Mathf.Rad2Deg))
                for(float x=0;x<far;x+=30)Fill(new Rect(from.x+x,from.y-3,Mathf.Min(18,far-x),6),c);
        }
        /// <summary>A number that can be typed, in large slab letters.</summary>
        public static string Number(Rect at,string text,int size,int digits)
        {
            Ready();
            field.fontSize=size;Fill(new Rect(at.x+8,at.yMax-4,at.width-16,3),Ink);
            return GUI.TextField(at,text,digits,field);
        }
    }
}
