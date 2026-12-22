using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using static Minnow.Soundings;

namespace Minnow
{
    public struct PlotPacket : INetworkSerializeByMemcpy {public PlotState State;}
    public struct PlotChange : INetworkSerializeByMemcpy
    {
        public int Epoch,Revision,Lease,Number,Index;
        public Plot Action;
        public V Point;
    }
    public sealed partial class SeaTrial
    {
        PlotState plot;
        Plotter chart;
        Texture2D screen;
        bool reviewing,chartOpen,dynamicPractice,releaseButtons;
        int movingNode=-1,chartEpoch=-1;
        float refreshChart;
        V dragPoint;
        bool following=true;
        public void ReceivePlot(PlotPacket packet)
        {
            if(latest.DayClock<0 || latest.RecoveryClock.Active ||
                !packet.State.NewerThan(plot,latest.Epoch))return;
            plot=packet.State;
        }
        public void ChangePlot(ulong who,PlotChange change)
        {
            if(!net.IsServer || change.Epoch!=epoch || !Sailing)return;
            sim.PlotRequest(who,change.Action,change.Index,change.Point,change.Revision,change.Lease,
                change.Number,vessel.Pose);
        }
        void SharePlot()
        {
            if(!Sailing || sim.Mate==null)return;
            var state=sim.Mate.Display;state.Epoch=epoch;
            plot=state;
            // Odd ticks keep the chart off the 25 Hz world send.
            if(tick%10==1)local.PlotRpc(new PlotPacket{State=state});
        }
        void Submit(Plot action,int index=0,V point=default)
        {
            if(!chartOpen||plot.Epoch!=latest.Epoch||plot.Lease==0)return;
            local.PlotChangeRpc(new PlotChange{Action=action,Epoch=plot.Epoch,Revision=plot.Revision,
                Index=index,Lease=plot.Lease,Point=point,Number=action==Plot.Select?plot.At(index).Number:plot.Focus.Number});
            refreshChart=0;
        }
        void ClearChart()
        {
            chart=null;plot=default;releaseButtons=chartOpen=reviewing=false;movingNode=-1;chartEpoch=-1;
            if(deskScreen)Destroy(deskScreen.gameObject);
            if(chartGlass)Destroy(chartGlass);
            if(screen)Destroy(screen);
        }
        void InitChart()
        {
            if(chart!=null && chartEpoch==latest.Epoch)return;
            chart=new Plotter(view.lettering.bytes);
            chart.Compare=reviewing;chartEpoch=latest.Epoch;refreshChart=0;movingNode=-1;following=true;
            if(!screen)screen=new Texture2D(Plotter.W,Plotter.H,TextureFormat.RGBA32,false)
                {name="Gull Inlet sounder",wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Bilinear};
        }
        float PlotScale=>Plotter.Fit(Screen.width,Screen.height,hudScale);
        bool HasChart(Sailor self)=>latest.Fishing.Port.Moving && self.Mode==Mode.Deck &&
            DeckDisplay.Free(self,latest.Fishing,latest.Box.Owner,latest.Line.User) &&
            Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.Chart;
        string TableAction(Sailor self)
        {
            int slot=latest.Panel.Navigator-1;
            string other=slot>=0 && latest.At(slot).Id!=self.Id ? NameOf(latest.At(slot).Id):null;
            return Plotter.TablePrompt(latest.Fishing.Port.Moving,chartOpen,slot>=0,other);
        }
        void PlotInput(Keyboard k,Mouse m)
        {
            InitChart();
            #if UNITY_EDITOR || DEVELOPMENT_BUILD
            if(net.IsHost && k.f12Key.wasPressedThisFrame)inspect=!inspect;
#endif
            if(k.gKey.wasPressedThisFrame){chart.Compare=!chart.Compare;refreshChart=0;}
            if(k.cKey.wasPressedThisFrame){following=true;chart.Center=Fishery.Flat(latest.Hull.Origin);refreshChart=0;}
            if(m!=null)
            {
                Vector2 mouse=m.position.ReadValue();
                float x=(mouse.x-Screen.width*.5f)/PlotScale+Plotter.W*.5f;
                float y=(Screen.height*.5f-mouse.y)/PlotScale+Plotter.H*.5f;
                bool over=Plotter.OnMap(x,y);
                if(over && m.scroll.ReadValue().y!=0)
                {
                    V before=chart.World(x,y);
                    chart.Zoom=Mathf.Clamp(chart.Zoom*(m.scroll.ReadValue().y>0?1.28f:.78125f),.18f,9);
                    chart.Center+=before-chart.World(x,y);following=false;refreshChart=0;
                }
                if(over && m.rightButton.isPressed)
                {
                    var d=m.delta.ReadValue()/(PlotScale*chart.Zoom);
                    chart.Center-=At(d.x,d.y);following=false;refreshChart=0;
                }
                chart.Center.X=Mathf.Clamp(chart.Center.X,-1600,1900);
                chart.Center.Z=Mathf.Clamp(chart.Center.Z,-1800,1800);
                if(reviewing||chart.Compare)return;
                if(over && m.leftButton.wasPressedThisFrame)
                {
                    movingNode=chart.Pick(plot.Route,x,y);
                    if(movingNode==-1)movingNode=k.leftShiftKey.isPressed?-3:-2;
                }
                if(movingNode!=-1)
                {
                    dragPoint=chart.World(x,y);
                    if(!m.leftButton.isPressed)
                    {
                        if(over)
                        {
                            if(movingNode==-2)Submit(Plot.Add,0,dragPoint);
                            else if(movingNode==-3)Submit(Plot.Insert,0,dragPoint);
                            else Submit(Plot.Revise,movingNode,dragPoint);
                        }
                        movingNode=-1;
                    }
                }
            }
            if(reviewing||chart.Compare)return;
            if(k.tabKey.wasPressedThisFrame)
            {
                for(int i=1;i<=4;i++)
                {
                    int j=(plot.Selected+i)%4;
                    if(plot.At(j).Number>0){Submit(Plot.Select,j);break;}
                }
            }
            if(k.hKey.wasPressedThisFrame)Submit(Plot.Home);
            if(k.iKey.wasPressedThisFrame)Submit(Plot.Lead);
            if(k.xKey.wasPressedThisFrame)Submit(Plot.Clear);
            if(k.backspaceKey.wasPressedThisFrame)Submit(Plot.Remove);
        }
        void HoldChart(bool held,Sailor self)
        {
            bool active=held && HasChart(self) &&
                latest.Panel.Navigator>0 && latest.At(latest.Panel.Navigator-1).Id==Me;
            if(active!=chartOpen)
            {
                chartOpen=active;movingNode=-1;wheel=false;CancelPass();EndGrip();jump=false;saleHeld=0;
                refreshChart=0;
                if(active){releaseButtons=false;Unlock();}
                else {Lock();releaseButtons=true;}
            }
        }
        bool CheckChart(Keyboard k,Mouse m,Sailor self)
        {
            HoldChart(k.nKey.isPressed && Application.isFocused,self);
            if(!chartOpen)
            {
                if(releaseButtons && m!=null && (m.leftButton.isPressed||m.rightButton.isPressed))return true;
                releaseButtons=false;
                return false;
            }
            if(!OrderInput(m,self))PlotInput(k,m);
            return true;
        }
        MeshRenderer deskScreen;
        Mesh chartGlass;
        // Raised just above the plotting rule on the port chart table. Reuse the
        // baked HDRP display material, with an independent property block and UVs.
        void ShowTable(Sailor self)
        {
            bool show=latest.Fishing.Port.Moving && !latest.RecoveryClock.Active &&
                latest.DayClock>=0 && self.Local && !Deck.Big && self.Pos.Z>-.6f && !exterior && view.panel;
            if(deskScreen)deskScreen.enabled=show;
            if(!show)return;
            InitChart();
            if(!deskScreen)
            {
                var table=new GameObject("Navigator / chart glass",typeof(MeshFilter),typeof(MeshRenderer));
                table.transform.SetParent(view.hull,false);
                table.transform.localPosition=new Vector3(-.829f,1.102f,3.742f);
                chartGlass=new Mesh{name="Gull Inlet chart"};
                chartGlass.vertices=new[]{new Vector3(-.34f,0,-.198f),new Vector3(-.34f,0,.198f),
                    new Vector3(.34f,0,.198f),new Vector3(.34f,0,-.198f)};
                chartGlass.uv=new[]{Vector2.zero,Vector2.up,Vector2.one,Vector2.right};
                chartGlass.triangles=new[]{0,1,2,0,2,3};chartGlass.RecalculateNormals();chartGlass.RecalculateTangents();
                table.GetComponent<MeshFilter>().sharedMesh=chartGlass;
                deskScreen=table.GetComponent<MeshRenderer>();
                deskScreen.sharedMaterial=view.panel.sharedMaterial;
                var block=new MaterialPropertyBlock();
                block.SetTexture("_BaseColorMap",screen);block.SetTexture("_EmissiveColorMap",screen);
                deskScreen.SetPropertyBlock(block);
            }
            if(!chartOpen)RefreshPlot(false);
        }
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        bool inspect;
#endif
        void RefreshPlot(bool full)
        {
            var pose=latest.Hull;
            if(Time.unscaledTime>=refreshChart)
            {
                if(following && Inlet.Range(chart.Center,pose.Origin)*chart.Zoom>185)
                    chart.Center=Fishery.Flat(pose.Origin);
                var p=plot.Epoch==latest.Epoch&&!reviewing?plot:default;
                if(p.Cone==0){p.Cone=64;p.Reach=120;}
                if(movingNode>=0 && movingNode<p.Route.Count)p.Route.Put(movingNode,dragPoint);
                if(movingNode==-2)p.Route.Insert(p.Route.Count,dragPoint);
                if(movingNode==-3)p.Route.Insert(0,dragPoint);
                string alert=reviewing?"PIER PREVIEW   /   ESC CLOSE":latest.Risk.Water.Alarm?"BILGE ALARM":
                    latest.Risk.Alert?"SQUALL   /   Q BRACE":null;
                for(int i=0;i<6;i++)if(latest.At(i).Id!=0 && Danger.Wet(latest.At(i).Mode))alert="CREW OVERBOARD";
                var here=Region.Now.Id; // The boat's own region, put back after drawing.
                try
                {
                    if(reviewing)Region.Use(board.Contract.Region); // At the pier, borrow the contract's water for its chart.
                    chart.Draw(pose,p,reviewing?1260:latest.DayClock<=0?-1:(latest.DayClock+49)/50,
                        latest.Panel.Red!=0,latest.Sea,latest.Fishing.Hold.Total+(board?.LoadCount??0),alert);
                }
                finally{Region.Use(here);}
                #if UNITY_EDITOR || DEVELOPMENT_BUILD
                if(full && inspect && !reviewing && net.IsHost && sim.Grounds!=null)
                    chart.Inspect(sim.Grounds,p,sim.Mate.MarkedId);
#endif
                screen.LoadRawTextureData(chart.Pixels);screen.Apply(false,false);
                refreshChart=Time.unscaledTime+(!full?.8f:movingNode==-1?.16f:.07f);
            }
        }
        void PaintPlot()
        {
            if(Event.current.type!=EventType.Repaint)return;
            InitChart();
            RefreshPlot(true);
            var old=GUI.matrix;var tint=GUI.color;
            GUI.matrix=Matrix4x4.identity;GUI.color=Color.white;
            float w=Plotter.W*PlotScale,h=Plotter.H*PlotScale;
            GUI.DrawTexture(new Rect((Screen.width-w)*.5f,(Screen.height-h)*.5f,w,h),screen);
            GUI.color=tint;GUI.matrix=old;
        }
        void Guidance(Sailor self,float width,float height)
        {
            if(plot.Epoch!=latest.Epoch || plot.Tick==0 || !latest.Fishing.Port.Moving)return;
            var f=latest.Hull;var r=plot.Route;
            string text=null;bool danger=false;
            if(r.Arrived!=0 && plot.Tick-r.Arrived<120)text="Waypoint reached";
            else if(r.Count>0)
            {
                var offset=r.A-f.Origin;
                float bearing=Bearing(offset),turn=Danger.Delta(bearing,f.Heading);
                if(!r.Length(f.Origin,out _,false)){text="Route blocked · Add a bend";danger=true;}
                else text=$"{bearing:000}°   {(Mathf.Abs(turn)<4?"Ahead":turn<0?"Port":"Stbd")} {Mathf.Abs(turn):F0}°   /   {Fishery.Flat(offset).Length():F0} m";
            }
            if(latest.DayClock>0)
            {
                float speed=Course.Cruise(f,latest.Panel.Red!=0,latest.Sea,latest.Fishing.Hold.Total+(board?.LoadCount??0));
                if(!r.Length(f.Origin,out float distance,true))
                {danger=true;text=(text==null?"":text+"   /   ")+"Check return leg";}
                else
                {
                    int spare=latest.DayClock/50-Mathf.CeilToInt(distance/speed)-15;
                    danger|=spare<=120;
                    text=(text==null?"":text+"   /   ")+$"Home est. {Mathf.Abs(spare)}s "+(spare>=0?"spare":"late");
                }
            }
            if(text!=null)
            {
                float span=Mathf.Min(540,width*.51f);
                Tile((width-span)*.5f,height-115,span,34,text,danger?honey:seaGlass,DeckIcon.None,16);
            }
            if(plot.MarkNumber>0 && plot.Tick-plot.MarkTick<=6000 && Leg(f.Origin,plot.Mark))
                PinWorld(plot.Mark.U()+Vector3.up*1.4f,$"Fix T{plot.MarkNumber}  ·  {(plot.Tick-plot.MarkTick)/50}s ago",honey);
        }
    }
}
