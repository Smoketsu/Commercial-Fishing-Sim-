from review import *
fb.clear()
im=Image.new("RGB",(W,H),"#f6f2df")
d=ImageDraw.Draw(im)
d.rectangle((0,0,W,79),fill=ink)
label(im,32,40,"GULL INLET    /    CATCH GUIDE",31,cream,True)
label(im,1240,42,"DISTANCE BETWEEN MARKS     10 cm",16,gold,True,"rm")
for j in range(12):
 x=25+40*j;d.line((x,92,x,696),"#d0cec1",1)
for i,(name,hint,hab,tip,call) in enumerate([
 ("Mackerel","Wavy bars, five finlets","Feeding edge   /   Rod or ring net","Follow the reversal and take up slack.","Watch for the flick."),
 ("Herring","Silver flank, one dorsal","Coastal ribbon   /   Ring net","Keep the scoop together in a matching tray.","Watch the open side."),
 ("Pollock","Three dorsals, pointed jaw","Deep edge   /   Rod when feeding high","Support the middle and reel between dives.","There is a second dive."),
 ("Cod","Barbel, pale fin edges","Rocky shelf   /   Bottom line","Support the head. Choose whole, cut or bait.","Feel those short knocks."),
 ("Halibut","Flat diamond, two eyes on top","Open bottom   /   Bottom line","Brake and secure both cradle straps. Never throw.","The lead is travelling.")]):
 y=144+120*i
 d.line((25,y+58,1250,y+58),"#a3ac9c",1)
 w=sizes[i]*400;fish(i,25+w/2,y,w,RX(.44 if i==4 else 0),0,0,-1)
 label(im,495,y-33,name,24,ink,True);label(im,685,y-32,hint,19,ink)
 label(im,495,y,hab,17,"#156255",True);label(im,917,y,call,17,"#744019",True)
 label(im,495,y+30,tip,18,ink)
read(im);im.save(art/"HandlingBoard.png")

from regional import guide
guide()
