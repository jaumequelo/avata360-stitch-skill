"""Stitches the two lenses of a DJI Avata 360 .OSV file and renders gyro-stabilised flat views.
Une las dos lentes de un .OSV del DJI Avata 360 y saca planos estabilizados con el giroscopio.

  python osv360.py info      VIDEO.OSV                               read lens calibration and gyro   (= datos)
  python osv360.py calibrate VIDEO.OSV                               align both lenses, per video     (= calibrar)
  python osv360.py still     VIDEO.OSV FRAME AZ EL FOV out.jpg       one frame                        (= foto)
  python osv360.py check     VIDEO.OSV FRAME AZ EL FOV               stitching error in pixels        (= prueba)
  python osv360.py flight    plan.json out.mp4                       camera move, see README          (= vuelo)

Environment (optional): FF, FP = ffmpeg / ffprobe path; OSV_CACHE = cache folder; OSV_HW = cuda | cpu"""
import sys,os,re,json,math,glob,shutil,struct,subprocess,bisect,tempfile
from pb import parse
AQ=os.path.dirname(os.path.abspath(__file__)); K=9; FPS=30000/1001
def busca(v,n):
    if os.environ.get(v): return os.environ[v]
    r=glob.glob(os.path.join(os.environ.get('LOCALAPPDATA',''),'Microsoft/WinGet/Packages/Gyan.FFmpeg*/**/bin',n+'.exe'),recursive=True)
    return shutil.which(n) or (r[0] if r else sys.exit(f'{n} not found: install FFmpeg or set {v}'))
FF,FP=busca('FF','ffmpeg'),busca('FP','ffprobe')
CACHE=os.environ.get('OSV_CACHE') or os.path.join(tempfile.gettempdir(),'osv360'); os.makedirs(CACHE,exist_ok=True)
# --- calibracion medida entre lentes (28-12-2026, residuo ~0.03 grados entre 91 y 97) ---
OFF,RO=8.0,20.0                 # ms: desfase giroscopio-imagen y barrido del sensor
OM=(-0.12,-1.37,0.0)            # grados: punto de partida; calibrar() lo afina para cada video
FC,DT=-0.0275,-0.034            # correcciones suaves cerca del borde
CS,CA=95.0,2.0                  # grados: posicion y semianchura de la union (en el cielo)
def corre(a,**k): return subprocess.run(a,capture_output=True,stdin=subprocess.DEVNULL,**k)
def campo(b,*p):
    for x in p: b=[v for f,w,v in parse(b) if f==x][0]
    return b
def paquetes(f,i):
    b=corre([FF,'-v','error','-i',f,'-map',f'0:{i}','-c','copy','-f','data','-']).stdout
    t=corre([FP,'-v','error','-select_streams',str(i),'-show_entries','packet=size','-of','csv=p=0',f],text=True).stdout
    o=0
    for x in t.split():
        n=int(x.strip(',')); yield b[o:o+n]; o+=n
def hw():
    if os.environ.get('OSV_HW'): return os.environ['OSV_HW']
    r=corre([FF,'-v','error','-f','lavfi','-i','color=s=256x256:d=0.1','-c:v','hevc_nvenc','-f','null','-'])
    os.environ['OSV_HW']='cuda' if r.returncode==0 else 'cpu'; return os.environ['OSV_HW']
