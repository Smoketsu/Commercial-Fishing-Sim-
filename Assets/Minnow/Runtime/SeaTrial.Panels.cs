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
        enum Icon { None,Time,Alert,Speaker,Radio,Arrow,Check,Box }
        static void Solid(float x,float y,float w,float h,Color c)
        {
            Color old=GUI.color;
            c.a*=old.a;GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=old;
        }
        static void Symbol(Icon icon,float x,float y,Color color,int bearing)
        {
            var matrix=GUI.matrix;
            void Stroke(float a,float b,float u,float v)
            {
                var d=new Vector2(u-a,v-b);
                GUIUtility.RotateAroundPivot(Mathf.Atan2(d.y,d.x)*Mathf.Rad2Deg,new Vector2(x+a,y+b));
                Solid(x+a-1,y+b-1.2f,d.magnitude+2,2.4f,color);
                GUI.matrix=matrix;
            }
            switch(icon)
            {
                case Icon.Time:
                    for(int i=0;i<12;i++)
                    {
                        float a=i*Mathf.PI/6,b=(i+1)*Mathf.PI/6;
                        Stroke(10*Mathf.Cos(a),10*Mathf.Sin(a),10*Mathf.Cos(b),10*Mathf.Sin(b));
                    }
                    Stroke(0,-6,0,0);Stroke(0,0,4,3);break;
                case Icon.Alert:
                    Stroke(-11,9,0,-11);Stroke(0,-11,11,9);Stroke(-11,9,11,9);
                    Stroke(0,-3,0,1);Solid(x-1.5f,y+4,3,3,color);break;
                case Icon.Speaker:
                    Stroke(-8,-3,-2,-8);Stroke(-2,-8,-2,8);Stroke(-2,8,-8,3);Stroke(-8,3,-8,-3);
                    Stroke(3,-4,5,0);Stroke(5,0,3,4);Stroke(7,-7,10,0);Stroke(10,0,7,7);break;
                case Icon.Radio:
                    Stroke(-7,-6,-7,10);Stroke(6,-6,6,10);Stroke(-7,10,6,10);Stroke(-7,-6,6,-6);
                    Stroke(-5,-12,-5,-6);Stroke(-3,-1,2,-1);Stroke(-3,3,2,3);break;
                case Icon.Arrow:
                    GUIUtility.RotateAroundPivot(bearing*45,new Vector2(x,y));
                    var saved=matrix;matrix=GUI.matrix;
                    Stroke(0,-10,0,10);Stroke(-8,-2,0,-10);Stroke(0,-10,8,-2);
                    GUI.matrix=saved;break;
                case Icon.Check:Stroke(-9,0,-3,6);Stroke(-3,6,9,-7);break;
                case Icon.Box:
                    Stroke(-10,-7,10,-7);Stroke(-10,8,10,8);Stroke(-10,-7,-10,8);Stroke(10,-7,10,8);
                    Stroke(-9,-2,9,-2);Stroke(0,-6,0,6);break;
            }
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
            Print(new Rect(x,b.Y,74,b.H),label.Substring(0,first).TrimEnd(),size-4,paper);
            x=b.X+b.W-94;
            for(int i=first;i<label.Length;i++)
            {
                char c=label[i];
                Print(new Rect(x,b.Y,19,b.H),c==':'?":":figures[c-'0'],size,paper);
                x+=c==':'?10:17;
            }
        }
        void Print(Rect bounds,string line,int size,Color color)
        {
            while(size>14 && TextWidth(line,size)>bounds.width)size--;
            type.fontSize=size;type.normal.textColor=color;
            GUI.Label(bounds,line,type);
        }
        void Panel(Box b,string label,Color accent,Icon icon=Icon.None,int bearing=0,int size=19,float fill=-1,string key=null)
        {
            var backing=deep;backing.a=contrast;
            Solid(b.X,b.Y,b.W,b.H,backing);Solid(b.X,b.Y,4,b.H,accent);
            float x=b.X+14;
            if(icon!=Icon.None)
            {
                Symbol(icon,x+9,b.Y+b.H*.5f,accent,bearing);x+=32;
            }
            if(key!=null)
            {
                float w=Mathf.Max(30,TextWidth(key,17)+14);
                Solid(x,b.Y+(b.H-28)/2,w,28,accent);
                Print(new Rect(x+7,b.Y,w-10,b.H),key,17,deep);
                x+=w+12;
            }
            if(icon==Icon.Time)PrintTime(b,x,label,size);
            else Print(new Rect(x,b.Y,b.X+b.W-x-10,b.H),label,size,paper);
            if(fill>=0)Solid(b.X,b.Y+b.H-4,b.W*Mathf.Clamp01(fill),4,accent);
        }
        void Tile(float x,float y,float w,float h,string label,Color accent,Icon icon=Icon.None,int size=19,float fill=-1)
        {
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
                Panel(b,text,c,directional?Icon.Arrow:Icon.None,dir,17);
                GUI.color=Color.white;
            }
        }
        void ActionHint(string text,float fill=-1)
        {
            if(string.IsNullOrWhiteSpace(text) || wheel)return;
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
            float w=Mathf.Min(560,TextWidth(text,21)+36+(key==null?0:Mathf.Max(30,TextWidth(key,17)+14)+12));
            if(layout.Place((layout.Width-w)/2,layout.Height*.66f,w,46,out var b))
                Panel(b,text,seaGlass,Icon.None,0,21,fill,key);
        }
    }
}
