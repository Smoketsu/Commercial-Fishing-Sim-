namespace Minnow
{
    public enum PortView : byte { Waiting, Sailing, Desk, Return }
    public static class PortSync
    {
        // Neither transport channel establishes a happens-before relationship
        // with the other. Present the desk only for a matching host revision.
        public static PortView Resolve(bool received,int day,int revision,bool returning,Company book)
        {
            if(!received) return PortView.Waiting;
            if(returning) return PortView.Return;
            if(day==0) return book==null ? PortView.Sailing:PortView.Waiting;
            // Every box that goes into the hold changes the books at sea, and the new report and snapshot arrive apart. The trip is still the same one.
            if(day>0 && book?.Stage==TripStage.Sailing) return PortView.Sailing;
            if(book==null || book.Revision!=revision) return PortView.Waiting;
            if(day==-2) return PortView.Desk;
            if(day==-1 && book.Stage!=TripStage.Sailing) return PortView.Desk;
            return PortView.Waiting;
        }
    }
}