def codec(qp): return ['-r','30']+(['-c:v','hevc_nvenc','-profile:v','main10','-preset','p5','-rc','constqp','-qp',str(qp)] if hw()=='cuda' else ['-c:v','libx264','-preset','medium','-crf',str(qp),'-pix_fmt','yuv420p'])
_m={}
def datos(f):
    if f in _m: return _m[f]
    c=os.path.join(CACHE,re.sub(r'\W','_',os.path.basename(f))+f'_{os.path.getsize(f)}.json')
    if os.path.exists(c): _m[f]=json.load(open(c)); _m[f]['_c']=c; return _m[f]
    if not os.path.isfile(f): sys.exit(f'File not found: {f}')
    try: L=[v for a,w,v in parse(campo(next(paquetes(f,2)),2,5)) if a in(3,4)]
    except (StopIteration,IndexError,ValueError): sys.exit('This does not look like an original .OSV file from the DJI Avata 360')
    # 1-4 fx fy cx cy, 5-8 k1..k4 y 15 = k5: SIN k5 la imagen se deforma a partir de 66 grados
    try: cal=[[campo(l,k) for k in (1,2,3,4,5,6,7,8,15)] for l in L]; assert len(cal)==2
    except (IndexError,AssertionError): sys.exit('No Avata 360 lens calibration found in this file (is it an original .OSV from the drone?)')
    F=[];TS=[];Q=[]
    for p in paquetes(f,3):
        r=campo(p,3); F.append(campo(r,1,2)); q=[v for a,w,v in parse(campo(r,3,2)) if a in(1,2)][0]
        j=q.index(b'\x1a\x14'); t0=parse(q[:j])[0][2]; k=0
        while j+22<=len(q) and q[j:j+2]==b'\x1a\x14':
            if k%4==0: TS.append(t0+k*250); Q.append([round(v,7) for v in struct.unpack('<xfxfxfxf',q[j+2:j+22])])
            j+=22; k+=1
    _m[f]={'sup':cal[0],'inf':cal[1],'F':F,'TS':TS,'Q':Q,'_c':c}; json.dump(_m[f],open(c,'w')); return _m[f]
def cuats(T,x):
    R=[];pr=None
    for j in range(K):
        q=quat(T,T['F'][x]+OFF*1000+(j/(K-1)-.5)*RO*1000)
        if pr and sum(a*b for a,b in zip(pr,q))<0: q=[-a for a in q]
        R+=q; pr=q
    return R
fl=lambda L: ','.join(f'{float(x):.7f}f' for x in L)
AW,AH=8640,480; AG=24.0; AB,AM=44,34     # anillo comun 80-100 grados, 24 px por grado
def anillo(f,g,om,out):
    """desenrolla la franja que ven las dos lentes: arriba la inferior, debajo la superior"""
    T=datos(f); s=open(f'{AQ}/anillo.cl').read(); R=cuats(T,g)
    for a,b in (('@N@',1),('@V@',fl([0]*10)),('@R@',fl(R+R)),('@M@',fl(quat(T,T['F'][g]+OFF*1000))),('@CAL@',fl(T['inf'])),('@CAU@',fl(T['sup'])),('@OM@',fl(om)),('@FC@',f'{FC:.5f}'),('@DT@',f'{DT:.5f}'),('@CS@','95.0'),('@CA@','2.0'),('@MODO@',0),('@COR@','91.0f'),('@GAN@','1.0f,1.0f,1.0f')): s=s.replace(a,str(b))
    t=tempfile.mkdtemp(dir=CACHE); open(f'{t}/k.cl','w').write(s)
    r=corre([FF,'-hide_banner','-loglevel','error','-y','-init_hw_device','opencl=ocl:0.0','-filter_hw_device','ocl',*(['-hwaccel','cuda'] if hw()=='cuda' else []),'-ss',f'{max(0,(g-.5)/FPS):.5f}','-i',os.path.abspath(f),'-filter_complex',f"[0:0]format=p010,hwupload[a];[0:1]format=p010,hwupload[b];[a][b]program_opencl=inputs=2:source=k.cl:kernel=view:size={AW}x{AH*3},hwdownload,format=p010[v]",'-map','[v]','-frames:v','1','-pix_fmt','gray','-f','rawvideo',os.path.abspath(out)],cwd=t,text=True)
    shutil.rmtree(t,ignore_errors=True)
    if r.returncode: sys.exit('ERROR ffmpeg: '+r.stderr[-500:])
def bloque(a):
    """desplazamiento (grados) en una zona del anillo, por correlacion con ajuste subpixel"""
    f,ph,th=a; b=open(f,'rb').read(); A,U=b[:AW*AH],b[AW*AH:2*AW*AH]; cx,cy=int(ph*AG),int((100-th)*AG)
    def c(dx,dy,s):
        n=sa=sb=aa=bb=ab=0
        for y in range(cy-AB,cy+AB,s):
            p=A[y*AW+cx-AB:y*AW+cx+AB:s]; o=(y+dy)*AW+cx+dx; q=U[o-AB:o+AB:s]; n+=len(p); sa+=sum(p); sb+=sum(q); aa+=sum(x*x for x in p); bb+=sum(x*x for x in q); ab+=sum(map(int.__mul__,p,q))
        va,vb=aa-sa*sa/n,bb-sb*sb/n; return ((ab-sa*sb/n)/math.sqrt(va*vb) if min(va,vb)>n*60 else -1),dx,dy
    m=max(c(x,y,6) for x in range(-AM,AM+1,4) for y in range(-AM,AM+1,4))
    if m[0]<.3: return ph,th,0,0,0
    for s in (2,1): m=max(c(x,y,3) for x in range(m[1]-2*s,m[1]+2*s+1,s) for y in range(m[2]-2*s,m[2]+2*s+1,s))
    q,x,y=m
    def sp(l,r): d=l-2*q+r; return 0 if d>=0 else max(-.5,min(.5,.5*(l-r)/d))
    return ph,th,q,(x+sp(c(x-1,y,3)[0],c(x+1,y,3)[0]))/AG,-(y+sp(c(x,y-1,3)[0],c(x,y+1,3)[0]))/AG
