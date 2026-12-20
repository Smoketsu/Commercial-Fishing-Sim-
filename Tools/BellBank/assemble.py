from pathlib import Path
import base64
top=Path(__file__).resolve().parents[2]
source=top/'Tools/BellBank'
data=top/'Docs/BellBank'
audio=top/'Assets/Minnow/Resources/BellBank'
def embed(path,mime):return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()
s=(source/'atlas.html').read_text()
for k,v in [('REGIONS',(source/'regions.js').read_text()),('DATA',(data/'BellBank.json').read_text()),('GULL',(data/'Gull.json').read_text()),('HARBOR',embed(data/'Harbors.png','image/png')),('VIEWS',embed(data/'Cameras.png','image/png')),('ONE',embed(audio/'Low.wav','audio/wav')),('TWO',embed(audio/'Pair.wav','audio/wav'))]:s=s.replace('@'+k+'@',v)
for tag,name in zip(['HC','HF','AC','AF'],['HelmClear','HelmFog','AftClear','AftFog']):
    s=s.replace('@'+tag+'@',embed(data/(name+'.jpg'),'image/jpeg'))
(top.parent/'Working-Waters.html').write_text(s)
