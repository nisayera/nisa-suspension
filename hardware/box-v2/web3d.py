"""Netze fuer die drehbare Seite. Boxkoordinaten: y = Schnurrichtung (oben), z = nach aussen (Deckel)."""
import base64,json,os,sys,numpy as np
from gabel import *; import daempfer as dp; from halter import *; from export import TE,lage; from lehre import federlehre
M={}
def netz(id,w,tol=0.05,ang=0.2):
    V=[];F=[];n=0
    for s in w.solids().vals():
        v,t=s.tessellate(tol,ang); a=np.array([p.toTuple() for p in v]); f=np.array(t)
        q=np.round(a*100).astype(int); u,inv=np.unique(q,axis=0,return_inverse=True); f=inv.reshape(-1)[f]; f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])]
        V.append(u); F.append(f+n); n+=len(u)
    V=np.vstack(V); F=np.vstack(F); assert n<65535 and abs(V).max()<32767,(id,n,abs(V).max())
    M[id]=dict(v=base64.b64encode(V.astype('<i2').tobytes()).decode(),i=base64.b64encode(F.astype('<u2').tobytes()).decode()); return len(F)
tot=0
g=gruppe()
for k in ('Sattel','Gehaeuse','Rolle','Schutzring','Deckel','Lager A','Lager B','Magnet','Platine','Chip','Zughuelle','Schraube 1','Schraube 2','Schraube 3'): tot+=netz('b:'+k,g[k])
for i,(x,y) in enumerate(ECKEN): tot+=netz(f'b:Einsatz {i+1}',cyl(2.1,Z_T0-4.6,Z_T0-0.1,x,y).cut(cyl(1.25,-99,99,x,y)))
tot+=netz('b:Perle',perle().rotate((0,0,0),(1,0,0),-90).translate((X_SCH,BU_Y1+1.5+2.6,Z_SCH)))
tot+=netz('b:Lehre',federlehre().rotate((0,0,0),(1,0,0),-90).translate((-22,0,18)),.03,.15)
tot+=netz('b:Kabel',cylY(2.0,-60,-11,x=0,z=Z_T0-2.0))
KH=kronenhalter(); LUFT,R0=190.0,25.0
a,r,x=szene(0,R0,halter=(KH,(KH_X,),KH_T),luft=LUFT); a['Luftkappe']=a['Luftkappe'].translate((0,KH_T-v1.TH_T,0))
for k in ('Tauchrohr','Standrohr','Krone','Sechskant','Ventil','Luftkappe','Topcap-Halter','Perle'): tot+=netz('f:'+k,a[k],.12,.3)
pf=a['Perle'].val().Center()
# Kabelbinder am Rohr
def binder(y,R=R0,b=4.8,t=1.3):
    zc=zr(R); zt=Z_SB+LAS_T-1.2; xs=LAS_B
    p=cq.Workplane('XZ',origin=(0,y+b/2,0)); pts=[]
    # Kontur: ueber die Lasche, dann tangential um das Rohr
    import math as m
    d=m.hypot(xs,zt-zc); w=m.atan2(zt-zc,xs)-m.acos(R/d)
    pts=[(-xs,zt+t),(xs,zt+t)]; a0=w; N=48
    aus=[((R+t)*m.cos(a0-(m.pi+2*a0)*i/N),zc+(R+t)*m.sin(a0-(m.pi+2*a0)*i/N)) for i in range(N+1)]
    inn=[(R*m.cos(a0-(m.pi+2*a0)*i/N),zc+R*m.sin(a0-(m.pi+2*a0)*i/N)) for i in range(N+1)]
    A=cq.Workplane('XZ',origin=(0,y+b/2,0)).polyline([(-xs-.3,zt+t),(xs+.3,zt+t)]+aus).close().extrude(b)
    I=cq.Workplane('XZ',origin=(0,y+b,0)).polyline([(-xs,zt),(xs,zt)]+inn).close().extrude(2*b)
    return A.cut(I).union(box(-4,4,y-3.6,y+3.6,zc-R-6,zc-R-0.5))
for i,y in enumerate((H+4.2,-H-4.2)): tot+=netz(f'f:Kabelbinder {i+1}',binder(y),.1,.25)
d,rs=dp.szene(150,0)
for k in ('Sattel','Platte oben','Platte unten','Schnurhalter','Schraube M5','Schraube M3 -1','Schraube M3 1','Perle'): tot+=netz('d:'+k,d[k])
pd=d['Perle'].val().Center()
L=dp.lage
for k,w in (('Daempferkoerper',L(cyl(16.5,-60,75).union(cyl(23.5,-9,-1.6)).union(cyl(8,-80,-60)))),('Kolbenstange',L(cyl(6,75,152))),('Daempferteller',L(cyl(28,151.6,155).union(cyl(10,155,175))))): tot+=netz('d:'+k,w,.12,.25)
T=[]
AN={'Gehaeuse':2,'Rotor-13':2,'Schutzring':2,'Federdeckel-13':2,'Sattel':1,'Daempfersattel':1,'Perle':2,'Kronenhalter':1,'Schnurhalter':1,'Federlehre-13':1}
for n,k in AN.items():
    w=lage(n,TE[n]()); b=w.val().BoundingBox(); tot+=netz('t:'+n,w); T.append(dict(n=n,k=k,m=[round(b.xlen,1),round(b.ylen,1),round(b.zlen,1)],g=round(w.val().Volume()*1.27e-3,1)))
C=dict(XS=X_SCH,ZS=Z_SCH,N0=Z_N0,ST=STEIG,UMD=UMD,RA=RA,BU=BU_Y1+1.5,RT=R_TOPF,RK=R_KERN,ZR=Z_RING,ZI=z_innen(),FB=FEDER_B,ZRO=zr(R0),R0=R0,pf=[round(v,2) for v in pf.toTuple()],pd=[round(v,2) for v in pd.toTuple()],DSY=DS_Y,ZDA=Z_DA,LF=150,LUFT=LUFT,H=H,ZO=z_oben(),ZT0=Z_T0,WK=W_KNOTEN,ZK=Z_KOPF,WS=W_SPALT,RA_=R_AUS)
o=sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','web','v2','modelle.json')
json.dump(dict(meshes=M,parts=T,c=C),open(o,'w'),separators=(',',':')); print('Dreiecke',tot,'Netze',len(M),'MB %.2f'%(os.path.getsize(o)/1e6)); print(C)