def resuelve(M,v):
    n=len(v); A=[r[:]+[x] for r,x in zip(M,v)]
    for i in range(n):
        p=max(range(i,n),key=lambda r:abs(A[r][i])); A[i],A[p]=A[p],A[i]
        for r in range(n):
            if r!=i: k=A[r][i]/A[i][i]; A[r]=[a-k*b for a,b in zip(A[r],A[i])]
    return [A[i][n]/A[i][i] for i in range(n)]
def calibrar(f,nf=6,vueltas=2):
    """mide la inclinacion entre lentes en varios fotogramas del propio video y la guarda"""
    from concurrent.futures import ProcessPoolExecutor
    T=datos(f); N=len(T['F']); om=list(OM); info=None
    for v in range(vueltas):
        t=tempfile.mkdtemp(dir=CACHE); J=[]
        for i in range(nf):
            g=int(5+(N-12)*(i+.5)/nf); o=f'{t}/{i}.raw'; anillo(f,g,om,o); J+=[(o,ph,th) for ph in range(20,161,14) for th in (91,95)]
        with ProcessPoolExecutor(max(1,min(8,(os.cpu_count() or 2)-1))) as ex: R=[r for r in ex.map(bloque,J,chunksize=4) if r[2]>.75]
        shutil.rmtree(t,ignore_errors=True)
        if len(R)<12: print(f'  warning: not enough texture ({len(R)} areas); using the default alignment'); om=list(OM); info=(len(R),None); break
        E=[(math.cos(math.radians(r[0])),math.sin(math.radians(r[0])),r[3],r[4]) for r in R]; md=lambda L: sorted(L)[len(L)//2]
        a=b=0.0; c=md([e[2] for e in E]); lim=9
        for _ in range(6):
            X=[e for e in E if abs(e[3]-a*e[0]-b*e[1])<lim]
            if len(X)<8: break
            a,b=resuelve([[sum(e[0]**2 for e in X)+.01,sum(e[0]*e[1] for e in X)],[sum(e[0]*e[1] for e in X),sum(e[1]**2 for e in X)+.01]],[sum(e[0]*e[3] for e in X),sum(e[1]*e[3] for e in X)])
            lim=max(.06,2.5*md([abs(e[3]-a*e[0]-b*e[1]) for e in E]))
        info=(len(R),md([math.hypot(e[2],e[3]) for e in E])); om=[om[0]+c,om[1]+b,om[2]-a]
    T['om']=om; json.dump(T,open(T['_c'],'w')); return om,info
def alin(f):
    T=datos(f)
    if 'om' not in T: print('Aligning both lenses with this video (first time only)...',flush=True); om,i=calibrar(f); print('  tilt',[round(x,3) for x in om],'| areas',i[0],'| median error',i[1] and round(i[1],3),'deg')
    return T['om']
def quat(T,t):
    i=min(max(bisect.bisect_right(T['TS'],t)-1,0),len(T['TS'])-2); a,b=T['Q'][i],T['Q'][i+1]; k=min(max((t-T['TS'][i])/(T['TS'][i+1]-T['TS'][i]),0),1)
    if sum(x*y for x,y in zip(a,b))<0: b=[-x for x in b]
    q=[x+(y-x)*k for x,y in zip(a,b)]; m=math.sqrt(sum(x*x for x in q)); return [x/m for x in q]
def base(az,el):
    a,e=math.radians(az),math.radians(el); f=[math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),-math.sin(e)]; r=[-math.sin(a),math.cos(a),0]
    return r,[f[1]*r[2]-f[2]*r[1],f[2]*r[0]-f[0]*r[2],f[0]*r[1]-f[1]*r[0]],f
