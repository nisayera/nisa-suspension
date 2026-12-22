const fs=require('fs'),vm=require('vm');const src=fs.readFileSync(process.env.CORE||__dirname+'/../../web/core.js','utf8');
const C=vm.runInThisContext('(()=>{'+src+';return{parseBin,processRun,analyze,advise,plan,extras,shockToWheel}})()');
const cfg={hs:200,minLen:10,minDur:20,wheel:{circ:2300,magnets:1},front:{hub:180,sag:[15,20],cal:null},rear:{hub:160,stroke:65,prog:20,sag:[25,32],spring:'coil',cal:null}};
const wahr=Object.fromEntries(fs.readFileSync('/tmp/fw/wahr.txt','utf8').trim().split('\n').map(l=>l.split(' ')).map(a=>[a[0],+a[1]]));
let schlecht=0;for(const n of process.argv.slice(2)){try{const b=fs.readFileSync('/tmp/fw/'+n),p=C.parseBin(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)),r=C.processRun(p,cfg,n);
 const V=new Float32Array(fs.readFileSync('/tmp/fw/mv'+n+'.f32').buffer.slice(0)),H=new Float32Array(fs.readFileSync('/tmp/fw/mh'+n+'.f32').buffer.slice(0)),t0=wahr[n];
 const at=(M,t)=>{const k=(t0+t)*5000,i=Math.floor(k);return i<0?M[0]:i+1>=M.length?M[M.length-1]:M[i]+(M[i+1]-M[i])*(k-i)};let ev=0,eh=0,sum=0,falsch=0;
 for(let i=0;i<r.t.length;i++){const t=r.t[i],e=Math.abs(r.ch.front.mm[i]-at(V,t)),h=Math.abs(r.ch.rear.mm[i]-C.shockToWheel(at(H,t),65,160,20));if(e>ev)ev=e;if(h>eh)eh=h;sum+=e;if(e>38)falsch++;}
 let a=null;const D=r.t[r.t.length-1];try{a=C.analyze(r,[0,D],cfg);C.advise(a,cfg);C.plan(a,cfg,{},C.extras(r,[0,D],cfg));}catch(e){a={err:e.message}}
 const ok=ev<12&&eh<12&&falsch===0&&!a.err;if(!ok)schlecht++;console.log(ok?'OK     ':'FALSCH ',n,'Dauer',D.toFixed(1),'Gabel max',ev.toFixed(2),'mittel',(sum/r.t.length).toFixed(3),'Hinterrad max',eh.toFixed(2),'falsche Umdrehung',(100*falsch/r.t.length).toFixed(1)+'%','Luecken',p.gaps,'Pins',p.pins.length,a.err||'');}catch(e){schlecht++;console.log('FEHLER ',n,e.message)}}
process.exit(schlecht?1:0);
