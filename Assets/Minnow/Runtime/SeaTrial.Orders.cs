using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        struct Marked
        {
            public ulong Sender;
            public Anchor Anchor;
            public Order Order;
            public int Epoch,Expires;
        }
        readonly List<Marked> marks=new List<Marked>();
        readonly Dictionary<ulong,int> lastCall=new Dictionary<ulong,int>();
        bool wheel;
        float opened;
        Vector2 drag;
        Anchor aim;
        Order choice;

        Anchor AimAt(Sailor self)
        {
            var p=latest.Panel;
            if(p.Navigator>0 && latest.At(p.Navigator-1).Id==self.Id && p.Contact>0 && p.Confidence==100)
                return (Anchor)((int)Anchor.School1+p.Contact-1);
            Anchor result=Anchor.Helm;
            float best=-2;
            for(int j=0;j<(int)Anchor.School1;j++)
            {
                var a=(Anchor)j;
                if(a==Anchor.Buoy && p.Buoy!=0 || a==Anchor.Buyer && board==null) continue;
                Vector3 d=Callouts.Point(a,display.Hull,display.Fishing).U()-aimOrigin;
                float score=Vector3.Dot(aimForward,d.normalized);
                if(score>best) {best=score;result=a;}
            }
            return result;
        }
        bool OrderInput(Mouse mouse,Sailor self)
        {
            if(mouse==null || self.Mode==Mode.Ghost) {wheel=false;return false;}
            if(mouse.middleButton.wasPressedThisFrame)
            {
                wheel=true;opened=Time.unscaledTime;drag=Vector2.zero;aim=AimAt(self);choice=Order.Look;
            }
            if(!wheel) return false;
            drag+=mouse.delta.ReadValue();
            if(Time.unscaledTime-opened>.22f)
                choice=drag.sqrMagnitude<225 ? Order.Look:Mathf.Abs(drag.x)>Mathf.Abs(drag.y) ?
                    (drag.x>0 ? Order.Repair:Order.Return):(drag.y>0 ? Order.Help:Order.Brace);
            if(!mouse.middleButton.isPressed)
            {
                if(chartOpen && choice==Order.Look)
                {
                    if(plot.Focus.Progress==100)Submit(Plot.Mark);
                }
                else local.CallRpc(choice==Order.Return ? Anchor.Buyer:aim,choice,latest.Epoch);
                wheel=false;
            }
            return true;
        }
        public void HandleOrder(ulong sender,Anchor a,Order order,int seen)
        {
            if(!net.IsServer || !Sailing || local==null || seen!=epoch ||
                (lastCall.TryGetValue(sender,out int prior) && tick-prior<40) || !sim.Call(sender,a,order)) return;
            lastCall[sender]=tick;
            ShowOrder(sender,a,order,epoch,tick);
            local.MarkRpc(sender,a,order,epoch,tick);
        }
        public void ShowOrder(ulong sender,Anchor a,Order order,int seen,int issued)
        {
            if(seen!=latest.Epoch || issued+300<latest.Tick || latest.RecoveryClock.Active)return;
            bool grouped=false;
            for(int i=marks.Count-1;i>=0;i--)
            {
                var prior=marks[i];
                if(prior.Epoch!=seen || prior.Expires<=issued)continue;
                if(prior.Sender==sender && prior.Expires>=issued+300)return;
                if(prior.Anchor==a && prior.Order==order){grouped=true;marks.RemoveAt(i);}
            }
            for(int i=marks.Count-1;i>=0;i--) if(marks[i].Sender==sender) marks.RemoveAt(i);
            if(marks.Count>=6) marks.RemoveAt(0);
            marks.Add(new Marked{Sender=sender,Anchor=a,Order=order,Epoch=seen,Expires=issued+300});
            if(!grouped && !menu && warning) warning.PlayOneShot(knock,.35f);
        }
        void OrderHud(float w,float h)
        {
            var old=GUI.color;
            if(wheel && Time.unscaledTime-opened>.22f)
            {
                void Option(Order order,int x,int y)
                {
                    GUI.color=order==choice ? new Color(1,.8f,.32f):old;
                    GUI.Box(new Rect(w*.5f+x-70,h*.5f+y-16,140,32),
                        order==Order.Look ? (chartOpen?"Share fix":Callouts.Names[(int)aim]):order.ToString());
                }
                Option(Order.Help,0,-70);Option(Order.Repair,151,0);
                Option(Order.Brace,0,70);Option(Order.Return,-151,0);Option(Order.Look,0,0);
            }
            for(int i=marks.Count-1;i>=0;i--)
            {
                var m=marks[i];
                if(m.Epoch<latest.Epoch || m.Expires<latest.Tick) {marks.RemoveAt(i);continue;}
                if(m.Epoch!=latest.Epoch) continue;
                Vector3 point=Callouts.Point(m.Anchor,display.Hull,display.Fishing).U();
                PinWorld(point,NameOf(m.Sender)+" · "+m.Order+" · "+Callouts.Names[(int)m.Anchor],honey);
            }
            GUI.color=old;
        }
    }
}
