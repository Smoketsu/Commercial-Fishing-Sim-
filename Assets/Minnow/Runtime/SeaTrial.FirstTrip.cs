using UnityEngine;

namespace Minnow
{
    // Draws the tips for the rods and the day: one line at sea and one on the pier's desk. Core/FirstTrip.cs decides what it says.
    // Guide: Docs/Main-Menu.md.
    public sealed partial class SeaTrial
    {
        const string GuidePref="minnow.guide"; // Where the switch is kept on this computer.
        bool guideOn=true;      // The player wants tips.
        const string TipPref="minnow.tips";    // Where tipMarks is kept on this computer.
        int tipMarks;           // How often this player finished each step, see FirstTrip.Mark.
        TripStep? tipStep;      // The step whose tip was up last, or null when none was.
        int tipEpoch;           // The trial tipStep belongs to.

        // Rods on Tin Minnow. Other gear has tips of its own.
        bool Guided=>guideOn && !Deck.Big && Rigged==RailKit.None && IceNow==null;
        TripStep GuideStep=>FirstTrip.Step(board,latest.DayClock,latest.Fishing,latest.Hull);
        // Fish lying on the deck, not in anyone's hands.
        int LooseFish {get {int n=0;for(int i=0;i<6;i++)if(latest.Fishing.At(i).Phase==RodPhase.Loose)n++;return n;}}
        void SetGuide(bool on)
        {
            if(on==guideOn)return;
            guideOn=on;PlayerPrefs.SetInt(GuidePref,on?1:0);
            if(on){PlayerPrefs.DeleteKey(WheelPref);PlayerPrefs.DeleteKey(TipPref);tipMarks=0;tipStep=null;} // Every tip and the wheel's keys start again.
            PlayerPrefs.Save();
        }

        // The step to give a tip for, or null when the player knows it. Counts the steps they finish.
        TripStep? NextTip()
        {
            if(!Guided){tipStep=null;return null;}
            var step=GuideStep;
            if(tipStep is TripStep last && tipEpoch==latest.Epoch)
            {
                int marks=FirstTrip.Mark(tipMarks,last,step);
                if(marks!=tipMarks){tipMarks=marks;PlayerPrefs.SetInt(TipPref,marks);}
            }
            tipStep=step;tipEpoch=latest.Epoch;
            return FirstTrip.Learned(tipMarks,step)<FirstTrip.Lessons?step:(TripStep?)null;
        }
        // The next step at sea, one line at the top right. w: screen width in readout units.
        void GuideCard(float w)
        {
            if(!(NextTip() is TripStep step))return;
            int rail=latest.Fishing.Owned(Me); // The rod this player holds, or below nought.
            string tip=FirstTrip.Tip(step,latest.Pilot==Me,latest.Pilot!=0,rail>=0?latest.Fishing.At(rail).Phase:(RodPhase?)null,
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
