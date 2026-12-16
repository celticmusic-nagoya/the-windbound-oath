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


# FIDDLE-HQ02: independent public diagnostic, NOT a production score.
# Reuse the pinned source and compiler from the existing qualification job.
import subprocess, wave, struct, os
cpp = r'''
#include "Bowed.h"
#include <cmath>
extern "C" int two_stk_lifecycle(int n, const double* hz, const double* pressure,
 const double* position, const double* velocity, const double* gate,
 int lift, double* out) {
 if(n<=0 || !hz || !pressure || !position || !velocity || !gate || !out ||
    (lift!=0 && lift!=1)) return 1;
 for(int i=0;i<n;i++){
  if(!std::isfinite(hz[i])||!std::isfinite(pressure[i])||
     !std::isfinite(position[i])||!std::isfinite(velocity[i])||
     !std::isfinite(gate[i])||hz[i]<140||hz[i]>1600||
     pressure[i]<0||pressure[i]>1||position[i]<.05||position[i]>.30||
     velocity[i]<0||velocity[i]>1||(gate[i]!=0 && gate[i]!=1)) return 2;
 }
 try{
  stk::Stk::setSampleRate(44100);
  stk::Bowed b(140);
  b.setFrequency(hz[0]);
  b.controlChange(2,0);
  bool active=false;
  for(int i=0;i<n;i++){
   bool next=gate[i]==1;
   if(next!=active){
    if(next){
     b.setFrequency(hz[i]);
     b.controlChange(2,pressure[i]*128);
     b.controlChange(4,position[i]*128);
     b.startBowing(.85,.003);
     b.controlChange(100,velocity[i]*128);
    }else{
     b.stopBowing(.0004);
     if(lift) b.controlChange(2,0);
    }
    active=next;
   }
   // Crucial: do not overwrite key-off with a target change during release.
   if(active && i%8==0){
    b.setFrequency(hz[i]);
    b.controlChange(2,pressure[i]*128);
    b.controlChange(4,position[i]*128);
    b.controlChange(100,velocity[i]*128);
   }
   out[i]=b.tick();
   if(!std::isfinite(out[i]))return 3;
  }
  return 0;
 }catch(...){return 4;}
}
'''
(root/'stk_bowed_lifecycle.cpp').write_text(cpp)
src=pathlib.Path(os.environ['RUNNER_TEMP'])/'stk'
so=root/'two_stk_lifecycle.so'
subprocess.run(['g++','-O2','-std=c++17','-shared','-fPIC','-D__LITTLE_ENDIAN__',
 '-I'+str(src/'include'),str(root/'stk_bowed_lifecycle.cpp'),
 *[str(src/'src'/(x+'.cpp')) for x in ['Stk','Bowed','Delay','DelayL','OnePole','BiQuad','SineWave','ADSR']],
 '-o',str(so)],check=True)
new=C.CDLL(str(so))
fn=new.two_stk_lifecycle
fn.argtypes=[C.c_int,P,P,P,P,P,C.c_int,P]
fn.restype=C.c_int
SR=44100
N=SR*3
starts=[.10,.65,1.20,1.75]
freqs=[440.,493.883301256,523.251130601,440.]
end=2.30
def controls(mode):
    h=array.array('d');p=array.array('d');pos=array.array('d');v=array.array('d');g=array.array('d')
    for i in range(N):
        t=i/SR
        j=max(0,sum(t>=s for s in starts)-1)
        dt=t-starts[j]
        f=freqs[j]
        if mode in ('smooth','gesture','contact') and j and dt<.003:
            u=max(0,dt/.003)
            f=freqs[j-1]*(f/freqs[j-1])**u
        active=starts[0]<=t<end
        if mode=='rebow' and j<3 and starts[j+1]-.012<=t<starts[j+1]:active=False
        pp=.50;bb=.13;vv=.70
        if mode in ('gesture','contact'):
            z=max(0,min(1,dt/.55))
            pp=.43+.15*math.sin(math.pi*z)
            bb=.15-.035*math.sin(math.pi*z)
            vv=.55+.25*math.sin(math.pi*z)
            if t>end-.08:vv*=max(0,(end-t)/.08)
        h.append(f);p.append(pp);pos.append(bb);v.append(vv);g.append(float(active))
    return h,p,pos,v,g
def render(cs,lift):
    m=len(cs[0]);ys=array.array('d',[0])*m
    args=[(C.c_double*m).from_buffer(a) for a in cs]
    ret=fn(m,*args,lift,(C.c_double*m).from_buffer(ys))
    return ret,ys
