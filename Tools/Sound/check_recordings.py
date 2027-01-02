"""Check the recorded sound bank without Unity or internet access."""
from pathlib import Path
import hashlib, json, re, wave
import numpy as np
base=Path(__file__).resolve().parents[2]/'Assets/Minnow'
res=base/'Resources'
manifest=json.loads(Path(__file__).with_name('recordings.json').read_text())
expected=manifest['cues']
sources=manifest['sources']
deck={p.stem for p in (res/'DeckAudio').glob('*.wav')}
extra={p.stem for p in (res/'FieldAudio').glob('*.wav')}
assert len(deck)==50 and len(extra)==39 and deck.isdisjoint(extra)
assert deck|extra==set(expected)
names=(base/'Runtime/FieldAudio.cs').read_text().split('Names={')[1].split('};')[0]
assert set(re.findall('"([A-Za-z0-9]+)"',names))==extra
assert {str(cut[0]) for v in expected.values() for cut in v['inputs']}==set(sources)
for source in sources.values():
    assert source['license'].endswith('creativecommons.org/publicdomain/zero/1.0/')
    assert source['url'].startswith('https://freesound.org/people/')
    assert len(source['hash'])==64 and source['by']
guids=set()
for name,v in expected.items():
    p=res/('DeckAudio' if name in deck else 'FieldAudio')/(name+'.wav')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],name
    meta=p.with_suffix('.wav.meta').read_text()
    guid=re.search('guid: ([0-9a-f]{32})',meta)[1]
    assert guid not in guids and 'compressionFormat: 0' in meta and 'preloadAudioData: 1' in meta
    guids.add(guid)
    with wave.open(str(p)) as w:
        assert (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())==(24000,1,2,v['samples']),name
        x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')/32768.
    assert .015<x.std()<.2 and max(abs(x))<.86 and abs(x.mean())<.005,name
    if v['loop']:assert abs(x[0]-x[-1])<.02,name
    else:assert x[0]==0 and x[-1]==0,name
assert expected['Block']['samples']==expected['Exhaust']['samples']==144000
assert expected['ReelDrag']['samples']<.35*24000
assert expected['Disco']['samples']==expected['Rave']['samples']==16*24000 # Dancers are judged against its beat.
assert expected['BladeOut']['samples']==expected['BladeBack']['samples']<.74*24000
assert not any('AudioClip.Create(' in p.read_text() for p in (base/'Runtime').glob('*.cs') if p.name!='SeaTrial.Voice.cs')
print('PASS',len(expected),'clips,',len(sources),'sources,',sum(v['loop'] for v in expected.values()),'loop joins')
