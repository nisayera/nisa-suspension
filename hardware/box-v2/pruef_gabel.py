from gabel import *; from halter import *; from pruef import kollision
KH=kronenhalter()
E1={('Krone','Standrohr'),('Tauchrohr','Standrohr'),('Sechskant','Krone'),('Sechskant','Standrohr'),('Ventil','Sechskant'),('Luftkappe','Ventil'),('Krone','Sechskant')}
for R in (22.0,25.0,28.0):
    for w,hx,rd in ((0,3.5,2.0),(180,3.5,2.0),(180,2.8,0.1),(180,5.0,2.0)):
        a,r,x=szene(w,R,hex_h=hx,rand=rd,halter=(KH,(KH_X,),KH_T),luft=190.0)
        # Luftkappe sitzt auf der duenneren Platte
        a['Luftkappe']=a['Luftkappe'].translate((0,KH_T-v1.TH_T,0)); a.pop('Hauptschnur')
        raus=a['Perle'].val().BoundingBox().ymin-BU_Y1
        print('Rohr',2*R,'Weg',w,'Hex',hx,'Rand',rd,'Schnurradius %.1f (Halter %.1f), Schnur draussen %.0f mm'%(r,x,raus),'Kollisionen',kollision(a,.05,E1),flush=True)
