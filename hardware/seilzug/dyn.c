// Seilzug-Dynamik: Rolle, Schlitten, Gummi/Feder. Schnur kann nur ziehen.
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
static double J,rm=0.0121,rs=0.0041,ms=0.0010,mb=0.0008;
static double mu,rj=0.004;
typedef struct{double F0,k;}Spr; // Kraft am Schlitten = F0 + k*Auszug(m)
// Gabelweg x(t) (m, einfedern +), Folge harter Ereignisse
static double T_END;
static int mode;
static double acc_max;
static void fork(double t,double*x,double*v){
  // Einfedern mit Halbsinus-Beschleunigung bis v0, dann Bremsen; danach Ausfedern
  extern double V0,TR,X0,XM,VR; double tr=TR;
  static double xs,vs; 
  if(t<=0){*x=X0;*v=0;xs=X0;vs=0;return;}
  extern double dt; double a;
  static int ph; if(t<=dt*1.5)ph=0;
  if(ph==0){ if(t<tr) a=V0/tr*M_PI/2*sin(M_PI*t/tr); else a=-(vs*vs)/(2*fmax(XM-xs,1e-4)); 
     vs+=a*dt; xs+=vs*dt; if(t>tr&&(vs<0.02||xs>=XM)){ph=1;vs=0;} }
  else if(ph==1){ a=VR/0.02; if(vs<=-VR)a=0; vs-=a*dt; xs+=vs*dt; if(xs<=0){xs=0;vs=0;ph=2;} }
  *x=xs;*v=vs;
}
double dt=2e-6,V0,TR,X0,XM,VR;
int main(){
  double Jr=3.2e-7;
  printf("Teil     v       mu   Gummi eingef./ausgef.  Schlaff Einf.  Schlaff Ausf.  Schnurkraft max\n");
  struct{const char*n;double tr,hs;double v,t,xm,vr,x0;}C[]={
   {"Gabel",0.180,0,4,0.010,0.150,2,0.045},{"Gabel",0.180,0,6,0.008,0.178,3,0.045},
   {"Daempfer",0.065,1,1.6,0.010,0.055,0.8,0.018},{"Daempfer",0.065,1,2.5,0.008,0.063,1.2,0.018}};
  double G[]={6,8,10,14}; double K[]={1.85,1.35};
  for(int c=0;c<4;c++)for(int im=0;im<2;im++)for(int f=0;f<4;f++){
    mu=(double[]){0.18,0.30}[im]; V0=C[c].v;TR=C[c].t;XM=C[c].xm;VR=C[c].vr;X0=C[c].x0;
    double verl=C[c].hs?0.70:1.0;                       // Schaltzughuelle 180 Grad: 30 % Verlust
    double Gi=G[f],Ga=Gi*K[(int)C[c].hs],Fi=Gi/2,Fa=Ga/2,k=(Fa-Fi)/C[c].tr; // Innenschnur traegt halbe Gummikraft
    double q=rs/rm,Jp=0.2e-3*0.005*0.005*0.5;           // Umlenkrolle 0,2 g
    double meq=Jr/(rm*rm)+(0.0022+0.0006)*(q/2)*(q/2)+Jp/(0.0041*0.0041)*q*q/4;
    double x,v;fork(0,&x,&v); double s=x,w=0,s1=0,s2=0,Tm=0;
    for(double t=dt;t<0.45;t+=dt){ fork(t,&x,&v);
      double Fs=Fa-k*s; if(Fs<0)Fs=0; double umr=0.88;  // Reibung Umlenkrolle + Schlitten 12 %
      double pull=Fs*q*(w>0?umr:1/umr)*(w>0?verl:1),gap=x-s,T=0; if(gap<0){T=-6e4*gap-4*(v-w); if(T<0)T=0;}
      double fr=mu*(Fs+T)*0.004/rm,net=pull-T,a;
      if(fabs(w)<1e-3&&fabs(net)<fr){a=0;w=0;} else a=(net-(w>0?1:(w<0?-1:(net>0?1:-1)))*fr)/meq;
      w+=a*dt;s+=w*dt; if(gap>0){ if(v>=0&&gap>s1)s1=gap; if((v<0||x<=1e-4)&&gap>s2)s2=gap; } if(T>Tm)Tm=T; }
    printf("%-8s %.1f m/s %.2f  %4.0f / %4.0f N          %6.2f mm      %6.2f mm      %5.1f N\n",C[c].n,V0,mu,Gi,Ga,s1*1000,s2*1000,Tm);
  }
}