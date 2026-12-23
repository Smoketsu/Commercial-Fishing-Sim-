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
        bool chartWanted;      // The player has opened the chart and not closed it yet.
        bool dragged;          // The mouse moved since it was pressed on the chart, so it isn't a click.
        int insertAt;          // Leg being bent, while movingNode is -3. -2: pressed on open water. 0 and up: a marker.
        int dragCount,dragArrived; // Number of markers, and when one was last reached, as the drag began.
        V grabbed;             // World point under the mouse when it was pressed.
        Vector2 chartPressedAt;// Screen pixel it was pressed at.
        float noticeUntil;     // Time the answer on the chart goes away.
        int plannedRevision;   // Chart revision once every change sent so far has arrived.
        float plannedUntil;    // Time to stop waiting for them and show the host's chart as it is.
        int sentPlot,sentPlotLease; // Last chart the host sent out.
        bool following=true;
        public void ReceivePlot(PlotPacket packet)
        {
            if(latest.DayClock<0 || latest.RecoveryClock.Active ||
                !packet.State.NewerThan(plot,latest.Epoch))return;
            var route=plot.Route;plot=packet.State;
            // Keep showing the player's own markers until the host has answered.
            if(Time.unscaledTime<plannedUntil && plot.Revision<plannedRevision)plot.Route=route;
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
            // Odd ticks keep the chart off the 25 Hz world send. A change goes out at once, so the crew sees it right away.
            if(tick%10!=1 && state.Revision==sentPlot && state.Lease==sentPlotLease)return;
            sentPlot=state.Revision;sentPlotLease=state.Lease;
            local.PlotRpc(new PlotPacket{State=state});
        }
        void Submit(Plot action,int index=0,V point=default)
        {
            if(!chartOpen||plot.Epoch!=latest.Epoch||plot.Lease==0)return;
            // Count changes still on their way, so quick clicks are not turned down. The wait isn't renewed by more
            // clicks: if the host turned one down, the count would stay wrong for as long as the player kept clicking.
            bool waiting=Time.unscaledTime<plannedUntil && plot.Revision<plannedRevision;
            int revision=waiting?plannedRevision:plot.Revision;
            plannedRevision=revision+1;
            if(!waiting)plannedUntil=Time.unscaledTime+.6f;
            local.PlotChangeRpc(new PlotChange{Action=action,Epoch=plot.Epoch,Revision=revision,
                Index=index,Lease=plot.Lease,Point=point,Number=action==Plot.Select?plot.At(index).Number:plot.Focus.Number});
            plot.Route.Change(action,index,point);
            refreshChart=0;
        }
        void ClearChart()
        {
            chart=null;plot=default;releaseButtons=chartOpen=chartWanted=reviewing=false;plannedUntil=0;movingNode=-1;chartEpoch=-1;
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
        // Changes the chart, or tells the player why it can't be changed.
        // action, index, point: as in Course.Change.
        void Ask(Plot action,int index=0,V point=default)
        {
            chart.Notice=Plotter.Why(action,plot,latest.Hull);
            noticeUntil=Time.unscaledTime+3;refreshChart=0;
            if(chart.Notice==null)Submit(action,index,point);
        }
        // Does what a button on the chart says, for the mouse and for its key.
        void UseTool(ChartTool tool)
        {
            bool look=reviewing||chart.Compare; // Nothing can be changed at the pier or under the list of grounds.
            refreshChart=0;
            switch(tool)
            {
                case ChartTool.Grounds:chart.Compare=!chart.Compare;break;
                case ChartTool.Boat:following=true;chart.Center=Fishery.Flat(latest.Hull.Origin);break;
                case ChartTool.Closer:ZoomChart(1.6f,Plotter.MidX,Plotter.MidY);break;
                case ChartTool.Wider:ZoomChart(.625f,Plotter.MidX,Plotter.MidY);break;
                case ChartTool.Close:chartWanted=false;break;
                case ChartTool.Home when !look:Ask(Plot.Home);break;
                case ChartTool.Undo when !look:Ask(Plot.Remove);break;
                case ChartTool.Clear when !look:Ask(Plot.Clear);break;
                case ChartTool.Mark when !look:Ask(Plot.Mark);break;
                case ChartTool.Meet when !look:Ask(Plot.Lead);break;
                case ChartTool.Next when !look && plot.NextFish()>=0:Submit(Plot.Select,plot.NextFish());break;
            }
        }
        // times: how much closer, below 1 for wider. x, y: chart pixel that stays where it is.
        void ZoomChart(float times,float x,float y)
        {
            V before=chart.World(x,y);
            chart.Zoom=Mathf.Clamp(chart.Zoom*times,.18f,9);
            chart.Center+=before-chart.World(x,y);following=false;refreshChart=0;
        }
        void PlotInput(Keyboard k,Mouse m)
        {
            InitChart();
            #if UNITY_EDITOR || DEVELOPMENT_BUILD
            if(net.IsHost && k.f12Key.wasPressedThisFrame)inspect=!inspect;
#endif
            if(k.gKey.wasPressedThisFrame)UseTool(ChartTool.Grounds);
            if(k.cKey.wasPressedThisFrame)UseTool(ChartTool.Boat);
            if(k.tabKey.wasPressedThisFrame)UseTool(ChartTool.Next);
            if(k.hKey.wasPressedThisFrame)UseTool(ChartTool.Home);
            if(k.iKey.wasPressedThisFrame)UseTool(ChartTool.Meet);
            if(k.fKey.wasPressedThisFrame)UseTool(ChartTool.Mark);
            if(k.xKey.wasPressedThisFrame)UseTool(ChartTool.Clear);
            if(k.backspaceKey.wasPressedThisFrame)UseTool(ChartTool.Undo);
            if(m==null)return;
            Vector2 mouse=m.position.ReadValue();
            float x=(mouse.x-Screen.width*.5f)/PlotScale+Plotter.W*.5f;
            float y=(Screen.height*.5f-mouse.y)/PlotScale+Plotter.H*.5f;
            var tool=Plotter.ToolAt(x,y);
            bool over=tool==ChartTool.None && Plotter.OnMap(x,y),fixedPlan=reviewing||chart.Compare;
            if(tool!=chart.Hover){chart.Hover=tool;refreshChart=0;}
            if(over && m.scroll.ReadValue().y!=0)ZoomChart(m.scroll.ReadValue().y>0?1.28f:.78125f,x,y);
            bool left=m.leftButton.wasPressedThisFrame,right=m.rightButton.wasPressedThisFrame;
            if(left && tool!=ChartTool.None)UseTool(tool);
            else if(over && (left || right) && movingNode==-1)
            {
                int marker=fixedPlan?-1:chart.Pick(plot.Route,x,y); // Marker under the mouse.
                int leg=fixedPlan || marker>=0 || right?-1:chart.PickLeg(plot.Route,latest.Hull.Origin,x,y); // Leg under it.
                if(right && marker>=0)Ask(Plot.Drop,marker);
                else if(marker>=0)movingNode=marker;
                else if(leg>=0 && Plotter.Why(Plot.Insert,plot,latest.Hull)==null){movingNode=-3;insertAt=leg;}
                else {movingNode=-2;dragged=right;grabbed=chart.World(x,y);chartPressedAt=mouse;}
                dragPoint=chart.World(x,y);dragCount=plot.Route.Count;dragArrived=plot.Route.Arrived;
            }
            // Reaching or removing a marker renumbers the rest. Drop the drag, so it can't change the wrong one.
            if(movingNode!=-2 && (plot.Route.Count!=dragCount || plot.Route.Arrived!=dragArrived))movingNode=-1;
            if(movingNode==-1)return;
            if(movingNode==-2)
            {
                // Press and move drags the chart. Press and let go sets a marker.
                dragged|=(mouse-chartPressedAt).sqrMagnitude>36;
                if(dragged && m.delta.ReadValue()!=Vector2.zero)
                {
                    chart.Center+=grabbed-chart.World(x,y);following=false;refreshChart=0;
                    chart.Center.X=Mathf.Clamp(chart.Center.X,-1600,1900);
                    chart.Center.Z=Mathf.Clamp(chart.Center.Z,-1800,1800);
                }
            }
            else dragPoint=chart.World(x,y);
            if(m.leftButton.isPressed || m.rightButton.isPressed)return;
            if(movingNode==-2){if(!dragged && !fixedPlan)Ask(Plot.Add,0,grabbed);}
            else if(over && !fixedPlan)Ask(movingNode==-3?Plot.Insert:Plot.Revise,movingNode==-3?insertAt:movingNode,dragPoint);
            movingNode=-1;refreshChart=0;
        }
        // N opens and closes the chart at the table. Esc and the button on the chart close it too.
        // Returns true when it used the key, so that Esc doesn't also open the menu.
        bool ChartKeys(Keyboard k,Sailor self)
        {
            if(menu || self.Id==0)return false;
            int holder=latest.Panel.Navigator-1; // Crew slot at the chart now, or -1.
            if(!HasChart(self) || holder>=0 && latest.At(holder).Id!=Me)chartWanted=false;
            else if(k.nKey.wasPressedThisFrame)chartWanted=!chartWanted;
            else if(chartWanted && k.escapeKey.wasPressedThisFrame){chartWanted=false;return true;}
            return false;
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
            HoldChart(chartWanted && Application.isFocused,self);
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
                if(movingNode==-3)p.Route.Insert(insertAt,dragPoint);
                if(Time.unscaledTime>noticeUntil)chart.Notice=null;
                string alert=reviewing?"PIER PREVIEW   /   ESC CLOSE":latest.Risk.Water.Alarm?"BILGE ALARM":
                    latest.Risk.Alert?"SQUALL. HOLD Q TO BRACE":null;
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
        string courseLine; // Line under the view while a route is set. Null for none.
        bool courseWarns;  // It is a warning.
        float courseAt;    // Time to work it out again. Checking the route for land is too slow for every frame.
        void PlanGuide()
        {
            var f=latest.Hull;var r=plot.Route;
            courseLine=null;courseWarns=false;
            if(r.Arrived!=0 && plot.Tick-r.Arrived<120)courseLine="Marker reached";
            else if(r.Count>0)
            {
                var offset=r.A-f.Origin; // From the boat to the next marker.
                float turn=Danger.Delta(Bearing(offset),f.Heading); // Degrees to turn. Below 0 is left.
                courseLine=$"Marker 1    {Fishery.Flat(offset).Length():F0} m    "+
                    (Mathf.Abs(turn)<4?"Straight ahead":$"{(turn<0?"Left":"Right")} {Mathf.Abs(turn):F0}°");
                if(!Leg(f.Origin,r.A)){courseLine+="    Land in the way";courseWarns=true;}
            }
            if(latest.DayClock<=0 || !r.Length(f.Origin,out float distance,true))return;
            float speed=Course.Cruise(f,latest.Panel.Red!=0,latest.Sea,latest.Fishing.Hold.Total+(board?.LoadCount??0));
            int spare=latest.DayClock/50-Mathf.CeilToInt(distance/speed)-15; // Seconds left after the route, the run home and docking.
            if(spare>120)return;
            courseWarns=true;
            courseLine=(courseLine==null?"":courseLine+"    ")+(spare<0?$"Home {-spare} s too late":$"Home with {spare} s to spare");
        }
        void Guidance(float width,float height)
        {
            if(plot.Epoch!=latest.Epoch || plot.Tick==0 || !latest.Fishing.Port.Moving)return;
            if(Time.unscaledTime>=courseAt){courseAt=Time.unscaledTime+.2f;PlanGuide();}
            if(courseLine!=null)
            {
                float span=Mathf.Min(540,width*.51f);
                Tile((width-span)*.5f,height-115,span,34,courseLine,courseWarns?honey:seaGlass,DeckIcon.None,16);
            }
            ChartPins();
        }
        // The chart's markers in the world. The next marker and the shared fish also point the way when they are out of view.
        void ChartPins()
        {
            var r=plot.Route;var boat=display.Hull.Origin;
            for(int i=0;i<r.Count;i++)
            {
                var at=r.At(i).U()+Vector3.up*3; // Above the swell.
                var seen=eyes.WorldToViewportPoint(at);
                if(i>0 && (seen.z<=0 || seen.x<0 || seen.x>1 || seen.y<0 || seen.y>1))continue;
                PinWorld(at,$"Marker {i+1} · {Inlet.Range(boat,r.At(i)):F0} m",seaGlass);
            }
            if(plot.MarkNumber>0)
                PinWorld(plot.Mark.U()+Vector3.up*1.4f,$"Fish {plot.MarkNumber} · {(plot.Tick-plot.MarkTick)/50}s ago",honey);
        }
    }
}
