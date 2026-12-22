"""Blur fix + grade for locked-off 4K interview shots. The input file is never changed.
Work is done in 20-second parts; if it stops, run the same command again and it carries on."""
import argparse,shutil,json,os,subprocess as sp,sys,threading,time,hashlib
import cv2,numpy as np
from multiprocessing import Pool
HERE=os.path.dirname(os.path.abspath(__file__)); HOME=os.environ.get('BLURFIX_HOME',os.path.expanduser('~/.blurfix'))
box=lambda s:tuple(int(v) for v in ','.join(s).replace(' ',',').split(',') if v)   # also takes PowerShell's split-up lists
MAC=sys.platform=='darwin' and os.environ.get('BLURFIX_MASK')!='python'
G=lambda x,s:cv2.GaussianBlur(x,(0,0),s)

# ---------- picture maths ----------
def guided(I,r,e):
    b=lambda x:cv2.blur(x,(2*r+1,2*r+1)); m=b(I); v=b(I*I)-m*m; a=v/(v+e*e); return b(a)*I+b(m-a*m)
def clean(Y,c): return guided(guided(Y,3,c),2,c*.6)                  # removes compression blocks first
def psf(sig,mx,my):
    L=np.hypot(mx,my)*.5; r=int(3*sig+L/2)+2; yy,xx=np.mgrid[-r:r+1,-r:r+1].astype(np.float32); k=np.zeros_like(xx)
    for t in np.linspace(-.25,.25,max(2,int(L*4)+1)): k+=np.exp(-((xx-t*mx)**2+(yy-t*my)**2)/(2*sig*sig))
    return k/k.sum()
def recover(C,sig,it,gain,clar,lim,big,mv=None):
    D=C+.02; e=D.copy()
    if mv is None: f=lambda x:G(x,sig)
    else: k=psf(sig,*mv); f=lambda x:cv2.filter2D(x,-1,k,borderType=cv2.BORDER_REPLICATE)
    for _ in range(it): e*=f(D/np.maximum(f(e),1e-4))
    d=G(e-D,.6)*gain+clar*(C-G(C,big)); s=G(C,1.5); g=np.hypot(cv2.Sobel(s,5,1,0),cv2.Sobel(s,5,0,1))/8
    d*=G(np.clip((G(g,2.)-.0014)/.0055,0,1),2.)                       # only on real edges, not flat skin or walls
    d=lim*np.tanh(d/lim); return np.where(d>0,d*.71,d)               # limit stops outlines
def feather(b,W,H,fx,ft,fb):
    x0,y0,x1,y1=b; x=np.arange(W,dtype=np.float32); y=np.arange(H,dtype=np.float32); up=lambda v,a,f:np.clip((v-a)/f,0,1)
    zx=(up(x,x0,fx) if x0>0 else 1)*(up(-x,-x1,fx) if x1<W else 1)*np.ones(W,np.float32)
    zy=(up(y,y0,ft) if y0>0 else 1)*(up(-y,-y1,fb) if y1<H else 1)*np.ones(H,np.float32)
    return zy[:,None]*zx[None]

# ---------- one frame ----------
def start(c):
    global C,gf,bf,grain; cv2.setNumThreads(1); C=c; W,H=c['W'],c['H']
    gf=feather(c['guest'],W,H,160,1,1) if c['guest'] else None; bf=feather(c['soften'],W,H,250,250,34) if c['soften'] else None
    grain=G(np.random.default_rng(7).normal(0,1,(H+256,W+256)).astype(np.float32),.7); grain*=.0016/grain.std()
