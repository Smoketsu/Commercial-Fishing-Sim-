"""Planning model only. Durations are inputs, not player observations."""
import csv
with open('longline-pace.csv','w') as file:
 w=csv.writer(file,lineterminator='\n')
 w.writerow(['seats','gesture','approach','prep_s','sea_elapsed_s','unassigned_crew_s','spare_s'])
 for seats in (2,3,4,5,6):
  for style,slot in [('hold',1.44),('discrete',2.4)]:
   for miss in (0,1):
    # Prepping overlaps a four-minute transit. Up to three separate bank workers.
    workers=min(3,seats-1)
    prep=4*slot*((3+workers-1)//workers)
    # One rail, one tray, one table. Tray cleared once collected by carrier.
    clock=[0.]*(seats-1);rail=tray=table=0.;work=0.
    for h in range(12,0,-1):
     def task(earliest,sec,choices):
      global work
      i=min(choices,key=lambda j:max(clock[j],earliest))
      clock[i]=max(clock[i],earliest)+sec;work+=sec
      return clock[i]
     rail=task(max(rail,tray),4.8+(12 if h==7 else 0)+(4 if h in (6,11) else 0),[0])
     if h in [2,3,6,8,10,11]:
      i=1 if seats>2 else 0
      tray=task(rail,1,[i])
      arrive=task(tray,3,[i])
      table=task(max(table,arrive),3,[2 if seats>3 else i])
      task(max(arrive,table-2),3,[i])
     if h not in (4,7,9):task(rail,slot,range(seats-1))
    haul=max(clock)
    elapsed=max(240,prep)+42+90+miss*34+haul+300+15
    w.writerow([seats,style,'miss' if miss else 'clean',round(prep,2),round(elapsed,2),round((seats-1)*haul-work,2),round(1260-elapsed,2)])
