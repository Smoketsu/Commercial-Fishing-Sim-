"""Finish the 960x540, 20 fps preview. Python, Pillow, scipy, numpy, ffmpeg."""
import json,os,sys,tempfile,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy import signal
from scipy.io import wavfile

root,source,target=map(Path,sys.argv[1:4])
shots=json.loads(source.read_text())['shots']
fonts=Path(os.environ.get("FONTS","/usr/share/fonts/truetype/artifacts"))

def font(name,backup,size):
    return ImageFont.truetype(str(fonts/name if (fonts/name).exists() else backup),size)
small=font("dm-mono/DMMono_400Regular.ttf","DejaVuSansMono.ttf",14)
big=font("barlow-condensed/BarlowCondensed_700Bold.ttf","DejaVuSans-Bold.ttf",33)
def clamp(x):
    return max(0,min(x,1))
def smooth(x):
    x=clamp(x)
    return x*x*(3-2*x)

# Keep the first six seconds explicitly editorial. Everything from the
# first sinking frame through the final fade follows the C# shot table.
labels=[
    (.25,3.12,"GULL INLET    /    TIN MINNOW","Squall approaching"),
    (3.52,5.79,"PORT SIDE    /    WORK DECK","Hull breached"),
    (6.56,9.72,"BILGE LIMIT EXCEEDED","Tin Minnow sinking"),
    (14.63,17.53,"LATER    /    HARBOR TUG 07","Refloated and rigged for tow"),
    (18.48,22.93,"GULL INLET    /    RECOVERY","Home under tow")]
black=Image.new('RGB',(960,540))
def grade(i):
    with Image.open(root/('%04d.png'%i)) as img:
        base=img.convert("RGB")
    assert base.size==black.size
    # Blend a tight and broad pass by local signal strength. Suppress
    # isolated bright samples while retaining railings and cables.
    tight=base.filter(ImageFilter.GaussianBlur(.88))
    soft=tight.filter(ImageFilter.GaussianBlur(1.53))
    rgb=np.asarray(tight,dtype='f')
    low=np.asarray(soft,dtype='f')
    contrast=np.mean(abs(rgb-low),axis=2,keepdims=True)
    mix=np.clip((contrast-8)/26,.25,1)
    rgb=low+mix*(rgb-low)+.065*np.clip(np.asarray(base,dtype="f")-rgb,-55,55)
    rgb=255*(np.clip(rgb/255,0,1)**.91)
    rgb=(rgb-86)*1.055+86
    if i<280: rgb=rgb*[.96,1,1.04]+[0,2,6]
    else: rgb=rgb*[1.06,1.03,.97]+[4,1,0]
    return Image.fromarray(np.clip(rgb,0,255).astype('uint8'))

def composite(i,base):
    t=i/20
    layer=Image.new('RGBA',base.size)
    draw=ImageDraw.Draw(layer)
    if i<270:
        rng=np.random.default_rng(562+i)
        for x,y,z in rng.uniform(size=(195 if i<68 or i>=120 else 98,3)):
            x*=960;y*=540
            draw.line((x,y,x-4-7*z,y+10+16*z),fill=(185,215,230,int((16+31*z)*clamp((13.5-t)*2))))
    for start,end,location,line in labels:
        if start<=t<=end:
            opacity=smooth(min(t-start,end-t)*5)
            x=int(39-10*(1-opacity))
            for j in range(175):
                a=int(171*(j/175)**1.15*opacity)
                draw.line((0,365+j,959,365+j),fill=(2,11,17,a))
            draw.rectangle((x,445,x+3,495),fill=(255,162,69,int(255*opacity)))
            draw.text((x+17,442),location,font=small,fill=(255,195,114,int(255*opacity)))
            draw.text((x+16,457),line,font=big,fill=(249,250,242,int(255*opacity)))
    base.paste(layer,mask=layer)
    fade=shots[i-120]['fade'] if i>=120 else max(smooth((t-5.74)/.26),1-smooth(t/.33))
    return Image.blend(base,black,fade) if fade else base

