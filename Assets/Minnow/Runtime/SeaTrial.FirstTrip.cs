using UnityEngine;

namespace Minnow
{
    // Draws the tips for the rods and the day: one line at sea and one on the pier's desk. Core/FirstTrip.cs decides what it says.
    // Guide: Docs/Main-Menu.md.
    public sealed partial class SeaTrial
    {
        const string GuidePref="minnow.guide"; // Where the switch is kept on this computer.
        bool guideOn=true;      // The player wants tips.
        const string TipPref="minnow.tips";    // Where the count of finished steps is kept on this computer.
        TripLessons lessons=new TripLessons(); // How often this player finished each step.

        // Rods on Tin Minnow. Other gear has tips of its own.
        bool Guided=>guideOn && !Deck.Big && Rigged==RailKit.None && IceNow==null;
        TripStep GuideStep=>FirstTrip.Step(board,latest.DayClock,latest.Fishing,latest.Hull);
        // Fish lying on the deck, not in anyone's hands.
        int LooseFish {get {int n=0;for(int i=0;i<6;i++)if(latest.Fishing.At(i).Phase==RodPhase.Loose)n++;return n;}}
        void SetGuide(bool on)
        {
            if(on==guideOn)return;
            guideOn=on;PlayerPrefs.SetInt(GuidePref,on?1:0);
            if(on){PlayerPrefs.DeleteKey(WheelPref);PlayerPrefs.DeleteKey(TipPref);lessons=new TripLessons();} // Every tip and the wheel's keys start again.
            PlayerPrefs.Save();
        }

        // Phase of the rod this player holds, or null.
        RodPhase? MyRod {get {int rail=latest.Fishing.Owned(Me);return rail>=0?latest.Fishing.At(rail).Phase:(RodPhase?)null;}}
        // The step to give a tip for, or null when the player knows it. Counts the steps they finish.
        TripStep? NextTip()
        {
            if(!Guided)return null;
            var step=GuideStep;
            if(lessons.See(step,latest.Epoch,board,latest.Fishing.Hold))PlayerPrefs.SetInt(TipPref,lessons.Marks);
            if(step==TripStep.Ice)step=FirstTrip.Own(step,latest.Pilot==Me,MyRod); // The crew's step is counted, this player's own is shown.
            return lessons.Known(step)?(TripStep?)null:step;
        }
        // The next step at sea, one line at the top right. w: screen width in readout units.
        void GuideCard(float w)
        {
            if(!(NextTip() is TripStep step))return;
            string tip=FirstTrip.Tip(step,latest.Pilot==Me,latest.Pilot!=0,MyRod,
                latest.Fishing.Hold,latest.Ice!=0,LooseFish,board!=null && board.Tied,latest.Fishing.Hold.Carrier==Me);
            if(tip!=null)Tile(w-334,96,316,32,tip,seaGlass,step==TripStep.Ice?DeckIcon.Ice:step==TripStep.Done?DeckIcon.Check:
                step==TripStep.Home || step==TripStep.Sell?DeckIcon.Home:DeckIcon.Fish,16);
        }
        // The same step at the desk, above the books.
        void GuideDesk()
        {
            if(!(NextTip() is TripStep step))return;
            string advice=FirstTrip.Advice(step,board.Seat(Me)==board.Captain,board.Label(board.Captain));
            if(advice==null)return;
            GUILayout.Label($"<size=16><b><color=#ffc457>NEXT     {FirstTrip.Titles[(int)step]}</color></b></size>\n{advice}");
            GUILayout.Space(6);
        }
    }
}
