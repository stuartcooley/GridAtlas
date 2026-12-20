// Cost-optimal renewable share for a flat data center load (screening model).
// Same solar/wind shapes as the review firming calculator: 12 average days, battery cycles daily.
const fs=require('fs'),path=require('path');
const D=p=>JSON.parse(fs.readFileSync(path.join(__dirname,'..','site','data',p)));
const L=300, HRS=4, RTE=0.87;
const COST={solar:140,wind:200,batt_kwh:21,batt_kw:17}; // $/kW-yr or $/kWh-yr annualized; solar/wind unsubsidized, storage after 30% ITC
const PRICES=[60,75,90,110,130];
const WS=[0.80,0.90,1.10,1.25,1.30,1.30,1.25,1.10,0.90,0.80,0.70,0.70];
function shapes(rv){const lat=rv.lat*Math.PI/180,CF=rv.wind_cf||0;
 const DL=[15,46,75,105,135,162,198,228,258,288,318,344].map(n=>{const dec=23.44*Math.PI/180*Math.sin(2*Math.PI*(284+n)/365);return 24/Math.PI*Math.acos(Math.max(-1,Math.min(1,-Math.tan(lat)*Math.tan(dec))))});
 return [...Array(12)].map((_,m)=>{const dl=DL[m],sh=[...Array(24)].map((_,h)=>Math.max(0,Math.sin(Math.PI*(h+.5-(12-dl/2))/dl))),t=sh.reduce((a,b)=>a+b,0);
  return{pv:sh.map(x=>x*rv.ghi[m]*1.25*0.84*1.3/t),k:1.3,w:[...Array(24)].map((_,h)=>CF*WS[m]*(1+.35*Math.cos(2*Math.PI*(h-20)/24)))}})}
// per-MW shapes; pv clipped at inverter (1 MWac per MWac)
function served(sh,S,W,E){const P=E/HRS;let tot=0;for(const d of sh){let soc=E/2,sv=0;for(let rep=0;rep<2;rep++){sv=0;for(let h=0;h<24;h++){const g=Math.min(1,d.pv[h])*S+d.w[h]*W;
  if(g>=L){soc+=Math.min(g-L,P,(E-soc)/RTE)*RTE;sv+=L}else{const dd=Math.min(L-g,P,soc);soc-=dd;sv+=g+dd}}}tot+=sv/(24*L)}return tot/12}
function optimize(sh,cf,price){let best=null;const ann=8760*L;
 for(let s=0;s<=20;s++)for(let w=0;w<=(cf?12:0);w++)for(let e=0;e<=24;e++){const S=s*0.25*L,W=w*0.25*L,E=e*L;
  const f=served(sh,S,W,E),c=(S*COST.solar+W*COST.wind+E*COST.batt_kwh+E/HRS*COST.batt_kw)*1000/ann+(1-f)*price;
  if(!best||c<best.c-1e-9)best={c,f,S,W,E}}
 return best}
const U=D('utilities.json'),ix=D('reviews/index.json'),SC=D('screen.json'),cache={};
const rev=st=>{if(!(st in cache)){try{cache[st]=D('reviews/'+st+'.json')}catch(e){cache[st]=null}}return cache[st]};
const custOf=u=>SC.cust&&SC.cust[u[0]]?SC.cust[u[0]][0]:u[6];
const big=U.filter(u=>(custOf(u)||0)>=100000);console.log('100k+:',big.length);
const out=[];
for(const u of big){const st=u[2],R=rev(st);if(!R){console.log('skip',u[1],st);continue}const ids=ix.utilities[st]||[];
 let own=ids.includes(u[0]),rv=own?R.utilities[u[0]]:null;
 if(!own){for(const[s2,l2]of Object.entries(ix.utilities))if(l2.includes(u[0])){const R2=rev(s2);if(R2&&R2.utilities[u[0]]&&R2.utilities[u[0]].ghi){rv=R2.utilities[u[0]];own=true;break}}}
 if(!rv)rv=R.utilities[ids[0]];if(!rv||!rv.ghi)continue;
 const sh=shapes(rv),cf=rv.wind_cf||0;
 out.push({id:u[0],n:u[1],st,cust:custOf(u),own,res_from:own?'utility review':'state review ('+R.utilities[ids[0]].ghi_label+')',
  ghi:+(rv.ghi.reduce((a,b)=>a+b,0)/12).toFixed(2),wind_cf:cf,
  r:PRICES.map(p=>{const b=optimize(sh,cf,p);return[+(b.f*100).toFixed(1),Math.round(b.S),Math.round(b.W),Math.round(b.E),+b.c.toFixed(1)]})});
 process.stderr.write('.')}
fs.writeFileSync(path.join(__dirname,'..','site','data','re300.json'),JSON.stringify({built:'2026-12-19',load_mw:L,batt_hours:HRS,rte:RTE,cost:COST,prices:PRICES,fields:['re_pct','solar_mw','wind_mw','batt_mwh','cost_per_mwh'],utils:out}));
console.log('\n',out.length,'utilities');
for(const i of [0,1,2,3,4]){const v=out.map(o=>o.r[i][0]).sort((a,b)=>a-b);console.log(PRICES[i],'min',v[0],'med',v[v.length>>1],'max',v[v.length-1])}