def hermite(P,x):
    xs=[p[0] for p in P]; ys=[p[1] for p in P]; n=len(xs)
    if n==1 or x<=xs[0]: return ys[0]
    if x>=xs[-1]: return ys[-1]
    d=[(ys[i+1]-ys[i])/(xs[i+1]-xs[i]) for i in range(n-1)]
    m=[d[0]]+[0 if d[i-1]*d[i]<=0 else 2*d[i-1]*d[i]/(d[i-1]+d[i]) for i in range(1,n-1)]+[d[-1]]
    i=bisect.bisect_right(xs,x)-1; h=xs[i+1]-xs[i]; t=(x-xs[i])/h
    return ys[i]*(1+2*t)*(1-t)**2+h*m[i]*t*(1-t)**2+ys[i+1]*t*t*(3-2*t)+h*m[i+1]*t*t*(t-1)
def tramo(f,G,cam,out,W=1080,H=1920,cs=CS,ca=CA,cod=None):
    """G: fotogramas de origen (decimales permitidos); cam: (az,el,fov vertical) por fotograma"""
    om=alin(f); T=datos(f); NF=len(T['F']); N=len(G); V=[];R=[];P=[]; A=[min(int(g),NF-2) for g in G]
    for g,a,(az,el,fov) in zip(G,A,cam):
        r,d,w=base(az,el); V+=r+d+w+[math.tan(math.radians(fov)/2)]; P.append(min(max(g-a,0),1))
        R+=cuats(T,a)+cuats(T,a+1)
    s=open(f'{AQ}/union.cl').read()
    for a,b in (('@N@',N),('@V@',fl(V)),('@R@',fl(R)),('@P@',fl(P)),('@CAL@',fl(T['inf'])),('@CAU@',fl(T['sup'])),('@OM@',fl(om)),('@FC@',f'{FC:.5f}'),('@DT@',f'{DT:.5f}'),('@CS@',f'{cs:.2f}'),('@CA@',f'{ca:.2f}'),('@MODO@',0),('@COR@','91.0f'),('@GAN@','1.0f,1.0f,1.0f')): s=s.replace(a,str(b))
    tmp=tempfile.mkdtemp(dir=CACHE); open(f'{tmp}/k.cl','w').write(s); F0=A[0]; out=os.path.abspath(out)
    sel=lambda I: "select='"+'+'.join('('+'+'.join(f'eq(n,{i-F0})' for i in I[j:j+20])+')' for j in range(0,N,20))+("',hwdownload" if hw()=='cuda' else "'")+",format=p010,setpts=N/(30*TB),hwupload"
    B=[x+1 for x in A]
    open(f'{tmp}/f.txt','w').write(f"[0:0]split[u][u2];[0:1]split[l][l2];[u]{sel(A)}[a0];[l]{sel(A)}[a1];[u2]{sel(B)}[b0];[l2]{sel(B)}[b1];[a0][a1][b0][b1]program_opencl=inputs=4:source=k.cl:kernel=view:size={W}x{H},hwdownload,format=p010[v]")
    r=corre([FF,'-hide_banner','-loglevel','error','-y',*(['-init_hw_device','cuda=cu:0'] if hw()=='cuda' else []),'-init_hw_device','opencl=ocl:0.0','-filter_hw_device','ocl',*(['-hwaccel','cuda','-hwaccel_device','cu','-hwaccel_output_format','cuda','-extra_hw_frames','4'] if hw()=='cuda' else []),'-ss',f'{max(0,(F0-.5)/FPS):.5f}','-i',os.path.abspath(f),'-/filter_complex','f.txt','-map','[v]','-frames:v',str(N)]+(cod or codec(15))+[out],cwd=tmp,text=True)
    shutil.rmtree(tmp,ignore_errors=True)
    if r.returncode: sys.exit('ERROR ffmpeg: '+r.stderr[-600:])
