"""Windows person detection (also runs on a Mac). person_mask.py <video> <out.raw> <startSeconds> <frames> <x0,y0,x1,y1> <width,height>
Uses the graphics card through DirectML when it can, otherwise the processor. Nothing is uploaded."""
import os,subprocess as sp,sys
import cv2,numpy as np,onnxruntime as ort
HOME=os.environ.get('BLURFIX_HOME',os.path.expanduser('~/.blurfix')); W,H=1920,1080
def main():
    video,out,start,want,box,size=sys.argv[1:7]; want=int(want); fw,fh=map(int,size.split(',')); b=list(map(int,box.split(',')))
    bx=[b[0]*W//fw,b[1]*H//fh,b[2]*W//fw,b[3]*H//fh]; bw,bh=bx[2]-bx[0],bx[3]-bx[1]
    model=os.path.join(HOME,'u2net_human_seg.onnx'); o=ort.SessionOptions(); o.log_severity_level=3; have=ort.get_available_providers()
    if 'DmlExecutionProvider' in have: o.enable_mem_pattern=False; o.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    use=[p for p in ('DmlExecutionProvider','CUDAExecutionProvider') if p in have]+['CPUExecutionProvider']
    try: net=ort.InferenceSession(model,o,providers=use)
    except Exception: net=ort.InferenceSession(model,ort.SessionOptions(),providers=['CPUExecutionProvider'])
    name=net.get_inputs()[0].name; mean,std=np.float32([.485,.456,.406]),np.float32([.229,.224,.225])
    def find(c):
        x=cv2.resize(c,(320,320),interpolation=cv2.INTER_AREA).astype(np.float32); x=(x/max(x.max(),1)-mean)/std
        p=net.run(None,{name:x.transpose(2,0,1)[None]})[0][0,0]; lo,hi=p.min(),p.max()
        return cv2.resize((p-lo)/max(hi-lo,1e-6),(c.shape[1],c.shape[0]))
    def tidy(g,p,r=6,e=1e-3):                                    # snap the outline to real edges
        q=lambda v:cv2.blur(v,(2*r+1,2*r+1)); mi,mp=q(g),q(p); a=(q(g*p)-mi*mp)/(q(g*g)-mi*mi+e); return np.clip(q(a)*g+q(mp-a*mi),0,1)
    d=sp.Popen(['ffmpeg','-v','error','-ss',start,'-i',video,'-map','0:v:0','-frames:v',str(want),'-vf',f'scale={W}:{H},format=rgb24','-fps_mode','passthrough','-f','rawvideo','-'],stdout=sp.PIPE)
    n=0; crop=None; buf=[]; FS=W*H*3
    with open(out,'wb') as f:
        def put(m): full=np.zeros((H,W),np.uint8); full[bx[1]:bx[3],bx[0]:bx[2]]=m; f.write(full.tobytes())
        while True:
            raw=d.stdout.read(FS)
            if len(raw)<FS: break
            c=np.frombuffer(raw,np.uint8).reshape(H,W,3)[bx[1]:bx[3],bx[0]:bx[2]]
            if crop is None or n%25==0:                           # look at the whole box, then follow the person
                m=find(c); crop=near(m,bw,bh)
            m=np.zeros((bh,bw),np.float32); x0,y0,x1,y1=crop; m[y0:y1,x0:x1]=find(c[y0:y1,x0:x1]); crop=near(m,bw,bh)
            buf.append((tidy(c[...,1].astype(np.float32)/255,m)*255+.5).astype(np.uint8)); n+=1
            if len(buf)==1: continue
            if len(buf)==2: put(buf[0]); continue
            put(np.maximum(np.minimum(buf[0],buf[1]),np.minimum(np.maximum(buf[0],buf[1]),buf[2]))); buf.pop(0)   # middle of 3 frames: no flicker
        if buf: put(buf[-1])
    d.wait(); print(n,W,H,net.get_providers()[0])
def near(m,w,h,pad=60):
    ys,xs=np.where(m>.5)
    if len(ys)<400: return 0,0,w,h
    return max(0,xs.min()-pad),max(0,ys.min()-pad),min(w,xs.max()+pad),min(h,ys.max()+pad)
main()
