using UnityEngine;
using System;
namespace Minnow.Marine
{
    // Use the integrated 0.9.2 artwork and geometry in this independent station.
    sealed class RailHud
    {
        readonly Texture2D dial,needle,arrow,idle;
        static Texture2D Paint(int w,int h,Func<float,float,uint> sample){
            var t=new Texture2D(w,h,TextureFormat.RGBA32,false);
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                uint c=sample(x+.5f,y+.5f);
                t.SetPixel(x,h-y-1,new Color32((byte)(c>>24),(byte)(c>>16),(byte)(c>>8),(byte)c));
            }
            t.Apply(false,true);return t;
        }
        public RailHud(){
            dial=Paint(FightDial.Size,FightDial.Size,FightDial.Meter);
            needle=Paint(FightDial.NeedleWidth,FightDial.NeedleHeight,FightDial.Needle);
            arrow=Paint(FightDial.ArrowWidth,FightDial.ArrowHeight,FightDial.Active);
            idle=Paint(FightDial.ArrowWidth,FightDial.ArrowHeight,FightDial.Quiet);
        }
        public void Draw(float load,float pull){
            var f=new FightDial.Layout(1280,720,load);
            float s=FightDial.Scale;
            GUI.DrawTexture(new Rect(f.X,f.Y,s*FightDial.Size,s*FightDial.Size),dial);
            var prior=GUI.matrix;var m=f.NeedleToHud;var q=Matrix4x4.identity;
            q.m00=m.M11;q.m01=m.M21;q.m03=m.M31;q.m10=m.M12;q.m11=m.M22;q.m13=m.M32;
            GUI.matrix=prior*q;GUI.DrawTexture(new Rect(0,0,FightDial.NeedleWidth,FightDial.NeedleHeight),needle);
            GUI.matrix=prior;
            foreach(int sign in new[]{-1,1}){
                float x=f.ArrowX(sign),y=f.ArrowY;
                GUIUtility.ScaleAroundPivot(new Vector2(sign,1),new Vector2(x,y));
                GUI.DrawTexture(new Rect(x-27,y-35,54,70),pull*sign>.1f?arrow:idle);
                GUI.matrix=prior;
            }
        }
    }
}