def foto(f,g,c,out,**k): tramo(f,[float(g)],[c],out,cod=['-q:v','2','-pix_fmt','yuvj420p','-update','1'],**k)
def vuelo(p,out):
    p={{'start':'inicio','seconds':'segundos','speed':'velocidad','camera':'camara','reverse':'inverso'}.get(k,k):v for k,v in p.items()}
    G=[];g=p['inicio']; N=round(p['segundos']*30)
    for i in range(N): G.append(g); g+=hermite(p['velocidad'],i/30)
    if G[-1]>len(datos(p['video'])['F'])-2: sys.exit(f"The plan reaches frame {G[-1]:.0f} but the video has {len(datos(p['video'])['F'])}")
    cam=[tuple(hermite([(c[0],c[j]) for c in p['camara']],g) for j in (1,2,3)) for g in G]; L=[]
    for i in range(0,N,180):   # tramos de 180: limite de constantes de OpenCL
        L.append(f'{os.path.splitext(os.path.abspath(out))[0]}_{i:05d}.mp4'); tramo(p['video'],G[i:i+180],cam[i:i+180],L[-1])
    e=[]
    for x in L: e+=['-i',x]
    fc=''.join(f'[{i}]' for i in range(len(L)))+f"concat=n={len(L)}:v=1:a=0{',reverse' if p.get('inverso') else ''},setpts=N/(30*TB)[v]"
    r=corre([FF,'-v','error','-y']+e+['-filter_complex',fc,'-map','[v]']+codec(14)+[out],text=True)
    if r.returncode: sys.exit(r.stderr[-500:])
    for x in L: os.remove(x)
    print(out,'|',N,'frames, source %.0f-%.0f'%(G[0],G[-1]))
def prueba(f,g,c,W=1080,H=1920,B=40,M=14):
    """mismo fotograma con la union a 91.5 y a 97 grados; devuelve el desplazamiento (px) donde cambia la lente"""
    I=[]
    for cs in (91.5,97.0):
        o=os.path.join(CACHE,f'pr{cs}.raw'); tramo(f,[float(g)],[c],o,cs=cs,ca=.5,cod=['-pix_fmt','gray','-f','rawvideo']); I.append(open(o,'rb').read()); os.remove(o)
    a,b=I; R=[]
    def cor(cx,cy,dx,dy,s):
        n=sa=sb=aa=bb=ab=0
        for y in range(cy-B,cy+B,s):
            p=a[y*W+cx-B:y*W+cx+B:s]; o=(y+dy)*W+cx+dx; q=b[o-B:o+B:s]; n+=len(p); sa+=sum(p); sb+=sum(q); aa+=sum(x*x for x in p); bb+=sum(x*x for x in q); ab+=sum(map(int.__mul__,p,q))
        va,vb=aa-sa*sa/n,bb-sb*sb/n; return ((ab-sa*sb/n)/math.sqrt(va*vb) if min(va,vb)>n*60 else -1,dx,dy)
    for cy in range(60,H-60,60):
        for cx in range(60,W-59,80):
            z=[abs(a[(cy+y)*W+cx+x]-b[(cy+y)*W+cx+x]) for y in range(-30,31,10) for x in range(-30,31,10)]
            if sum(z)/len(z)<1.2: continue
            m=max(cor(cx,cy,x,y,4) for x in range(-M,M+1,2) for y in range(-M,M+1,2)); m=max(cor(cx,cy,m[1]+x,m[2]+y,2) for x in(-1,0,1) for y in(-1,0,1))
            if m[0]>.75: R.append(math.hypot(m[1],m[2]))
    R.sort(); return (len(R),R[len(R)//2],R[int(len(R)*.9)]) if R else (0,None,None)
if __name__=='__main__':
    a=sys.argv
    if len(a)>1: a[1]={'info':'datos','calibrate':'calibrar','still':'foto','check':'prueba','flight':'vuelo'}.get(a[1],a[1])
    if len(a)<3: sys.exit(__doc__)
    if a[1]=='datos': d=datos(a[2]); print(len(d['F']),'frames | lower lens',[round(x,5) for x in d['inf']],'| upper lens',[round(x,5) for x in d['sup']])
    elif a[1]=='calibrar': om,i=calibrar(a[2]); print('tilt',[round(x,3) for x in om],'| areas',i[0],'| median error',i[1] and round(i[1],3),'deg')
    elif a[1]=='foto': foto(a[2],a[3],tuple(map(float,a[4:7])),a[7]); print(a[7])
    elif a[1]=='vuelo': vuelo(json.load(open(a[2],encoding='utf-8')),a[3])
    elif a[1]=='prueba': print('areas=%s median=%s px p90=%s px'%prueba(a[2],a[3],tuple(map(float,a[4:7]))))
    else: sys.exit(__doc__)
