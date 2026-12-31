namespace Minnow.Longline
{
    // The hired deckhand's hands on the longline. LineCrew decides, from what a player would see, and every action goes through the kit's own rules.
    // The deckhand itself is Core/Deckhand.cs, which knows this only as ILine. Guide: Docs/Deckhand.md.
    public sealed class LineHand : Deckhand.ILine
    {
        public readonly DeckKit Kit;              // The kit of this trip.
        readonly int pause;                       // Ticks between two actions. A plain deckhand takes 12.
        LineCrew crew;                            // Works through one set. A new one for each.
        int epoch;                                // Set it began, or 0 when it has not begun one.
        // kit: as above. who: how skilled the deckhand is.
        public LineHand(DeckKit kit,Hire who=Hire.Deckhand){Kit=kit;pause=Deckhand.Terms(who).Pause*12/25;crew=new LineCrew{Pause=pause};}

        // One tick at the line. False once this set is stowed and a fresh line lies in the tubs. seq: input number. slot: its crew slot. hull: the boat.
        public bool Step(int seq,int slot,Watch w,Frame hull,ref Command cmd)
        {
            var s=Kit.Gear;int seat=slot+1;       // seat: its seat at the kit, 1 to 6.
            if(epoch==0)epoch=s.Epoch;
            if(s.Epoch!=epoch){epoch=0;crew=new LineCrew{Pause=pause};return false;}
            cmd=crew.Deckhand(seq,w.Crew[slot],s,seat,w.Cargo,w.IceOpen,Kit.Full,out var act,out int hook,out bool ice);
            if(ice)w.Act(slot,ActionKey.OpenIce,hull);
            if(act!=Act.None)Ask(s,seat,act,hook);
            return true;
        }
        // Lets go of the hauler and lays down any fish. True once it holds nothing of the line's.
        public bool Free(int slot,Watch w)
        {
            var s=Kit.Gear;int seat=slot+1;
            if(s.Driver==seat)Ask(s,seat,Act.Brake,0);
            if(s.Handler==seat || s.Carry(seat)!=null || s.Crew[seat].Portion)Ask(s,seat,Act.Drop,0);
            if(s.Crew[seat].Target!=0)Ask(s,seat,Act.Cancel,0);
            return s.Driver!=seat && s.Handler!=seat && s.Carry(seat)==null && s.Crew[seat].Target==0;
        }
        void Ask(Set s,int seat,Act act,int hook)=>Kit.Request(Deckhand.Id,s.Epoch,s.Revision,s.Crew[seat].Lease,s.Crew[seat].Seq+1,act,hook);
    }
}
