import struct
def varint(b,i):
    r=s=0
    while True:
        c=b[i]; i+=1; r|=(c&127)<<s; s+=7
        if c<128: return r,i
        if s>70: raise ValueError
def parse(b):
    i=0; out=[]
    while i<len(b):
        k,i=varint(b,i); f,w=k>>3,k&7
        if f==0: raise ValueError
        if w==0: v,i=varint(b,i)
        elif w==5: v=struct.unpack('<f',b[i:i+4])[0]; i+=4
        elif w==1: v=struct.unpack('<d',b[i:i+8])[0]; i+=8
        elif w==2:
            n,i=varint(b,i)
            if i+n>len(b): raise ValueError
            v=b[i:i+n]; i+=n
        else: raise ValueError
        out.append((f,w,v))
    return out
def dump(b,pre='',depth=0,maxrep=3):
    cnt={}
    for f,w,v in parse(b):
        cnt[f]=cnt.get(f,0)+1
        if cnt[f]>maxrep: continue
        p=f"{pre}.{f}"
        if w==2:
            try:
                parse(v); assert len(v)>0
                print(p,'{',len(v),'}'); dump(v,p,depth+1,maxrep)
            except Exception:
                t=v if len(v)<40 else v[:40]
                print(p,'bytes',len(v),t if all(32<=c<127 for c in t) else t.hex())
        else:
            print(p,'=',v if w!=0 else (v if v<1<<63 else v-(1<<64)))
    for f,c in cnt.items():
        if c>maxrep: print(f"{pre}.{f} x{c}")
