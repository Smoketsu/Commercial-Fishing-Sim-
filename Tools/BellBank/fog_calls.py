"""Optional demonstration dialogue. Voices are generated offline for the film only."""
from pathlib import Path
import sys
# Playback second, character, spoken words, optional caption
lines=[
 (.8,'Mate','Outer Rib. Course zero four eight.','Outer Rib. Course 048°.'),
 (6.8,'Captain','One bell, off to starboard.'),
 (11.45,'Captain',"There they are. Both teeth."),
 (15.65,'Mate',"Fog rolling across the gap. Back her down to five."),
 (19.05,'Captain',"Lost the rocks. Give me a heading."),
 (22.14,'Mate',"Zero seven five. Twenty one metres under us.","075°. Twenty-one metres under us."),
 (26.25,'Captain','Holding zero seven five.','Holding 075°.'),
 (29.16,'Mate',"Breakers to port. Hold that line."),
 (34.16,'Mate','Two bells. At the bend, zero six five.','Two bells. At the bend, 065°.'),
 (38.24,'Mate',"Birds off the port bow. Come left to zero five zero.","Birds off the port bow. Come left to 050°."),
 (41.83,'Captain','Zero five zero. Slowing to three.','050°. Slowing to three.'),
 (45.55,'Mate',"I've got a return. Hold her steady."),
 (49.1,'Mate',"First fix."),
 (51.54,'Captain','Can you see which way they’re moving?'),
 (55.1,'Mate','Give me a second.'),
 (57.56,'Mate','Second fix. Marked it.'),
 (60.48,'Captain',"Keep them on the sounder. We'll line up another pass.")
]
if __name__=='__main__':
    import numpy as np
    from scipy.io import wavfile
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    v=PiperVoice.load(sys.argv[1])
    out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
    for i,(t,role,words,*_) in enumerate(lines):
        if (out/f'{i:02}.wav').exists():continue
        config=SynthesisConfig(speaker_id=43 if role=='Captain' else 0,length_scale=.98,noise_scale=.4,noise_w_scale=.42)
        chunks=[chunk.audio_float_array for chunk in v.synthesize(words,syn_config=config)]
        a=np.concatenate([np.append(y,np.zeros(1450)) for y in chunks])
        nonzero=np.where(abs(a)>.013)[0]
        a=a[max(0,nonzero[0]-800):nonzero[-1]+1800]
        print(i,round(len(a)/22050,2),'available',round((lines[i+1][0] if i+1<len(lines) else 65)-t,2),flush=True)
        wavfile.write(out/f'{i:02}.wav',22050,(a*31000).astype('int16'))
