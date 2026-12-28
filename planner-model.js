(function(root,factory){
 if(typeof module==="object" && module.exports) module.exports=factory();
 else root.PlannerModel=factory();
})(typeof globalThis!=="undefined"?globalThis:this,function(){
 "use strict";
 const bounded=(value,min=0,max=1e9)=>Math.min(max,Math.max(min,Number.isFinite(Number(value))?Number(value):min));
 const cleanProcess=p=>({n:String(p.n??"").slice(0,200),d:String(p.d??"").slice(0,100),h:bounded(p.h,0,9999),v:bounded(p.v,1,5),f:bounded(p.f,1,5),r:bounded(p.r,1,5),c:bounded(p.c,0,999999),on:p.on===true});
 const cleanInputs=x=>({wv:bounded(x.wv,0,100),wf:bounded(x.wf,0,100),wr:bounded(x.wr,0,100),rate:bounded(x.rate),auto:bounded(x.auto,0,100),lic:bounded(x.lic),trn:bounded(x.trn)});
 function score(p,x){
  p=cleanProcess(p); x=cleanInputs(x);
  const total=x.wv+x.wf+x.wr;
  return total?Math.round((p.v*x.wv+p.f*x.wf+(6-p.r)*x.wr)/total/5*100):0;
 }
 function calculate(processes,x){
  x=cleanInputs(x);
  const pilots=processes.map(cleanProcess).filter(p=>p.on);
  const hours=pilots.reduce((sum,p)=>sum+p.h,0)*x.auto/100;
  const gross=hours*12*x.rate;
  const buildCost=pilots.reduce((sum,p)=>sum+p.c,0);
  const training=pilots.length?x.trn:0;
  const investment=buildCost+training;
  const annualCost=pilots.length?x.lic:0;
  const net=gross-annualCost;
  const totalCost=investment+3*annualCost;
  const payback=pilots.length&&net>0?investment/(net/12):null;
  const roi=totalCost>0?(gross*3-totalCost)/totalCost*100:null;
  return {pilots,buildCost,training,totalCost,hours,gross,investment,annualCost,net,payback,roi,monthly:Array.from({length:12},(_,i)=>-investment+net*(i+1)/12)};
 }
 function sensitivity(processes,x){
  x=cleanInputs(x);
  return [-10,0,10].flatMap(d=>[.8,1,1.2].map(f=>{
   const inputs={...x,auto:bounded(x.auto+d,0,100),rate:bounded(x.rate*f)};
   return {auto:inputs.auto,rate:inputs.rate,...calculate(processes,inputs)};
  }));
 }
 function csvCell(v){
  if(typeof v==="number") return Number.isFinite(v)?String(v):"";
  let s=String(v??"");
  if(/^[\s\uFEFF]*[=+\-@]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;
  return '"'+s.replace(/"/g,'""')+'"';
 }
 function csv(rows){return "\uFEFF"+rows.map(row=>row.map(csvCell).join(",")).join("\r\n")+"\r\n";}
 return {bounded,cleanProcess,cleanInputs,score,calculate,sensitivity,csv};
});
