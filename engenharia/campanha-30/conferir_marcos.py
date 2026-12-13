"""Offline only. Compare the 18 landmark thumbnails saved by the replay. No assets exported."""
import sys, csv
from pathlib import Path
import campanha as c
sys.path.insert(0,str(c.kit/'suporte/vision-deps'))
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
out=c.lab/'fluxo/apuracao'
runs=list(csv.DictReader((out/'passagens.csv').open(encoding='utf-8-sig')))[1:]
extractor=cv.ORB_create(nfeatures=2400)
ref={}
records=[]
for e in runs:
    root=c.results/e['session']
    for label,n,idx,_ in c.load(root/'route-result.json')['points']:
        im=cv.imread(str(root/f'rua{n:04}.png'),cv.IMREAD_GRAYSCALE)
        h,w=im.shape
        assert (w,h)==(768,432)
        roi=im[h//10:9*h//10,w//10:9*w//10]
        key,ds=extractor.detectAndCompute(roi,None)
        if idx not in ref:ref[idx]=(key,ds)
        origin,features=ref[idx]
        pairs=cv.BFMatcher(cv.NORM_HAMMING).knnMatch(features,ds,k=2)
        matches=[a for a,b in pairs if a.distance<.75*b.distance]
        x=np.float32([origin[i.queryIdx].pt for i in matches])
        y=np.float32([key[i.trainIdx].pt for i in matches])
        affine,inliers=cv.estimateAffinePartial2D(x,y,method=cv.RANSAC,ransacReprojThreshold=5)
        records.append(dict(seq=e['seq'],arm=e['arm'],ref=idx,matches=len(matches),inliers=int(inliers.sum()),scale=round(float(np.linalg.norm(affine[:,0])),3),gray=round(float(roi.mean()),1),contrast=round(float(roi.std()),1)))
with (out/'marcos.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,list(records[0]))
    writer.writeheader()
    writer.writerows(records)
for r in runs:
    row=[t for t in records if t['seq']==r['seq']]
    print(r['seq'],r['arm'],*[str((t['inliers'],t['scale'],t['gray'])) for t in row])