def rms(z):return math.sqrt(sum(x*x for x in z)/max(1,len(z)))
def db(x):return 20*math.log10(max(x,1e-15))
def sl(z,a,b):return z[round(a*SR):round(b*SR)]
def f0_probe(z,hz):
    mu=sum(z)/len(z);z=[q-mu for q in z]
    k0=SR/hz
    ks=list(range(max(2,int(k0*.92)),int(k0*1.08)+2))
    def cor(k):
        a=z[:-k];b=z[k:]
        return sum(u*v for u,v in zip(a,b))/math.sqrt(max(1e-30,sum(u*u for u in a)*sum(v*v for v in b)))
    ss=[cor(k) for k in ks];j=max(range(len(ss)),key=ss.__getitem__)
    frac=0
    if 0<j<len(ss)-1:
        a,b,c=ss[j-1:j+2];den=a-2*b+c
        if den<0:frac=max(-.5,min(.5,.5*(a-c)/den))
    return dict(cents=1200*math.log2(SR/(ks[j]+frac)/hz),correlation=ss[j])
def metrics(z):
    joins=[]
    for t in starts[1:]:
        base=math.sqrt((rms(sl(z,t-.08,t-.035))**2+rms(sl(z,t+.035,t+.08))**2)/2)
        windows=[rms(sl(z,t+k/1000,t+(k+5)/1000)) for k in range(-20,26,5)]
        joins.append(db(min(windows)/max(base,1e-15)))
    base=rms(sl(z,end-.20,end-.10))
    tails=[db(rms(sl(z,end+a,end+b))/max(base,1e-15)) for a,b in [(0,.02),(.02,.05),(.05,.1),(.1,.2),(.2,.4),(.4,.65)]]
    return dict(rms=rms(z),peak=max(map(abs,z)),join_floor_db=joins,
        release_relative_db=tails,pitch=[f0_probe(sl(z,s+.17,s+.33),f) for s,f in zip(starts,freqs)],
        initial_silence_peak=max(map(abs,sl(z,0,.08))))
cases={}
for mode in ['rebow','step','smooth','gesture','contact']:
    ret,z=render(controls(mode),int(mode!='contact'));assert ret==0
    cases[mode]=(z,metrics(z))
assert cases['gesture'][0][:round(end*SR)]==cases['contact'][0][:round(end*SR)]
assert all(m['initial_silence_peak']==0 and m['peak']>0 and all(math.isfinite(x) for x in z) for z,m in cases.values())
# Validate invalid inputs before generating any PCM (legacy API did not check every finite control).
neg=[]
for col,bad in [(0,float('nan')),(1,float('nan')),(2,float('inf')),(3,float('nan')),(4,.5)]:
    a=[array.array('d',[x]*16) for x in (440.,.5,.13,.7,1.)]
    a[col][7]=bad;ret,z=render(a,1);neg.append(ret);assert ret==2 and not any(z)
# One common gain preserves the natural level differences.
gain=.8/max(m['peak'] for z,m in cases.values())
for mode,(z,m) in cases.items():
    pcm=array.array('h',(max(-32767,min(32767,round(x*gain*32767))) for x in z))
    if sys.byteorder!='little':pcm.byteswap()
    name=root/('hq02-'+mode+'.wav')
    with wave.open(str(name),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes(pcm.tobytes())
    with wave.open(str(name),'rb') as w:
        assert w.getnframes()==N and w.readframes(N)==pcm.tobytes()
    m['pcm16_sha256']=hashlib.sha256(name.read_bytes()).hexdigest()
qa=dict(scope='new original four-note technical diagnostic; no production score or real recordings; no physical force units or string material model',
 source_revision='f3ce5f4d04c83ec2d1661914a5dfc8437758fb4c',rate=SR,frames=N,
 schedule=dict(starts=starts,frequencies=freqs,end=end),negative_returns=neg,
 identical_active_gesture_contact=True,common_pcm_gain=gain,
 cases={k:m for k,(z,m) in cases.items()},listening='NOT_RUN',production='HOLD')
(root/'hq02-qa.json').write_text(json.dumps(qa,indent=2)+'\n')
manifest=[dict(name=x.name,bytes=x.stat().st_size,sha256=hashlib.sha256(x.read_bytes()).hexdigest()) for x in sorted(root.iterdir()) if x.is_file() and x.name!='hq02-manifest.json']
(root/'hq02-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(qa))
