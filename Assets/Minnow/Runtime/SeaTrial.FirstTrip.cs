using UnityEngine;
using Box=Minnow.DeckLayout.Box;

namespace Minnow
{
    // Draws the first-trip guide: one card at sea and one line on the pier's desk. Core/FirstTrip.cs decides what it says.
    // Guide: Docs/Main-Menu.md.
    public sealed partial class SeaTrial
    {
        const string GuidePref="minnow.guide"; // Where the switch is kept on this computer.
        bool guideOn=true;      // The player wants the guide. Turns itself off after the first signed payroll.
        GUIStyle guideText;     // The advice: small, and wrapped over several lines. Made on first use.

        // The first contract's first day, or rod practice on Tin Minnow. Other gear and later days have help of their own.
        bool Guided=>guideOn && !Deck.Big && Rigged==RailKit.None && IceNow==null &&
            (board==null || board.Period==1 && board.Days.Count<2 && board.Stage!=TripStage.Paid);
        TripStep GuideStep=>FirstTrip.Step(board,latest.DayClock,latest.Fishing,latest.Hull);
        // Fish lying on the deck, not in anyone's hands.
        int LooseFish {get {int n=0;for(int i=0;i<6;i++)if(latest.Fishing.At(i).Phase==RodPhase.Loose)n++;return n;}}
        // What to do about a step. rod: the phase of the rod this player holds, or null.
        string GuideAdvice(TripStep step,RodPhase? rod)=>Keys.Say(FirstTrip.Advice(step,board!=null && board.Seat(Me)==board.Captain,
            latest.Pilot!=0,rod,latest.Fishing.Hold,latest.Ice!=0,LooseFish,board!=null && board.Tied,board==null?"":board.Label(board.Captain)));
        void SetGuide(bool on)
        {
            if(on==guideOn)return;
            guideOn=on;PlayerPrefs.SetInt(GuidePref,on?1:0);
            if(on)PlayerPrefs.DeleteKey(WheelPref); // Brings back the keys at the wheel as well.
            PlayerPrefs.Save();
        }

        // The card at sea, on the right under the voice readouts. w: screen width in readout units.
        void GuideCard(float w)
        {
            if(!Guided)return;
            var step=GuideStep;
            int rail=latest.Fishing.Owned(Me); // The rod this player holds, or below nought.
            string title=step==TripStep.Done?"That is the whole job":$"{(int)step+1} of {FirstTrip.Titles.Length}   {FirstTrip.Titles[(int)step]}";
            if(guideText==null)guideText=new GUIStyle(type){wordWrap=true,clipping=TextClipping.Overflow,alignment=TextAnchor.UpperLeft,fontSize=16};
            measure.text=GuideAdvice(step,rail>=0?latest.Fishing.At(rail).Phase:(RodPhase?)null);
            const float wide=316;              // Width of the card.
            float high=guideText.CalcHeight(measure,wide-28)+46;
            if(!layout.Place(w-wide-18,94,wide,high,out Box b))return;
            // The advice first: printing the title puts other words in measure.
            Outlined(new Rect(b.X+4,b.Y+36,wide-28,b.H-40),measure,guideText,paper);
            Print(new Rect(b.X+4,b.Y+6,b.W-8,28),title,19,Tone(honey,out _));
        }
        // The same step at the desk, above the books.
        void GuideDesk()
        {
            // Their first payroll is signed, so they know the job. An older company only hides the guide.
            if(guideOn && board.Period==1 && board.Days.Count<2 && board.Stage==TripStage.Paid)SetGuide(false);
            if(!Guided)return;
            var step=GuideStep;
            if(step==TripStep.Done)return;
            GUILayout.Label($"<size=16><b><color=#ffc457>FIRST TRIP     {(int)step+1} of {FirstTrip.Titles.Length}     {FirstTrip.Titles[(int)step]}</color></b></size>\n{GuideAdvice(step,null)}");
            GUILayout.Space(6);
        }
    }
}
