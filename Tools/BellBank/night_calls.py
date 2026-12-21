"""Recorded lines for the screening, independent of game voice and player controls."""
from pathlib import Path
import sys
lines=[
 (.63,'Mate','Six boxes latched. Four minutes till they close.'),
 (3.97,'Captain','Keep an eye on those rocks.'),
 (7.49,'Captain',"There's the light."),
 (9.55,'Mate',"Come left to two two zero. Keep the bell to port.","Come left to 220°. Keep the bell to port."),
 (15.97,'Captain','I see the red shed.'),
 (18.43,'Mate','Look for the bands on the stack.'),
 (21.44,'Captain','Got them. Slowing down.'),
 (24.54,'Mate','One minute. Get the lines ready.'),
 (28.44,'Mate','Come right. Two seven zero.','Come right. 270°.'),
 (31.08,'Captain','Four lights, dead ahead.'),
 (35.14,'Mate','Eighteen seconds.'),
 (38.65,'Captain','Easy. Bring her in.'),
 (42.38,'Mate',"We're inside the lamps."),
 (44.83,'Captain','Tie her up.'),
 (47.02,'Mate','Lines on! Ring the bell!'),
 (50.53,'Captain','Three seconds to spare.')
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
        print(i,round(len(a)/22050,2),'available',round((lines[i+1][0] if i+1<len(lines) else 54)-t,2),flush=True)
        wavfile.write(out/f'{i:02}.wav',22050,(a*31000).astype('int16'))
