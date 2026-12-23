using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        bool captions,reducedFlashes;
        float hudScale,contrast;
        Vector2 optionsScroll;
        const string Pref="minnow.deck.";
        void ReadDeckOptions()
        {
            hudScale=Mathf.Clamp(PlayerPrefs.GetFloat(Pref+"scale",1),.9f,1.24f);
            contrast=Mathf.Clamp(PlayerPrefs.GetFloat(Pref+"contrast",.85f),.72f,1);
            captions=PlayerPrefs.GetInt(Pref+"cc",1)!=0;
            reducedFlashes=PlayerPrefs.GetInt(Pref+"steady",0)!=0;
            for(int i=0;i<levels.Length;i++)levels[i]=Mathf.Clamp01(PlayerPrefs.GetFloat(Pref+i,i==0?.86f:1));
        }
        void SaveDeckOptions()
        {
            PlayerPrefs.SetFloat(Pref+"scale",hudScale);
            PlayerPrefs.SetFloat(Pref+"contrast",contrast);
            PlayerPrefs.SetInt(Pref+"cc",captions?1:0);
            PlayerPrefs.SetInt(Pref+"steady",reducedFlashes?1:0);
            for(int i=0;i<levels.Length;i++)PlayerPrefs.SetFloat(Pref+i,levels[i]);
        }
        void DeckOptions()
        {
            optionsScroll=GUILayout.BeginScrollView(optionsScroll);
            MenuLook.Title("Screen");
            hudScale=MenuLook.Slide("Text size",hudScale,.9f,1.24f,Mathf.RoundToInt(hudScale*100)+"%");
            contrast=MenuLook.Slide("Text outline",contrast,.72f,1);
            captions=MenuLook.Switch(captions,"Captions for sounds");
            reducedFlashes=MenuLook.Switch(reducedFlashes,"Fewer flashes");
            MenuLook.Title("Sound");
            for(int i=0;i<levels.Length;i++)levels[i]=MenuLook.Slide(channels[i],levels[i],0,1);
            if(MenuLook.Board("TEST BELL"))Chime();
            if(local!=null && MenuLook.Board("TEST LATCH")) // Heard from the boat, so only on a trip.
                Spot("Latch",latest.Hull.Local(eyes.transform.position.N()),.63f);
            if(MenuLook.Board("RESET SCREEN AND SOUND"))
            {
                for(int i=0;i<levels.Length;i++)levels[i]=i==0?.86f:1;
                hudScale=1;contrast=.85f;captions=true;reducedFlashes=false;
            }
            GUILayout.EndScrollView();
        }
    }
}
