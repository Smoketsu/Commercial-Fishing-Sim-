from render import *
start=int(sys.argv[1]);stop=int(sys.argv[2])
pipe=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-framerate','24','-i','-','-vf','vflip','-c:v','libx264','-threads','2','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',f'p{start}.mp4'],stdin=subprocess.PIPE)
t0=time.time()
for j in range(24*start,24*stop):
 pipe.stdin.write(frame(j))
 if j%120==0:print(j,time.time()-t0,flush=True)
pipe.stdin.close()
assert pipe.wait()==0
