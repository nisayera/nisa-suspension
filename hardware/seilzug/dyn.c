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
  double Js[]={3.2e-7,4.5e-7}; double travel=0.180;
  printf("Fall | mu  | J      | F eingef. | Schlaff max mm (Einfedern) | Ausfedern/Topout | max Schnurkraft N\n");
  double F_in[]={3,5,8};
  for(int jm=0;jm<2;jm++)for(int im=0;im<3;im++)for(int f=0;f<3;f++)for(int c=0;c<3;c++){
    J=Js[jm];mu=(double[]){0.02,0.18,0.30}[im];
    double Fin=F_in[f],Fout=Fin*2.6; double k=(Fout-Fin)/(travel); // auf Schnurweg bezogen
    if(c==0){V0=4;TR=0.010;X0=0.045;XM=0.150;VR=2.0;}
    if(c==1){V0=6;TR=0.008;X0=0.045;XM=0.178;VR=3.0;}
    if(c==2){V0=8;TR=0.006;X0=0.0;XM=0.178;VR=4.0;}
    double meq=J/(rm*rm)+(ms+mb/3)*(rs/rm)*(rs/rm);
    double x,v;fork(0,&x,&v); double s=x,w=0; // s: aufgewickelter Schnurweg; schlaff = x-s
    double sl1=0,sl2=0,Tm=0; double xprev=x; int contact=1;
    for(double t=dt;t<0.45;t+=dt){
      fork(t,&x,&v);
      double Fs=Fout-k*s; if(Fs<0)Fs=0;
      double pull=Fs*rs/rm;                 // Kraft an der Schnur, wickelt auf (s+)
      double gap=x-s;                        // >0 schlaff
      double T=0; double K=6e4,D=4;          // Schnur steif
      if(gap<0){T=-K*gap-D*(v-w); if(T<0)T=0;}
      double N=Fs+T; double fr=mu*N*rj/rm;
      double net=pull-T; double a;
      if(fabs(w)<1e-3&&fabs(net)<fr){a=0;w=0;}
      else a=(net-(w>0?1:(w<0?-1:(net>0?1:-1)))*fr)/meq;
      w+=a*dt;s+=w*dt;
      if(gap>0){ if(v>=0&&gap>sl1)sl1=gap; if(v<0||x<=0.0001){if(gap>sl2)sl2=gap;} }
      if(T>Tm)Tm=T;
    }
    printf("%d m/s | %.2f | %.1e | %4.0f N | %6.2f | %6.2f | %5.1f\n",(int)V0,mu,J,Fin,sl1*1000,sl2*1000,Tm);
  }
}
