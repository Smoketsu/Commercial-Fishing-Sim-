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
        // Closing keeps the seat until the host has answered every change, so none is lost. PlotQueue.Patience limits the wait.
        bool menuNext;         // The player asked for the menu. It opens once the chart has closed.
        bool KeepChart=>chartWanted || chartOpen && orders.Waiting;
        bool dragged;          // The mouse moved since it was pressed on the chart, so it isn't a click.
        int insertAt;          // Leg being bent, while movingNode is -3. -2: pressed on open water. -4: drawing a path. 0 and up: a marker.
        int dragCount,dragArrived; // Number of markers, and when the host last saw one reached, as the drag began.
        V grabbed;             // World point under the mouse when it was pressed.
        Vector2 chartPressedAt;// Screen pixel it was pressed at.
        float noticeUntil;     // Time the answer on the chart goes away.
        readonly PlotQueue orders=new PlotQueue(); // This player's changes the host has not answered yet.
        PlotState Seen=>orders.Show(plot); // The chart with those changes on it.
        V grabOffset;          // From the mouse to the middle of the marker it took hold of.
        bool markShown;        // The shared fish is fresh and no land hides it.
        int sentPlot,sentPlotLease; // Last chart the host sent out.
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
            // Odd ticks keep the chart off the 25 Hz world send. A change goes out at once, so the crew sees it right away.
            if(tick%10!=1 && state.Revision==sentPlot && state.Lease==sentPlotLease)return;
            sentPlot=state.Revision;sentPlotLease=state.Lease;
            local.PlotRpc(new PlotPacket{State=state});
        }
        void Submit(Plot action,int index=0,V point=default)
        {
            if(!chartOpen||plot.Epoch!=latest.Epoch||plot.Lease==0)return;
            orders.Add(new ChartOrder{Action=action,Index=index,Point=point,
                Number=action==Plot.Select?plot.At(index).Number:Seen.Focus.Number},plot);
            if(action==Plot.Lead)movingNode=-1; // It makes a new route. A drag still held is about the old one.
            SendOrders();
            refreshChart=0;
        }
        // Sends the next change once the host has answered the last one.
        void SendOrders()
        {
            bool send=orders.Next(plot,Time.unscaledTime,out var o); // o: the change to send now.
            // The chart goes back to the host's own. A drag on a marker that was only expected must not move another one.
            if(orders.GaveUp && movingNode!=-2)movingNode=-1;
            if(send)
                local.PlotChangeRpc(new PlotChange{Action=o.Action,Epoch=plot.Epoch,Revision=plot.Revision,
                    Index=o.Index,Lease=plot.Lease,Point=o.Point,Number=o.Number});
        }
        void ClearChart()
        {
            chart=null;plot=default;releaseButtons=chartOpen=chartWanted=menuNext=reviewing=false;orders.Clear();movingNode=-1;chartEpoch=-1;
            if(deskScreen)Destroy(deskScreen.gameObject);
            if(chartGlass)Destroy(chartGlass);
            if(screen)Destroy(screen);
        }
        void InitChart()
        {
            if(chart!=null && chartEpoch==latest.Epoch)return;
            chart=new Plotter(view.lettering.bytes);
            chart.Goal=board!=null && board.Contract.Region==Region.Now.Id?JobChart.Pick(board.Contract):null;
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
            chart.Notice=Plotter.Why(action,Seen,latest.Hull);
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
                case ChartTool.Path when !look && CanDraw:
                    if(sim.Path!=null)sim.DropPath(PathEnd.Stopped);
                    else {chart.Drawing=!chart.Drawing;chart.Notice=null;}
                    chart.Pen.Clear();movingNode=-1;break;
                case ChartTool.Speed when !look && CanDraw:
                    chart.Quick=!chart.Quick;if(sim.Path!=null)sim.Path.Fast=chart.Quick;break;
                case ChartTool.Next when !look && Seen.NextFish()>=0:Submit(Plot.Select,Seen.NextFish());break;
            }
        }
        // Help for a player sailing alone: draw a path and the boat steers along it. The host is then the only player,
        // so this window runs the boat and needs no network messages.
        bool CanDraw=>net.IsServer && sim.Solo;
        // Draws while the left button is down, and sets off when it is let go. over: the mouse is on the map. x, y: chart pixel.
        void DrawPath(Mouse m,bool over,float x,float y)
        {
            if(m.rightButton.wasPressedThisFrame){chart.Drawing=false;chart.Pen.Clear();movingNode=-1;refreshChart=0;return;}
            if(m.leftButton.wasPressedThisFrame && over){movingNode=-4;chart.Pen.Clear();}
            if(movingNode!=-4)return;
            if(m.leftButton.isPressed)
            {
                if(over)chart.Pen.Move(chart.World(x,y),latest.Hull.Origin,Mathf.Max(Autopilot.Gap,3/chart.Zoom),sim.Bottom);
                refreshChart=Mathf.Min(refreshChart,Time.unscaledTime+.04f);
                return;
            }
            movingNode=-1;refreshChart=0;
            chart.Notice=board!=null && board.Tied?"CAST OFF FIRST":sim.TakePath(Me,chart.Pen.Points,chart.Quick,vessel.Pose);noticeUntil=Time.unscaledTime+5;
            chart.Pen.Clear();
            if(chart.Notice==null)chart.Drawing=false; // Under way. Otherwise the player can try again at once.
        }
        // times: how much closer, below 1 for wider. x, y: chart pixel that stays where it is.
        void ZoomChart(float times,float x,float y)
        {
            V before=chart.World(x,y);
            chart.Zoom=Mathf.Clamp(chart.Zoom*times,.18f,9);
            chart.Center+=before-chart.World(x,y);following=false;refreshChart=0;ClampChart();
        }
        void ClampChart() // Keeps the middle of the chart near the water.
        {
            chart.Center.X=Mathf.Clamp(chart.Center.X,-1600,1900);
            chart.Center.Z=Mathf.Clamp(chart.Center.Z,-1800,1800);
        }
        void PlotInput(Keyboard k,Mouse m)
        {
            InitChart();
            #if UNITY_EDITOR || DEVELOPMENT_BUILD
            if(net.IsHost && k.f12Key.wasPressedThisFrame)inspect=!inspect;
#endif
            if(k.pKey.wasPressedThisFrame)UseTool(ChartTool.Path);
            if(k.rKey.wasPressedThisFrame)UseTool(ChartTool.Speed);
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
            var tool=Plotter.ToolAt(x,y,!reviewing && CanDraw);
            bool over=tool==ChartTool.None && Plotter.OnMap(x,y),fixedPlan=reviewing||chart.Compare;
            if(tool!=chart.Hover){chart.Hover=tool;refreshChart=0;}
            if(over && m.scroll.ReadValue().y!=0)ZoomChart(m.scroll.ReadValue().y>0?1.28f:.78125f,x,y);
            bool left=m.leftButton.wasPressedThisFrame,right=m.rightButton.wasPressedThisFrame;
            var route=Seen.Route; // Markers as the player sees them.
            if(left && tool!=ChartTool.None)UseTool(tool);
            else if(chart.Drawing){if(CanDraw && !fixedPlan)DrawPath(m,over,x,y);else {chart.Drawing=false;movingNode=-1;}return;}
            else if(over && (left || right) && movingNode==-1)
            {
                int marker=fixedPlan?-1:chart.Pick(route,x,y); // Marker under the mouse.
                int leg=fixedPlan || marker>=0 || right?-1:chart.PickLeg(route,latest.Hull.Origin,x,y); // Leg under it.
                if(right && marker>=0)Ask(Plot.Drop,marker);
                else if(marker>=0){movingNode=marker;dragged=false;}
                else if(leg>=0 && route.Count>=5)Ask(Plot.Insert,leg); // Full. This only shows why.
                else if(leg>=0){movingNode=-3;insertAt=leg;dragged=false;}
                else {movingNode=-2;dragged=right;}
                grabbed=chart.World(x,y);chartPressedAt=mouse;grabOffset=marker>=0?route.At(marker)-grabbed:V.Zero;
                dragCount=route.Count;dragArrived=plot.Route.Arrived;
            }
            // Reaching or removing a marker renumbers the rest. Drop the drag, so it can't change the wrong one.
            // Ask the host's own chart: a change still waiting here sets Arrived back to 0 and would hide it.
            bool reached=plot.Route.Arrived!=dragArrived && plot.Route.Arrived!=0;
            if(movingNode>-4 && movingNode!=-2 && (route.Count!=dragCount || reached))movingNode=-1;
            if(movingNode==-1)return;
            dragged|=(mouse-chartPressedAt).sqrMagnitude>36; // More than 6 pixels. Less is a click.
            if(movingNode==-2)
            {
                // Press and move drags the chart. Press and let go sets a marker.
                if(dragged && m.delta.ReadValue()!=Vector2.zero)
                {
                    chart.Center+=grabbed-chart.World(x,y);following=false;refreshChart=0;ClampChart();
                }
            }
            else dragPoint=chart.World(x,y)+grabOffset;
            if(m.leftButton.isPressed || m.rightButton.isPressed)return;
            if(movingNode==-2){if(!dragged && !fixedPlan)Ask(Plot.Add,0,grabbed);}
            else if(over && dragged && !fixedPlan)Ask(movingNode==-3?Plot.Insert:Plot.Revise,movingNode==-3?insertAt:movingNode,dragPoint);
            movingNode=-1;refreshChart=0;
        }
        // N opens and closes the chart at the table. E does too, see PromptLine.OnUse. Esc and the button on the chart close it too.
        // Returns true when it used the key, so that Esc doesn't also open the menu, or E work the table behind the chart.
        bool ChartKeys(Keyboard k,Sailor self)
        {
            if(menu || self.Id==0)return false;
            int holder=latest.Panel.Navigator-1; // Crew slot at the chart now, or -1.
            if(!HasChart(self) || holder>=0 && latest.At(holder).Id!=Me)chartWanted=false;
            else if(k.nKey.wasPressedThisFrame){chartWanted=!chartWanted;menuNext=false;}
            else if(chartWanted && (k.escapeKey.wasPressedThisFrame || k.eKey.wasPressedThisFrame)){chartWanted=false;return true;}
            return false;
        }
        void HoldChart(bool held,Sailor self)
        {
            bool active=held && HasChart(self) &&
                latest.Panel.Navigator>0 && latest.At(latest.Panel.Navigator-1).Id==Me;
            if(active!=chartOpen)
            {
                chartOpen=active;orders.Clear();movingNode=-1;if(chart!=null){chart.Drawing=false;chart.Pen.Clear();}
                wheel=false;CancelPass();EndGrip();jump=false;saleHeld=0;
                refreshChart=0;
                if(active){releaseButtons=false;Unlock();}
                else {Lock();releaseButtons=true;}
            }
        }
        bool CheckChart(Keyboard k,Mouse m,Sailor self)
        {
            HoldChart(KeepChart && Application.isFocused,self);
            if(!chartOpen)
            {
                if(releaseButtons && m!=null && (m.leftButton.isPressed||m.rightButton.isPressed))return true;
                releaseButtons=false;
                return false;
            }
            SendOrders();
            if(!chartWanted){movingNode=-1;return true;} // Closing. Only the changes already made still go out.
            if(!OrderInput(m,self))PlotInput(k,m);
            return true;
        }
        MeshRenderer deskScreen;
        Mesh chartGlass;
        // Raised just above the plotting rule on the port chart table. Reuse the
        // baked HDRP display material, with an independent property block and UVs.
        void ShowTable(Sailor self)
        {
            if(Deck.Boat==Boat.Northbound)ShowBridgeChart(self);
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
        MaterialPropertyBlock bridgePicture; // Puts the live chart on the Northbound's bridge screens.
        // The live chart on the Northbound's bridge, for whoever stands there at sea. Everybody else sees the standby picture of
        // BridgeGlow behind the glass, or a dark screen in an older scene.
        void ShowBridgeChart(Sailor self)
        {
            var screens=view.BridgeCharts;
            if(screens==null)return;
            bool show=latest.Fishing.Port.Moving && !latest.RecoveryClock.Active && latest.DayClock>=0 &&
                self.Local && self.Pos.Y>NorthboundHull.Bridge-.5f && !exterior;
            foreach(var glass in screens)glass.enabled=show;
            if(!show)return;
            InitChart();
            bridgePicture??=new MaterialPropertyBlock();
            bridgePicture.SetTexture("_BaseColorMap",screen);bridgePicture.SetTexture("_EmissiveColorMap",screen); // Every frame, because every trip makes a new screen.
            foreach(var glass in screens)glass.SetPropertyBlock(bridgePicture);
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
                var p=plot.Epoch==latest.Epoch&&!reviewing?Seen:default;
                if(p.Cone==0){p.Cone=64;p.Reach=120;}
                if(dragged && movingNode>=0 && movingNode<p.Route.Count)p.Route.Put(movingNode,dragPoint);
                if(dragged && movingNode==-3)p.Route.Insert(insertAt,dragPoint);
                if(Time.unscaledTime>noticeUntil)chart.Notice=null;
                string alert=reviewing?"PIER PREVIEW   /   ESC CLOSE":latest.Risk.Water.Alarm?"BILGE ALARM":
                    latest.Risk.Alert?"SQUALL. HOLD Q TO BRACE":null;
                for(int i=0;i<6;i++)if(latest.At(i).Id!=0 && Danger.Wet(latest.At(i).Mode))alert="CREW OVERBOARD";
                chart.Beds=Deck.Boat!=Boat.BlueHeron?0:reviewing || Plant==null?-1:Plant.Trawl.Beds; // At the pier every bed of the day to come.
                chart.Birds=reviewing?default:BirdsNow;chart.BirdTick=latest.Tick;
                chart.Solo=!reviewing && CanDraw;chart.Track=chart.Solo?sim.Path:null;
                var here=Region.Now.Id; // The boat's own region, put back after drawing.
                UnityEngine.Profiling.Profiler.BeginSample("Draw chart"); // Name in Unity's profiler. Release builds leave it out.
                try
                {
                    if(reviewing)Region.Use(board.Contract.Region); // At the pier, borrow the contract's water for its chart.
                    chart.Draw(pose,p,reviewing?1260:latest.DayClock<=0?-1:(latest.DayClock+49)/50,
                        latest.Panel.Red!=0,latest.Sea,latest.Fishing.Hold.Total+(board?.LoadCount??0),alert);
                }
                finally{Region.Use(here);UnityEngine.Profiling.Profiler.EndSample();}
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
            markShown=plot.MarkNumber>0 && plot.Tick-plot.MarkTick<=6000 && Leg(f.Origin,plot.Mark);
            bool ahead=r.Count==0 || Leg(Harbor.Start(f.Origin),r.A); // No land before the next marker.
            if(r.Arrived!=0 && plot.Tick-r.Arrived<120)courseLine="Marker reached";
            else if(r.Count>0)
            {
                var offset=r.A-f.Origin; // From the boat to the next marker.
                float turn=Danger.Delta(Bearing(offset),f.Heading); // Degrees to turn. Below 0 is left.
                courseLine=$"Marker 1    {Fishery.Flat(offset).Length():F0} m    "+
                    (Mathf.Abs(turn)<4?"Straight ahead":$"{(turn<0?"Left":"Right")} {Mathf.Abs(turn):F0}°");
            }
            if(!ahead){courseLine+="    Land in the way";courseWarns=true;return;}
            if(!r.Length(f.Origin,out _,false)){courseLine+="    Land after a later marker";courseWarns=true;return;}
            if(latest.DayClock<=0 || r.Count==0 && Harbor.Inside(f))return; // Practice, or already home.
            if(!r.Length(f.Origin,out float distance,true))
            {courseLine=(courseLine==null?"":courseLine+"    ")+"Land on the way home";courseWarns=true;return;}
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
                // At the top, under any notices. Lower down it hid the bilge gauge on the wheelhouse panel.
                float span=Mathf.Min(Mathf.Min(540,width*.51f),TextWidth(courseLine,16)+56); // The words, their icon and the space around them.
                Tile((width-span)*.5f,16,span,34,courseLine,courseWarns?honey:seaGlass,DeckIcon.None,16);
            }
            ChartPins();
        }
        // Whether a world point is on this player's screen.
        bool InView(Vector3 at)
        {
            var seen=eyes.WorldToViewportPoint(at);
            return seen.z>0 && seen.x>=0 && seen.x<=1 && seen.y>=0 && seen.y<=1;
        }
        // The chart's markers in the world. The next marker and the shared fish also point the way when they are out of view.
        void ChartPins()
        {
            var r=plot.Route;var boat=display.Hull.Origin;
            for(int i=0;i<r.Count;i++)
            {
                var at=r.At(i).U()+Vector3.up*3; // Above the swell.
                if(i>0 && !InView(at))continue;
                PinWorld(at,$"Marker {i+1} · {Inlet.Range(boat,r.At(i)):F0} m",seaGlass);
            }
            if(markShown && plot.MarkNumber>0)
                PinWorld(plot.Mark.U()+Vector3.up*1.4f,$"Fish {plot.MarkNumber} · {(plot.Tick-plot.MarkTick)/50}s ago",honey);
        }
    }
}
