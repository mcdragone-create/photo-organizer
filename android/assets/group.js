/* 중복 판정. 행: {id,name,path,size,taken,exif,w,h,mime,mod,vid,dur} */
const Group=(()=>{
const bits=n=>{n-=n>>>1&0x55555555;n=(n&0x33333333)+(n>>>2&0x33333333);return((n+(n>>>4)&0xf0f0f0f)*0x1010101)>>>24};
const hex=(s,n)=>{const o=[];for(let i=0;i<s.length;i+=n)o.push(parseInt(s.substr(i,n),16));return o};
const parse=t=>{const p=(t||'').split(',');if(p.length<4)return null;return{h:hex(p[0],8),t:hex(p[1],2),g:hex(p[2],2),sharp:+p[3]}};
const prep=l=>{if(l.f===undefined){let lo=255,hi=0;for(const v of l.g){if(v<lo)lo=v;if(v>hi)hi=v}l.f=hi-lo<24}return l};
const ham=(a,b)=>bits(a[0]^b[0])+bits(a[1]^b[1])+bits(a[2]^b[2])+bits(a[3]^b[3]);
const diff=(a,b)=>{let s=0,m=0;for(let i=0;i<a.length;i++){const d=Math.abs(a[i]-b[i]);s+=d;if(d>m)m=d}return{mean:s/a.length,max:m}};
const isShot=p=>/screenshot|screen_?capture|스크린샷|캡처/i.test(p.path+p.name)||/png$/i.test(p.mime);
const ratio=p=>p.w&&p.h?Math.max(p.w,p.h)/Math.min(p.w,p.h):0;
/* 같은 크기끼리만 내용을 읽는다 */
const needSha=ps=>{const m=new Map();for(const p of ps)if(p.size>0){const k=p.vid+':'+p.size;(m.get(k)||m.set(k,[]).get(k)).push(p)}return[...m.values()].filter(g=>g.length>1).flat()};
const score=(p,l)=>(p.exif?1e6:0)+Math.min(9e5,p.w*p.h/100)+(l?Math.min(2000,l.sharp):0)/10+(/DCIM\/Camera/i.test(p.path)?50:0);
const best=(ps,look)=>[...ps].sort((a,b)=>score(b,look.get(b.id))-score(a,look.get(a.id))||(/\(\d+\)|copy|복사/i.test(a.name)-/\(\d+\)|copy|복사/i.test(b.name))||a.mod-b.mod||a.id-b.id)[0];
const exact=(ps,sha,look)=>{const m=new Map();for(const p of needSha(ps)){const h=sha.get(p.id);if(h)(m.get(h+p.size)||m.set(h+p.size,[]).get(h+p.size)).push(p)}return[...m.values()].filter(g=>g.length>1).map(g=>({kind:'exact',ps:g,keep:best(g,look)}))};
/* sure: 다시 저장된 같은 장면 / ask: 연사·압축본 등 사람이 볼 것 */
const judge=(a,b,x,y)=>{const h=ham(x.h,y.h);if(h>34||a.vid!==b.vid||prep(x).f||prep(y).f)return 0;const d=diff(x.g,y.g);
 if(a.vid){return Math.abs(a.dur-b.dur)<1000&&a.dur>0&&h<=14&&d.mean<=7?1:0}
 const same=Math.abs(ratio(a)-ratio(b))<.03;
 if(isShot(a)||isShot(b))return same&&h<=6&&d.mean<=1.5&&d.max<=10?1:0;
 const burst=a.exif&&b.exif&&Math.abs(a.taken-b.taken)<15000;
 if(burst&&a.w===b.w&&a.h===b.h)return d.mean<=22?1:0; /* 연사는 항상 사람이 고른다 */
 if(same&&h<=8&&d.mean<=2.5&&d.max<=14)return 2;
 if(h<=14&&d.mean<=9)return 1;
 return burst&&d.mean<=22?1:0};
/* 사람에게 물을 묶음 중 구도가 같은 것은 AI가 고른다(pick). 아니면 이유를 남긴다 */
const sharpBest=(ps,look)=>[...ps].sort((a,b)=>(b.exif?1:0)-(a.exif?1:0)||b.w*b.h-a.w*a.h||look.get(b.id).sharp-look.get(a.id).sharp||score(b)-score(a)||a.mod-b.mod||a.id-b.id)[0];
const classify=(q,look)=>{const keep=sharpBest(q,look),x=look.get(keep.id);let far=0,why='';
 for(const p of q){if(p===keep)continue;const y=look.get(p.id),h=ham(x.h,y.h),m=diff(x.g,y.g).mean;far=Math.max(far,m);
  const burst=q[0].exif&&p.exif&&Math.abs(q[0].taken-p.taken)<15000; /* 15초 안 연사는 장면이 달라도 AI가 고른다 */
  if(p.vid)why='영상';else if(isShot(p)||isShot(keep))why=why||'캡처';else if(Math.abs(ratio(p)-ratio(keep))>=.03)why=why||'비율 다름';
  else if(!(burst||m<=9&&h<=14))why=why||'장면 차이'}
 return why?{kind:'ask',ps:q,keep:best(q,look),why,far}:{kind:'pick',ps:q,keep,far}};
const near=async(ps,look,skip,tick)=>{const L=ps.filter(p=>!skip.has(p.id)&&look.get(p.id)).sort((a,b)=>a.taken-b.taken||a.id-b.id),X=L.map(p=>look.get(p.id)),used=new Uint8Array(L.length),out=[];let t=Date.now();
 for(let i=0;i<L.length;i++){if(used[i])continue;const sure=[],ask=[];const H=X[i].h,h0=H[0],h1=H[1],h2=H[2],h3=H[3];for(let j=i+1;j<L.length;j++){if(used[j])continue;const y=X[j].h;if(bits(h0^y[0])+bits(h1^y[1])+bits(h2^y[2])+bits(h3^y[3])>34)continue;const v=judge(L[i],L[j],X[i],X[j]);if(v===2)sure.push(j);else if(v)ask.push(j)}
  if(ask.length){const g=[i,...sure,...ask];g.forEach(k=>used[k]=1);const q=g.map(k=>L[k]);out.push(classify(q,look))}
  else if(sure.length){const g=[i,...sure];g.forEach(k=>used[k]=1);const q=g.map(k=>L[k]);out.push({kind:'sure',ps:q,keep:best(q,look)})}
  if(Date.now()-t>40){tick&&tick(i/L.length);await new Promise(r=>setTimeout(r));t=Date.now()}}
 return out};
return{parse,needSha,exact,near,best,judge,isShot,classify}})();
if(typeof module!=='undefined')module.exports=Group;
