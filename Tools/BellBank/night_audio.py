"""Return watch. Fade the exposed sea down as the vessel enters protected water."""
from night_calls import lines
from fog_audio import finish

def mix_night(out,mix,load,add,sr):
    for t,key,gain,pan in [
        (.1,'FieldAudio/WaveStrike',.034,.54),(4.75,'FieldAudio/WaveStrike',.023,.64),
        (7.3,'DeckAudio/Shift',.018,.25),(13.35,'BellBank/Low',.056,-.48),
        (18.04,'DeckAudio/Shift',.024,.31),(20.12,'FieldAudio/InletHalyard',.011,.6),
        (27.88,'FieldAudio/TowDiesel',.012,.67),(31.99,'FieldAudio/InletHalyard',.019,.61),
        (35.2,'DeckAudio/Shift',.029,.4),(39.68,'FieldAudio/InletShutter',.014,-.58),
        (44.56,'DeckAudio/Fender',.028,.52),(46.76,'FieldAudio/Knock',.039,-.33),
        (47.42,'FieldAudio/Strain',.02,-.4),(49.6,'FieldAudio/Bell',.072,.27),
        (51.56,'FieldAudio/InletHalyard',.021,.64)]:
        add(t,load(key),gain,pan)
    for j,t in enumerate([.35,3.4,6.43,8.77,12.2,16.7,21.7,25.31,28.34,35.8,38.95,43.6,48.4,52.84]):
        add(t,load('DeckAudio/Slap'+str(j%3)),.023-.00135*j,-.53 if j%2 else .53)
    finish(out,mix,add,sr,lines,'Bell-Quay-Night',54)
