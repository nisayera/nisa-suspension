#include "host.cpp"
#include "WebServer.h"
#include "../fahrwerk_logger/fahrwerk_logger.ino"
#include <random>
bool hostRun(double);
static std::vector<float> MV,MH; static double Tb=0; static double ZV=1234,ZH=77; static bool ab[2]={true,true};
static double weg(const std::vector<float>&m,double us){ double k=(us-Tb)/200.0; if(k<0||m.empty())return m.empty()?0:m[0]; size_t i=(size_t)k; if(i+1>=m.size())return m.back(); return m[i]+(m[i+1]-m[i])*(k-i);}
bool TwoWire::da(){return ab[nr];}
int TwoWire::requestFrom(int a,int n){NOW+=30+45*n;rx.clear();rp=0;if(!da()||a!=0x36||still())return 0;lesen++; for(int i=0;i<n;i++){int r=reg+i;uint8_t v=0; if(reg==0x0C){double mm=weg(nr?MV:MH,NOW);long raw=lround((nr?ZV:ZH)-mm/76.2*4096); raw=((raw%4096)+4096)%4096; v=i?raw&255:raw>>8;} else if(r==0x0B)v=0x20; else if(r==0x1A)v=64; rx.push_back(v);} return n;}
static void bewegung(double sek,int seed,double start,bool hart){ std::mt19937 g(seed); std::uniform_real_distribution<double>U(0,1); size_t n=(size_t)(sek*5000)+10; for(int c=0;c<2;c++){auto&m=c?MV:MH;double L=c?180:65,ruhe=c?35:16,x=start<0?0:start*(c?1:0.36),v=0,tH=1.5+U(g),F=0,rp=0,dt=1e-4,sk=c?1:0.36; m.assign(n,0); for(size_t i=0;i<n;i++){ for(int q=0;q<2;q++){double t=(i*2+q)*dt; double soll=t<1.0?(start<0?0:x):ruhe; if(t>tH&&t<sek-1.5){F=U(g)<.12?5.5:U(g)*3.2+.6; if(!hart)F*=.3; rp=.012; tH=t+.15+U(g)*.9;} double a=t<1.0?0:-(x-soll)*400-v*(v>0?9:14); if(rp>0){a+=F*sk*1000/.012;rp-=dt;} v+=a*dt;x+=v*dt; if(x<0){x=0;if(v<0)v=0;} if(x>L){x=L;if(v>0)v=0;}} m[i]=(float)x; } } Tb=NOW; }
static std::string ruf(const char*p,std::map<std::string,std::string>a={}){ bool fertig=false; server.a=a; server.code=0;server.body.clear();server.raw.clear();server.clen=-1; server.jobs.push_back([&]{ if(!server.h.count(p)){server.code=404;} else server.h[p](); fertig=true;}); double t0=NOW; while(!fertig){ if(!hostRun(NOW+5000))return "STROM"; if(NOW-t0>120e6){printf("ZEITUEBERSCHREITUNG %s\n",p);exit(3);} } return std::to_string(server.code)+" "+server.body; }
static void setupTask(void*){ setup(); for(;;) loop(); }
static void lade(const char*f){FILE*h=fopen(f,"rb");if(!h)return;if(fread(FL.data(),1,FL.size(),h)!=FL.size())abort();char k[32];double v;int n;if(fread(&n,4,1,h)!=1)n=0;while(n--){if(fread(k,32,1,h)!=1||fread(&v,8,1,h)!=1)abort();NVS[k]=v;}fclose(h);}
static void sichere(const char*f){FILE*h=fopen(f,"wb");fwrite(FL.data(),1,FL.size(),h);int n=NVS.size();fwrite(&n,4,1,h);for(auto&e:NVS){char k[32]={0};strncpy(k,e.first.c_str(),31);fwrite(k,32,1,h);fwrite(&e.second,8,1,h);}fclose(h);}
int main(int c,char**v){ const char*st=v[1];lade(st); srand(1); LAUT=getenv("LAUT"); SDDA=getenv("MITSD")!=nullptr; double start=getenv("LAST")?atof(getenv("LAST")):0; MV.assign(2,start);MH.assign(2,start*.36); hostTask(setupTask,"loop",1); int aufn=0; FILE*tr=fopen("/tmp/fw/wahr.txt","a");
 if(getenv("WEG"))STROMWEG=atof(getenv("WEG"))*1e6;
 double bis=NOW; bool ok=true; while(!wifiOn&&ok){ok=hostRun(bis+=1e6);if(bis>300e6){printf("startet nicht\n");return 4;}} if(ok)printf("bereit nach %.1f s, geloescht %.1f s\n",NOW/1e6,LOESCHZEIT/1e6); double hell=hostRun(NOW+1.5e6);(void)hell;
 for(int i=2;i<c&&ok;i++){ std::string b=v[i],p; auto q=b.find('=');if(q!=std::string::npos){p=b.substr(q+1);b=b.substr(0,q);} 
  if(b=="nullen")printf("nullen %s / %s\n",ruf("/zero",{{"ch","front"}}).c_str(),ruf("/zero",{{"ch","rear"}}).c_str());
  else if(b=="live")printf("live %s\n",ruf("/live").c_str()); else if(b=="files")printf("files %s\n",ruf("/files").c_str());
  else if(b=="del")printf("del %s -> %s\n",p.c_str(),ruf("/del",{{"f",p}}).c_str()); else if(b=="delall")printf("delall %s\n",ruf("/delall").c_str());
  else if(b=="cal"){auto k=p.find(',');printf("cal %s\n",ruf("/cal",{{"ch",p.substr(0,k)},{"mm",p.substr(k+1)}}).c_str());} else if(b=="reset")printf("reset %s\n",ruf("/reset",{{"ch",p}}).c_str());
  else if(b=="halt"){double mm=atof(p.c_str()),a=MV.back(),h=MH.back();MV.assign(1000,0);MH.assign(1000,0);for(int k=0;k<1000;k++){double f=.5-.5*cos(M_PI*k/999);MV[k]=a+(mm-a)*f;MH[k]=h+(mm*.36-h)*f;}Tb=NOW;ok=hostRun(NOW+.6e6);}
  else if(b=="warte")ok=hostRun(NOW+atof(p.c_str())*1e6);
  else if(b=="stoer"){Wire1.fehlerAb=NOW+atof(p.c_str())*1e6;Wire1.fehlerBis=Wire1.fehlerAb+60000;}
  else if(b=="dl"){std::string r=ruf("/dl",{{"f",p}});printf("dl %s %s laenge %ld bytes %zu\n",p.c_str(),r.c_str(),server.clen,server.raw.size());FILE*h=fopen(("/tmp/fw"+p).c_str(),"wb");fwrite(server.raw.data(),1,server.raw.size(),h);fclose(h);}
  else if(b=="fahrt"||b=="sanft"){double s=atof(p.c_str());int seed=(int)(s*7)+i+(getenv("SAAT")?atoi(getenv("SAAT")):0);bewegung(s,seed,MV.back(),b=="fahrt");double tb=Tb;std::string r=ruf("/start",{{"ms","1797966874621"}});printf("start %s %s\n",r.c_str(),currentFile);double t0=recStartMs*1000.0;std::string fn=std::string("/tmp/fw/mv")+(currentFile+1)+".f32";FILE*h=fopen(fn.c_str(),"wb");fwrite(MV.data(),4,MV.size(),h);fclose(h);fn=std::string("/tmp/fw/mh")+(currentFile+1)+".f32";h=fopen(fn.c_str(),"wb");fwrite(MH.data(),4,MH.size(),h);fclose(h);fprintf(tr,"%s %.3f\n",currentFile+1,(t0-tb)/1e6);fflush(tr);
    ok=hostRun(tb+s*.4e6); if(ok&&recording){printf("pin %s\n",ruf("/pin").c_str());ok=hostRun(tb+s*1e6);} if(ok){bool lief=recording;printf("stop %s lief noch %d verloren %u verspaetet %u schlecht %ld Dauer %.1f\n",ruf("/stop").c_str(),lief,(unsigned)droppedSamples,(unsigned)lateTicks,SCHLECHT,(NOW-t0)/1e6);}aufn++;}
  else printf("unbekannt %s\n",b.c_str()); }
 if(!ok||NOW>STROMWEG)printf("STROM WEG bei %.3f s\n",NOW/1e6); if(SDDA)for(auto&e:SDF){FILE*h=fopen(("/tmp/fw"+e.first).c_str(),"wb");fwrite(e.second.data(),1,e.second.size(),h);fclose(h);} printf("Fehlschreiber %ld\n",SCHLECHT); sichere(st); return SCHLECHT?5:0; }
