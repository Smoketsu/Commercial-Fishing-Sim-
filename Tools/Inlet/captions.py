base='''[Script Info]
ScriptType: v4.00+
PlayResX: 1152
PlayResY: 648
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Note,DM Sans,20,&H00FFFFFF,&H00FFFFFF,&H3A211509,&H4B211509,-1,0,0,0,100,100,0,0,3,5,0,1,36,30,32,1
Style: Label,DM Sans,15,&H00FFFFFF,&H00FFFFFF,&H4B211509,&H4B211509,-1,0,0,0,100,100,1,0,3,4,0,9,32,32,22,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:01:16.00,Label,,0,0,0,,GULL INLET    /    0.9.7    +    OFFLINE RENDER
'''
for a,b,title in [(0,3,'Berth   /   Original layout'),(3,6,'Same camera   /   Gull Inlet Fish Co-op'),(6,10,'Morning shift   /   At the scale'),(13,17,'Helm   /   Northbound'),(19,22,'Port   /   Needle Point Light'),(24,27,'Starboard   /   The Sisters'),(30,34,'Kettle Cove   /   Harbour seal'),(38,42,'Looking home   /   Net Loft Row'),(43,47,'Porpoises   /   Shared trip seed 8'),(54,60,'Staged rare sighting   /   Minke whale'),(60,65,'Helm   /   Homeward'),(70,76,'Last light   /   Gull Inlet')]:
 def fmt(t):return f'0:{t//60:02d}:{t%60:02d}.00'
 base+=f'Dialogue: 0,{fmt(a)},{fmt(b)},Note,,0,0,0,,{{\\fad(180,290)}}{title}\n'
open('titles.ass','w').write(base)