def frame(a):
    n,prev,cur,nxt,mk=a; W,H=C['W'],C['H']; Y=lambda b:np.frombuffer(b,np.uint8,W*H).reshape(H,W)
    y=Y(cur).copy(); u,v=np.frombuffer(cur,np.uint8,W*H//2,W*H).reshape(2,H//2,W//2).astype(np.float32)/255
    for cx,cy in C['dead']:
        q=y[max(0,cy-7):cy+8,max(0,cx-7):cx+8]; y[max(0,cy-2):cy+3,max(0,cx-2):cx+3]=int(np.median(q))
    y=y.astype(np.float32)/255; c=clean(y,.0018); out=c+recover(c,1.2,6,.9,.1,.04,4.)      # light pass on the whole frame
    if C['guest']:
        m=cv2.resize(G(mk,1.5),(W,H))*gf; ys,xs=np.where(m[::4,::4]>.5)
        if len(ys)>200:
            a0,a1,b0,b1=max(0,ys.min()*4-60),min(H,ys.max()*4+64),max(0,xs.min()*4-60),min(W,xs.max()*4+64); w=(slice(a0,a1),slice(b0,b1))
            mm=m[w]; k=C['strength']; q=clean(y[w].copy(),.0022); sig,it,cl=1.7+.6*k,int(13+7*k),.24+.12*k; d=recover(q,sig,it,1.1,cl,.06,4.5)
            hd=np.zeros_like(mm); t=60; hd[t:t+300]=1; hd*=mm                              # head = top of the person
            if (hd>.5).sum()>2000 and prev and nxt:
                h0=slice(0,min(t+330,a1-a0)); r=[Y(b)[w][h0].copy() for b in (prev,cur,nxt)]; F=cv2.DISOpticalFlow_create(1); s=hd[h0]>.5
                mv=.5*(np.median(F.calc(r[1],r[2],None)[s],0)-np.median(F.calc(r[1],r[0],None)[s],0)); sp_=float(np.hypot(*mv))
                if sp_>3:
                    hw=(G(hd,14.)*mm)[h0]*min(1,(sp_-3)/3); d[h0]=d[h0]*(1-hw)+recover(q[h0],1.5+.4*k,16,1.1,cl,.06,4.5,mv)*hw
            mt=G(np.clip((mm-.4)/.5,0,1),1.2); person=np.zeros((H,W),np.float32); person[w]=mt
        else: person=None
        if bf is not None:
            p=person if person is not None else np.zeros((H,W),np.float32); x0,y0,x1,y1=C['soften']; w2=(slice(y0//2*2,y1//2*2),slice(x0//2*2,x1//2*2))
            K=np.clip(1-cv2.dilate(p[w2],np.ones((9,9),np.uint8)),0,1)+1e-3; z=bf[w2]*(1-p[w2]); n_=lambda i,j,s:G(i*j,s)/G(j,s)   # person left out, so no glow
            out[w2]+=(n_(y[w2],K,3.2)-out[w2])*z; h2=(slice(w2[0].start//2,w2[0].stop//2),slice(w2[1].start//2,w2[1].stop//2)); K2,z2=(cv2.resize(i,(K.shape[1]//2,K.shape[0]//2),interpolation=3) for i in (K,z))
            for ch in (u,v): ch[h2]+=(n_(ch[h2],K2,1.8)-ch[h2])*z2
        if person is not None: out[w]=out[w]*(1-mt)+(q+d)*mt
    gy,gx=np.random.default_rng(n).integers(0,256,2); out=out+grain[gy:gy+H,gx:gx+W]
    return b''.join(np.clip(i*1020+.5,0,1023).astype('<u2').tobytes() for i in (out,u,v))

# ---------- files ----------
X264='-c:v libx264 -preset faster -tune grain -crf {} -maxrate 220M -bufsize 220M -profile:v high -pix_fmt yuv420p -threads 6'
PRO='-c:v prores_videotoolbox -profile:v hq' if MAC else '-c:v prores_ks -profile:v 3 -vendor apl0'; TAG='-color_primaries bt709 -color_trc bt709 -colorspace bt709'
def lut(p): return 'scale=in_color_matrix=bt709:in_range=tv,format=gbrp10le,'+('lut3d=lut.cube,' if p else '')+'scale=out_color_matrix=bt709:out_range=tv'
def part(a,c,pool,s,n,dst,tmp):
    pre=min(5,s); t0=max(0,(s-pre-.5)/c['fps']); mf=tmp+'.mask'
    seg=None if not c['guest'] else sp.Popen(([HOME+'/person_mask'] if MAC else [sys.executable,HERE+'/person_mask.py'])+[a.input,mf,f"{(s-pre+.1)/c['fps'] if MAC else t0:.5f}",str(n+pre+1)]+([] if MAC else [','.join(map(str,c['guest'])),f"{c['W']},{c['H']}"]),stdout=sp.PIPE,text=True)
    dec=sp.Popen(['ffmpeg','-v','error','-ss',f'{t0:.5f}','-i',a.input,'-map','0:v:0','-frames:v',str(n+pre+1),'-vf','hqdn3d=0.01:0.01:2:2','-fps_mode','passthrough','-f','rawvideo','-pix_fmt','yuv420p','-'],stdout=sp.PIPE)
    M=None
    if seg:
        q=(seg.communicate()[0] or '').split()
        if seg.returncode or len(q)<3 or q[0]=='0': sys.exit('Person detection failed. Run setup again.')
        k,mw,mh=map(int,q[:3])
        if s==c['s0'] and len(q)>3: print('Person detection is using the',{'Cpu':'processor (slower)'}.get(q[3][:3].title(),'graphics card'),flush=True)
        M=np.memmap(mf,np.uint8,'r').reshape(-1,mh,mw)
    enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p10le','-s',f"{c['W']}x{c['H']}",'-r',c['rate'],'-i','-','-vf',lut(a.lut)+(('' if not a.prores else ',format=p210le' if MAC else ',format=yuv422p10le') if a.prores else ',format=yuv420p')]+(PRO if a.prores else X264.format(a.crf)).split()+TAG.split()+[tmp],stdin=sp.PIPE,cwd=os.path.dirname(dst))
    sem=threading.Semaphore(2*a.workers); FS=c['W']*c['H']*3//2; rd=lambda:(lambda b:b if len(b)==FS else None)(dec.stdout.read(FS))
    def jobs():
        p,q=None,rd()
        for i in range(pre+n):
            if q is None: return
            x=rd()
            if i>=pre:
                sem.acquire(); mk=None if M is None else M[max(0,min(i,len(M)-1)-1):i+2].mean(0).astype(np.float32)/255; yield s+i-pre,p,q,x,mk
            p,q=q,x
    done=0
    for b in pool.imap(frame,jobs()): enc.stdin.write(b); sem.release(); done+=1
    enc.stdin.close(); rc=enc.wait(); dec.kill(); dec.wait()
    if M is not None: M._mmap.close(); os.remove(mf)     # Windows needs it closed first
    if rc: sys.exit('encode failed')
    os.replace(tmp,dst); return done
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('input'); p.add_argument('output')
    p.add_argument('--lut',help='.cube file made for this camera'); p.add_argument('--guest',nargs='+',help='x0,y0,x1,y1 box that holds the blurry person and nobody else')
    p.add_argument('--soften',nargs='+',help='x0,y0,x1,y1 box of background to soften behind them'); p.add_argument('--strength',type=float,default=1.,help='0 = gentle, 1 = strong')
    p.add_argument('--start',type=float,default=0); p.add_argument('--dur',type=float); p.add_argument('--dead',nargs='+',action='append',default=[],help='x,y of a stuck pixel'); p.add_argument('--prores',action='store_true'); p.add_argument('--crf',type=int,default=14)
    p.add_argument('--compare',action='store_true',help='also make a full-frame Before / After'); p.add_argument('--workers',type=int,default=min(7,max(2,(os.cpu_count() or 4)//2+1)))
    a=p.parse_args()
    a.guest,a.soften=(box(v) if v else None for v in (a.guest,a.soften)); a.dead=[box(v) for v in a.dead]
    if any(b and len(b)!=4 for b in (a.guest,a.soften)) or any(len(d)!=2 for d in a.dead): sys.exit('Boxes need 4 numbers: left,top,right,bottom')
    if os.name=='nt':
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)   # keep the PC awake while this runs
    a.input,a.output=map(os.path.abspath,(a.input,a.output)); a.strength=min(1,max(0,a.strength))
    if a.lut:
        a.lut=os.path.abspath(a.lut)
        if not os.path.isfile(a.lut): sys.exit('LUT not found: '+a.lut)
    if a.output==a.input: sys.exit('Output must be a new file')
    if a.prores!=a.output.lower().endswith('.mov'): sys.exit('Use .mov with --prores, .mp4 without')
    if a.soften and not a.guest: sys.exit('--soften needs --guest')
    i=json.loads(sp.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate,nb_frames,duration','-of','json',a.input],capture_output=True,text=True,check=True).stdout)['streams'][0]
    r=i['r_frame_rate']; fps=(lambda x,y:x/y)(*map(int,r.split('/'))); s0=round(a.start*fps); tot=int(i['nb_frames'])-s0; tot=min(tot,round(a.dur*fps)) if a.dur else tot
    c=dict(W=i['width'],H=i['height'],fps=fps,rate=r,guest=a.guest,soften=a.soften,strength=a.strength,dead=a.dead)
    key=hashlib.md5(json.dumps([a.input,os.path.getsize(a.input),a.lut,c,s0,tot,a.prores,a.crf]).encode()).hexdigest()[:8]
    ext='.mov' if a.prores else '.mp4'; W_=f'{a.output}.parts-{key}'; os.makedirs(W_,exist_ok=True); c['s0']=s0
    if a.lut: shutil.copyfile(a.lut,W_+'/lut.cube')
    step=round(20*fps); fs=[]; t=time.time(); made=0
    with Pool(a.workers,start,(c,)) as pool:
        for k,s in enumerate(range(s0,s0+tot,step)):
            n=min(step,s0+tot-s); f=f'{W_}/{k:05d}{ext}'; fs.append(f)
            if os.path.exists(f): continue
            g=part(a,c,pool,s,n,f,f'{W_}/tmp{ext}'); made+=g
            if g!=n: print(f'Warning: part {k} has {g} of {n} frames')
            el=time.time()-t; print(f'{s-s0+n}/{tot} frames, {made/el:.1f} per second, about {(tot-(s-s0+n))/(made/el)/60:.0f} min left',flush=True)
    open(W_+'/l.txt','w').write(''.join(f"file '{os.path.basename(f)}'\n" for f in fs))
    sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',W_+'/l.txt','-ss',str(s0/fps),'-t',str(tot/fps),'-i',a.input,'-map','0:v','-map','1:a?','-c:v','copy']+(['-c:a','pcm_s16le'] if a.prores else ['-c:a','aac','-b:a','256k'])+['-movflags','+faststart',a.output],check=True)
    got=int(sp.run(['ffprobe','-v','error','-count_packets','-select_streams','v:0','-show_entries','stream=nb_read_packets','-of','csv=p=0',a.output],capture_output=True,text=True).stdout.strip().strip(','))
    if got!=tot: sys.exit(f'CHECK: output has {got} frames, expected {tot}. Parts kept in {W_}')
    print(f'Done: {a.output} ({got} frames)')
    if a.compare:
        o=os.path.splitext(a.output)[0]+'_Before_After.mp4'; L="[{}:v]scale={}:-2,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p"
        sp.run(['ffmpeg','-v','error','-y','-ss',str(s0/fps),'-t',str(min(5,tot/fps)),'-i',a.input,'-t','5','-i',a.output,'-i',HERE+'/Before.png','-i',HERE+'/After.png','-filter_complex',
          f"[0:v]{lut(a.lut)},format=yuv420p,setsar=1[b];{L.format(2,c['W'])}[lb];{L.format(3,c['W'])}[la];[b][lb]overlay=0:0,format=yuv420p,setsar=1[x];[1:v]format=yuv420p,setsar=1[a];[a][la]overlay=0:0,format=yuv420p,setsar=1[y];[x][y]concat=n=2:v=1:a=0[o]",'-map','[o]']+X264.format(a.crf).split()+TAG.split()+['-movflags','+faststart',o],check=True,cwd=W_); print('Compare:',o)
    for f in fs+[W_+'/l.txt']+([W_+'/lut.cube'] if a.lut else []): os.remove(f)
    try: os.rmdir(W_)
    except OSError: pass
if __name__=='__main__': main()
