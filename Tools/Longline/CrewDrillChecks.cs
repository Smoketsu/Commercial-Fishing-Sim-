using System;
using Minnow.Longline;

static class CrewDrillChecks
{
    public static void Run()
    {
        foreach (int interval in new[]{4,8,12})
        {
            var trial=new Trial(88,Drill.Seabed);
            var s=trial.Gear;
            s.Join(2);
            var scripts=new[]{null,new CrewDrill(),new CrewDrill()};
            var views=new[]{null,new Packet.View(),new Packet.View()};
            int reconnect=0, emptyFrames=0, ascents=0;
            int[] moves=new int[3];
            for(int tick=0;tick<6000;tick++)
            {
                if(tick==reconnect&&tick>0)
                {
                    s.Join(2);trial.ResetMove(2);views[2]=new Packet.View();
                }
                trial.Step();
                if(s.Stage==Stage.Haul)
                {
                    var h=s.Current;
                    if(h.Id==4||h.Id==5)
                    {
                        if(!HaulView.OnDeck(s,h))throw new Exception("camera followed an empty hook");
                        emptyFrames++;
                    }
                    if(h.Reserved&&s.Hull.Local(h.Branch.Eye).Y>= -1.75f)
                    {
                        var jaw=s.Hull.Local(HaulView.Jaw(s,h));
                        var lens=HaulView.Lens(new System.Numerics.Vector3(-2.4f,0,5));
                        if(jaw.X> -3.779f||lens.X> -3.949f)throw new Exception("hull clearance");
                        ascents|=1<<h.Id;
                    }
                }
                for(int id=1;id<=2;id++)
                {
                    if(!s.Crew[id].Online||tick%interval!=id-1)continue;
                    var view=views[id];
                    if(!view.Read(Packet.Write(trial,id)))throw new Exception("stale drill");
                    var script=scripts[id];var frame=view.State;var hand=frame.Crew[id];
                    var act=script.Read(frame,id);
                    if(script.Disconnect)
                    {
                        if(id!=2||s.Driver!=2||s.Load<=0)throw new Exception("wrong disconnect");
                        s.Leave(id);reconnect=tick+85;
                        continue;
                    }
                    trial.Move(id,frame.Epoch,hand.Lease,++moves[id],0,script.Forward,script.Yaw,32,false);
                    if(act!=Act.None)trial.Command(id,frame.Epoch,frame.Revision,hand.Lease,hand.Seq+1,act,0);
                }
                if(scripts[1].Complete&&scripts[2].Complete)break;
            }
            foreach(int id in new[]{1,2})
            {
                var a=scripts[id];
                if(!a.Complete||!a.Passed(s))
                    throw new Exception($"interval {interval} seat {id} {s.Stage} hook {s.Next+1} {s.Drive} {s.Load} hold {a.Hold} neutral {a.Neutral} brake {a.Brake} relief {a.Relief} leave {a.Left} rejoin {a.Rejoined} steady {a.Steady} iced {s.Count(Cargo.Iced)}");
            }
            if(emptyFrames==0||ascents!=((1<<2)|(1<<3)|(1<<6)))throw new Exception($"missing shot {ascents}");
            Console.WriteLine($"Crew drill snapshots every {interval} ticks, both seats agreed at {s.Tick}, 6 returned, 3 iced");
        }
    }
}
