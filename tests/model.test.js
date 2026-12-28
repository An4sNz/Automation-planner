"use strict";
const test=require("node:test"),assert=require("node:assert/strict"),M=require("../planner-model.js");
const p={n:"Invoices",d:"Finance",h:100,v:5,f:4,r:2,c:2000,on:true};
const x={wv:40,wf:35,wr:25,rate:20,auto:50,lic:1000,trn:1000};
test("weighted score reverses risk",()=>{assert.equal(M.score(p,x),88);assert.ok(M.score({...p,r:5},x)<88)});
test("zero weights give zero",()=>assert.equal(M.score(p,{...x,wv:0,wf:0,wr:0}),0));
test("ROI and cash flow use gross benefits and total costs",()=>{
 const r=M.calculate([p],x);assert.equal(r.hours,50);assert.equal(r.gross,12000);
 assert.equal(r.investment,3000);assert.equal(r.net,11000);assert.equal(r.roi,500);
 assert.ok(Math.abs(r.payback-3000/(11000/12))<1e-9);assert.equal(r.monthly[11],8000);
});
test("no selected pilots means no costs or returns",()=>{
 const r=M.calculate([{...p,on:false}],x);assert.equal(r.investment,0);assert.equal(r.annualCost,0);assert.equal(r.roi,null);assert.equal(r.payback,null);assert.ok(r.monthly.every(v=>v===0));
});
test("negative net savings has no payback",()=>assert.equal(M.calculate([p],{...x,rate:0}).payback,null));
test("zero cost does not invent ROI",()=>assert.equal(M.calculate([{...p,c:0}],{...x,trn:0,lic:0}).roi,null));
test("input limits are enforced",()=>{const r=M.calculate([{...p,h:-50,c:-50}],{...x,rate:-2,auto:150});assert.equal(r.hours,0);assert.equal(r.gross,0);assert.equal(r.investment,1000);assert.equal(M.cleanInputs({...x,auto:999}).auto,100)});
test("sensitivity includes base case and bounds",()=>{const s=M.sensitivity([p],x);assert.equal(s.length,9);assert.equal(s[4].net,11000);assert.ok(M.sensitivity([p],{...x,auto:98}).every(r=>r.auto<=100))});
test("CSV escapes quotes, preserves numbers, blocks formula injection",()=>{const s=M.csv([['=1+1','a"b',-2,'  @evil','line\nbreak']]);assert.ok(s.includes('"\'=1+1"'));assert.ok(s.includes('"a""b"'));assert.ok(s.includes(',-2,'));assert.ok(s.includes('"\'  @evil"'));assert.ok(s.includes('"line\nbreak"'))});

test("selected builds plus one shared training budget exclude recurring costs",()=>{
 const rows=[6000,3500,2500,9000].map((c,i)=>({...p,c,on:i!==3}));
 const inputs={...x,trn:2000,lic:3000};
 const r=M.calculate(rows,inputs);
 assert.deepEqual(r.pilots.map(row=>row.c),[6000,3500,2500]);
 assert.equal(r.buildCost,12000);
 assert.equal(r.training,2000);
 assert.equal(r.investment,14000);
 assert.equal(r.totalCost,23000);
 const changed=M.calculate(rows,{...inputs,lic:5000});
 assert.equal(changed.investment,r.investment);
 assert.equal(changed.net,r.net-2000);
 rows[0].c=7000.25;
 rows[1].on=false;
 assert.equal(M.calculate(rows,{...inputs,trn:500}).investment,10000.25);
});

test("breakdown uses normalized costs and excludes all budgets without pilots",()=>{
 const rows=[{...p,c:-20},{...p,c:1000000}];
 const r=M.calculate(rows,x);
 assert.deepEqual(r.pilots.map(row=>row.c),[0,999999]);
 assert.equal(r.investment,1000999);
 assert.equal(rows[0].c,-20);
 const empty=M.calculate([],x);
 assert.deepEqual(empty.pilots,[]);
 assert.deepEqual([empty.buildCost,empty.training,empty.totalCost],[0,0,0]);
});
