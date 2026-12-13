"""Private, foreground-only input tape. Offline import + landmark localization."""
from pathlib import Path
from readgame import plain,ts
import sys,time,os,json,hashlib,re,math
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home/'vision-deps'))
import cv2 as cv,numpy as np
cv.setNumThreads(1)
runs=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')
ref='s3-diag'
def tape(name):
 base=runs/name/'logs';lines=plain(base/'events.log')
 start=next(ts(l) for l in lines if l.endswith('street_observer'))
 actions=[];pics={};held=set();closed=False
 for l in lines:
  t=round(ts(l)-start,6)
  if t<0:continue
  tag=l.split()[1:]
  if tag[0]=='capture':pics[int(tag[1])]=t;continue
  if tag[0] not in ('idle','street','focus_lost','sample_end','street_limit'):continue
  action,turn=('idle',0) if tag[0]!='street' else (tag[2],int(tag[4]))
  assert abs(turn)<=2300 and (action=='idle' or set(action)<=set('wasdr'))
  keys=set() if action=='idle' else set(action)
  actions.append(dict(at=t,keys=action,up=sorted(held-keys),down=sorted(keys-held),dx=turn,event=tag[0]))
  held=keys
  if tag[0]=='sample_end':closed=True
 for a,b in zip(actions,actions[1:]):a['span']=round(b['at']-a['at'],6)
 assert not held
 return dict(version=1,source=name,complete=closed,events=actions,frames=pics)
sift=cv.SIFT_create(nfeatures=700,contrastThreshold=0.025)
matcher=cv.BFMatcher(cv.NORM_L2)
def gray(im):
 if isinstance(im,Path):im=cv.imread(str(im),cv.IMREAD_GRAYSCALE)
 assert im is not None
 return cv.resize(im,(576,324),interpolation=cv.INTER_AREA)
mask=np.zeros((324,576),np.uint8);mask[5:275,7:-7]=255;mask[124:,190:323]=0;mask[222:,443:]=0
def describe(img):
 kp,ds=sift.detectAndCompute(img,mask)
 if ds is None or len(kp)<8:return None
 ds=np.sqrt(ds/(ds.sum(axis=1,keepdims=True)+1e-6))
 return np.array([p.pt for p in kp],dtype=np.float32),ds
def match(scene,reference):
 if scene is None or reference is None:return (0,0,0,0)
 p,d=scene; q,r=reference
 matches=matcher.knnMatch(d,r,k=2)
 good=[a for a,b in matches if a.distance<0.79*b.distance]
 if len(good)<6:return (0,0,0,0)
 pts=np.array([p[m.queryIdx] for m in good]);dest=np.array([q[m.trainIdx] for m in good])
 mat,inside=cv.estimateAffinePartial2D(dest,pts,method=cv.RANSAC,ransacReprojThreshold=8,maxIters=150)
 if mat is None or not (.62<mat[0,0]<1.6 and abs(mat[0,1])<.24):return (0,0,0,0)
 ok=inside.ravel().astype(bool);n=int(ok.sum())
 if n<5:return (0,0,0,0)
 coverage=np.ptp(dest[ok],axis=0)
 if coverage[0]<55 or coverage[1]<17:return (0,0,0,0)
 delta=mat@np.array([288,148,1])-np.array([288,148])
 if abs(delta[1])>90:return (0,0,0,0)
 return (round(float(n*min(1,coverage[0]/220)),2),round(float(delta[0]),1),round(float(mat[0,0]),3),n)
def path(name,i):return runs/name/'logs'/('rua%04d.png'%i)
class Atlas:
 def __init__(self):
  self.cache={}
 def load(self,i):
  if i not in self.cache:self.cache[i]=describe(gray(path(ref,i)))
  return self.cache[i]
 def locate(self,img,a,b):
  f=describe(img)
  scored=[(match(f,self.load(i)),i) for i in range(max(1,a),min(104,b)+1)]
  m,i=max(scored,key=lambda a:a[0][0])
  return i,*m
def freeze():
 t=tape(ref);assert t['complete']
 t['landmarks']={1:'deck',24:'exit',31:'parking',35:'cross',39:'workshop',45:'sign',52:'box',62:'palms',72:'NW3',82:'underpass',95:'bend'}
 t['sha256']={j:hashlib.sha256(path(ref,j).read_bytes()).hexdigest() for j in range(1,105)}
 (home/'evidence/tape.json').write_text(json.dumps(t,indent=1))
if __name__=='__main__':freeze()


# The measured section starts at a utility box and ends at the bend past the pillars.
GATES=[(50,54,'caixa'),(59,65,'palmeiras'),(69,75,'NW3'),(79,85,'pilares'),(94,98,'curva')]
class Inspect:
 def __init__(self):
  self.pos=46;self.points=[];self.fit=[];self.since=0.;self.still=0.;self.previous=None
 def feed(self,at,loc,idx):
  j,score,dx,scale,n=loc
  if score<8 or n<9 or abs(dx)>155 or not .68<scale<1.45 or not self.pos-3<=j<=self.pos+5:return False
  if self.fit and j>self.pos+min(5,1+math.ceil((at-self.fit[-1][0])/1.2)):return False
  self.fit.append([at,j,idx,score,dx,scale])
  if j>self.pos:self.pos=j;self.since=at
  if len(self.points)<len(GATES):
   a,b,label=GATES[len(self.points)]
   if a<=j<=b and score>=11 and abs(dx)<=128 and .73<scale<1.35:
    self.points.append([label,idx,j,at])
  return True
 def valid(self):
  if len(self.points)!=5:return False
  start,end=self.points[0][3],self.points[-1][3]
  obs=[x for x in self.fit if start<=x[0]<=end]
  return 68<=end-start<=175 and len(set(x[1]for x in obs))>=20 and max(b[0]-a[0] for a,b in zip(obs,obs[1:]))<20
def offline():
 atlas=Atlas()
 t=tape(ref)
 assert t['complete'] and len(t['events'])==22
 assert abs(t['events'][11]['span']-9.663127)<.001 and t['events'][11]['span']!=15
 assert not tape('s3-confirm40')['complete']
 ok=Inspect()
 for i in range(47,99):
  img=gray(path(ref,i))
  # Small horizontal drift and brightness change, no reuse of saved descriptors for the query.
  shifted=cv.convertScaleAbs(np.roll(img,12,axis=1),alpha=.9,beta=6)
  m=atlas.locate(shifted,i-2,i+2)
  assert m[0]==i and abs(m[2]-12)<3,(i,m)
  ok.feed(t['frames'][i]+(8.05 if i>70 else 0),m,i)
 assert ok.valid() and ok.points[-1][3]-ok.points[0][3]>99
 for seq in [[52]*60,list(range(95,49,-1)),[52,62,72,82,95],[50,51,60,61,99]]:
  k=Inspect()
  for i,j in enumerate(seq):k.feed(i*2,(j,30,0,1,30),i)
  assert not k.valid()
 wrong=atlas.locate(gray(path(ref,1)),70,76)
 assert wrong[1]<8
 print('PASS tape, shift, stalls, stationary, missing, reversed, wrong scene',ok.points)
