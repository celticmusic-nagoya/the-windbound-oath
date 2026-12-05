"""Qualify an offline native STK Bowed adapter. Synthetic controls only."""
import ctypes as C, hashlib, json, math, pathlib, sys, array
root=pathlib.Path(sys.argv[1])
lib=C.CDLL(str(root/'two_stk_bowed.so'))
P=C.POINTER(C.c_double)
lib.two_stk_bowed.argtypes=[C.c_int,C.c_double,P,P,P,P,P]
lib.two_stk_bowed.restype=C.c_int
sr=44100
n=sr
def probe(hz,p,b,v):
    def arr(x): return (C.c_double*n)(*([x]*n))
    y=(C.c_double*n)()
    ret=lib.two_stk_bowed(n,sr,arr(hz),arr(p),arr(b),arr(v),y)
    assert ret==0,ret
    x=list(y)[sr//2:]
    rms=math.sqrt(sum(z*z for z in x)/len(x))
    peak=max(map(abs,x))
    # Harmonic-aware autocorrelation near the requested period, not a global pitch certification.
    center=sr/hz
    lo=max(2,int(center*.94));hi=int(center*1.06)+1
    mean=sum(x)/len(x);x=[z-mean for z in x]
    def corr(k):
        a=x[:-k];b=x[k:];return sum(u*v for u,v in zip(a,b))/math.sqrt(max(1e-30,sum(u*u for u in a)*sum(v*v for v in b)))
    ks=list(range(lo,hi+1));scores=[corr(k) for k in ks];i=max(range(len(ks)),key=scores.__getitem__)
    k=ks[i];frac=0.
    if 0<i<len(ks)-1:
        a,b,c=scores[i-1:i+2];den=a-2*b+c
        if den<0:frac=max(-.5,min(.5,.5*(a-c)/den))
    f=sr/(k+frac);cents=1200*math.log2(f/hz)
    return dict(hz=hz,pressure=p,velocity=v,rms=rms,peak=peak,period_correlation=scores[i],cents=cents)
cases=[(220,.5,.13,.7),(440,.5,.13,.7),(660,.5,.13,.7),(440,.35,.13,.7),(440,.65,.13,.7),(440,.5,.09,.7),(440,.5,.19,.7),(440,.5,.13,.5),(440,.5,.13,.9)]
rows=[]
for hz,p,b,v in cases:
    row=probe(hz,p,b,v);row['position']=b;rows.append(row)
assert all(1e-5<x['rms']<5 and math.isfinite(x['peak']) for x in rows),rows
assert all(abs(x['cents'])<45 and x['period_correlation']>.65 for x in rows[:3]),rows
assert max(x['rms'] for x in rows[3:])-min(x['rms'] for x in rows[3:])>.0001,rows
receipt=dict(source_revision='f3ce5f4d04c83ec2d1661914a5dfc8437758fb4c',sample_rate=sr,scope='synthetic fixed tones; no project audio; local expected-period diagnostic only',cases=rows,sha256=hashlib.sha256((root/'two_stk_bowed.so').read_bytes()).hexdigest(),listening='NOT_RUN',production='HOLD')
(root/'qualification.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