def sound(path):
    sr=48000
    t=np.arange(24*sr)/sr
    rng=np.random.default_rng(715)
    def env(a,b,c,d):
        return np.minimum(np.clip((t-a)/(b-a),0,1),np.clip((d-t)/(d-c),0,1))
    def noise(lo,hi):
        filt=signal.butter(3,[lo,hi],fs=sr,btype='band',output='sos')
        n=signal.sosfilt(filt,rng.normal(size=len(t)))
        return np.clip(n/n.std(),-3,3)
    def osc(f):
        return np.sin(2*np.pi*f*t)
    def strike(at,length):
        return (t>=at)*np.exp(-np.maximum(t-at,0)/length)
    wind=env(0,.7,10.4,13.36)*(.05+.018*osc(.47)+.007*osc(1.3))
    roll=env(0,.5,11.3,13.54)*(.047+.009*osc(.75))
    sea=env(13.95,15.12,22.9,23.95)
    spray=env(3.15,3.53,5.63,6.12)
    rush=env(6,8,11,13.4)
    engine=env(14,15,23.2,23.97)
    pull=np.clip((t-15.3)/3.4,0,1)
    pitch=np.cumsum((41+19*pull+.27*osc(1.5))/sr)*2*np.pi
    motor=(np.sin(pitch)+.69*np.sin(1.5*pitch)+.44*np.sin(3*pitch))*(.77+.23*np.sin(.25*pitch))
    mono=.092*engine*motor
    # Two short alerts, sheet-metal impact, pressure groans and a two-tone tug whistle.
    mono+=(.083*osc(328)+.052*osc(407))*(env(.64,.69,1.06,1.14)+env(1.32,1.38,1.73,1.8))
    mono+=strike(2.68,.35)*(.11*osc(61)+.076*osc(129)+.051*osc(273))
    for start,duration,f in [(5.24,.7,142),(6.76,1.38,96),(8.77,1,112),(10.1,1.43,84),(11.51,.93,73)]:
        bend=(t-start)*f*(1-.038*(t-start))
        mono+=.058*env(start,start+.17,start+duration*.6,start+duration)*(
            np.sin(2*np.pi*bend+.95*osc(7.2))+.48*np.sin(2*np.pi*bend*2.58))
    mono+=env(14.72,14.81,15.51,15.97)*(.13*osc(137)+.112*osc(183)+.057*osc(274)+.024*osc(366))
    mono+=strike(17.9,.26)*(.057*osc(76)+.025*osc(360))
    mix=[]
    for side in [-1,1]:
        x=mono+noise(58,440)*(wind+sea*.018)
        x+=noise(220,4100)*(.31*wind+sea*(.014+.012*pull)+rush*.032)
        x+=noise(35,114)*(roll+engine*.027+strike(2.69,.49)*.156+env(10.2,11.6,12.15,13.75)*.075)
        x+=noise(600,8500)*(.051*spray*(1-.28*side)+env(2.36,2.77,3.05,3.83)*.039+wind*.14)
        x+=noise(140,1400)*(.054*spray+.05*rush+.013*sea*osc(.56))
        mix.append(x)
    mix=np.tanh(np.array(mix).T*1.54)
    wavfile.write(path,sr,(mix*.93*32767).astype('int16'))

if len(sys.argv)>4:
    for index in map(int,sys.argv[4:]):
        composite(index,grade(index)).save(target.with_name('review-%04d.png'%index))
else:
    with tempfile.TemporaryDirectory() as folder:
        track=Path(folder)/"inlet.wav"
        sound(track)
        cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540',
             '-framerate','20','-i','-','-i',str(track),'-vf','hqdn3d=2.5:3:5:6',
             '-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',
             '-movflags','+faststart',str(target)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
            for index in range(480):
                enc.stdin.write(composite(index,grade(index)).tobytes())
            enc.stdin.close()
            if enc.wait(): raise RuntimeError("Encode failed")
