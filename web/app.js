const CLASS_COLOR = {smoke:"#7c9cff", trap:"#f2c14e", molly:"#ff7a59", flash:"#8ef0c0", info:"#c79bff", concuss:"#9aa7ff", wall:"#b8c4d6", mobility:"#7ee0d2"};
const CLASS_LABEL = {smoke:"Smokes", trap:"Traps", molly:"Molly", flash:"Flashes", info:"Info", concuss:"Concuss", wall:"Walls", mobility:"Mobility"};
const ORI = {
  id:(u,v)=>[u,v], flipx:(u,v)=>[1-u,v], flipy:(u,v)=>[u,1-v], flipxy:(u,v)=>[1-u,1-v],
  rot90:(u,v)=>[v,1-u], rot270:(u,v)=>[1-v,u], rot90f:(u,v)=>[1-v,1-u], rot270f:(u,v)=>[v,u]
};
let DATA=null, T=null, C=null, state={team:null, map:null, side:"defender", classes:new Set(["smoke","trap","molly"]), showOp:false};
const $ = s => document.querySelector(s);

function toPx(x,y,map){
  const t=T[map], b=t.bounds;
  let u=(x-b.min.x)/(b.max.x-b.min.x), v=1-(y-b.min.y)/(b.max.y-b.min.y);
  [u,v]=ORI[t.ori||"id"](u,v);
  const px=(t.ax*u+t.bx)*1024, py=(t.ay*v+t.by)*1024;
  return [1024-py, px];   // images are stored in the in-game orientation
}
function classCounts(team,map,side){
  const out={};
  for(const c of Object.keys(CLASS_LABEL)){
    const v=DATA.setups[`${map}|${side}|${team}|${c}`];
    if(v) out[c]=v.reduce((s,d)=>s+d.n,0);
  }
  return out;
}
function nearestCallout(map, px, py){
  const list=(C&&C[map])||[]; let best=null, bd=1e9;
  for(const c of list){
    const dx=(c.u*1024)-px, dy=(c.v*1024)-py, d=Math.hypot(dx,dy);
    if(d<bd){bd=d;best=c;}
  }
  if(!best||bd>110) return null;
  return best.name==="Site" ? `${best.region} Site` : `${best.region} ${best.name}`;
}
function clusterSpot(map, d){
  const [px,py]=toPx(d.x,d.y,map);
  return nearestCallout(map, px, py);
}
function render(){
  const cv=$("#cv"), ctx=cv.getContext("2d");
  const map=state.map, team=state.team, side=state.side;
  const img=new Image();
  img.onload=()=>{
    ctx.clearRect(0,0,1024,1024);
    ctx.drawImage(img,0,0,1024,1024);
    // dim the map slightly so overlays read
    ctx.fillStyle="rgba(6,10,16,0.35)"; ctx.fillRect(0,0,1024,1024);
    for(const c of state.classes){
      const arr=DATA.setups[`${map}|${side}|${team}|${c}`];
      if(!arr) continue;
      arr.forEach((d,i)=>{
        if(d.share < 0.06) return;
        const [px,py]=toPx(d.x,d.y,map);
        const rad=Math.max(26, Math.min(120, Math.hypot(d.sx,d.sy)/22));
        const g=ctx.createRadialGradient(px,py,0,px,py,rad);
        const col=CLASS_COLOR[c]||"#7c9cff";
        g.addColorStop(0, col+"cc"); g.addColorStop(0.55, col+"66"); g.addColorStop(1, col+"00");
        ctx.fillStyle=g; ctx.beginPath(); ctx.arc(px,py,rad,0,Math.PI*2); ctx.fill();
        ctx.strokeStyle=col; ctx.lineWidth=2; ctx.beginPath(); ctx.arc(px,py,7,0,Math.PI*2); ctx.stroke();
        ctx.fillStyle="#e9eef7"; ctx.font="600 13px ui-sans-serif,system-ui";
        const spot=nearestCallout(map, px, py);
        const label=`${CLASS_LABEL[c]} ${Math.round(d.share*100)}%${spot?` · ${spot}`:""}`;
        const ly = py + (i % 2 === 0 ? -16 : 22);
        ctx.fillStyle="rgba(8,12,18,0.72)";
        const w=ctx.measureText(label).width;
        ctx.fillRect(px+9, ly-13, w+8, 19);
        ctx.fillStyle="#e9eef7";
        ctx.fillText(label, px+13, ly);
      });
    }
    if(state.showOp){
      for(const [key,v] of Object.entries(DATA.operator)){
        const [m,s,t,p]=key.split("|");
        if(m!==map||s!==side||t!==team) continue;
        v.holds.forEach(d=>{
          const [px,py]=toPx(d.x,d.y,map);
          ctx.strokeStyle="#ff4d6d"; ctx.lineWidth=2.5;
          ctx.beginPath(); ctx.arc(px,py,16,0,Math.PI*2); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(px-22,py); ctx.lineTo(px-8,py); ctx.moveTo(px+8,py); ctx.lineTo(px+22,py); ctx.stroke();
          ctx.fillStyle="#ffd7de"; ctx.font="600 12px ui-sans-serif,system-ui";
          ctx.fillText(`${p} ${Math.round(d.share*100)}%`, px+20, py+18);
        });
      }
    }
    legend();
  };
  img.src=`assets/maps/${map}.png`;
}
function legend(){
  const el=$("#legend"); el.innerHTML="";
  for(const c of state.classes){
    const s=document.createElement("span");
    s.innerHTML=`<i style="background:${CLASS_COLOR[c]}"></i>${CLASS_LABEL[c]}`;
    el.appendChild(s);
  }
  if(state.showOp){ const s=document.createElement("span"); s.innerHTML=`<i style="background:#ff4d6d"></i>Operator holds`; el.appendChild(s); }
}
function brief(){
  const {team,map,side}=state;
  const rounds=DATA.rounds[`${map}|${side}|${team}`]||0;
  const counts=classCounts(team,map,side);
  const total=Object.values(counts).reduce((a,b)=>a+b,0)||1;
  const ranked=Object.entries(counts).sort((a,b)=>b[1]-a[1]);
  const lines=[];
  const sideWord = side==="defender" ? "on defence" : "on attack";
  lines.push(`<p><b>${team}</b> ${sideWord} on <b>${map}</b>, from <b>${rounds}</b> ${rounds===1?"round":"rounds"} of pro data.</p>`);
  if(ranked.length){
    const [c1,n1]=ranked[0];
    lines.push(`<p>Their setup leans on <b>${CLASS_LABEL[c1].toLowerCase()}</b>: ${Math.round(100*n1/total)}% of everything they throw ${sideWord}.`+
      (ranked[1]?` ${CLASS_LABEL[ranked[1][0]]} is second at ${Math.round(100*ranked[1][1]/total)}%.`:``)+`</p>`);
  }
  const smokes=DATA.setups[`${map}|${side}|${team}|smoke`];
  if(smokes&&smokes.length){
    const spot=clusterSpot(map, smokes[0]);
    lines.push(`<p>Smoke plan: ${smokes.length} distinct setups. The most common one sits at <b>${spot||"the same spot"}</b> and covers <b>${Math.round(smokes[0].share*100)}%</b> of their smoke casts; if you see that shape in the first two rounds, it is their default.</p>`);
  }
  const traps=DATA.setups[`${map}|${side}|${team}|trap`];
  if(traps&&traps.length){
    const spot=clusterSpot(map, traps[0]);
    lines.push(`<p>Traps concentrate at <b>${spot||"one spot"}</b> for <b>${Math.round(traps[0].share*100)}%</b> of their trap casts, so that position is worth pre-aiming.</p>`);
  }
  $("#brief").innerHTML=lines.join("");
  $("#sample").textContent=`${rounds} rounds · ${total} utility casts · ${DATA.killstats[`${map}|${side}|${team}`]?.kills||0} kills in sample`;
  // operator
  const ops=Object.entries(DATA.operator).filter(([k])=>k.startsWith(`${map}|${side}|${team}|`));
  const rows=ops.map(([k,v])=>({player:k.split("|")[3],...v})).sort((a,b)=>b.kills-a.kills).slice(0,6);
  if(!rows.length){
    $("#oper").innerHTML = `<div class="sample">No Operator kills recorded for this team on this side and map.</div>`;
    return;
  }
  const body = rows.map(r=>{
    const holds=r.holds||[];
    const top=holds[0];
    let spot="", share="", read="";
    if(top){
      const [px,py]=toPx(top.x, top.y, map);
      spot = nearestCallout(map, px, py) || "unlabelled spot";
      share = Math.round(top.share*100)+"%";
      read = holds.length===1 ? "one angle" : `${holds.length} spots`;
    } else {
      read = "none";
    }
    const rate = r.kills ? Math.round(100*r.opening/r.kills) : 0;
    return `<tr><td>${r.player}</td><td class="num">${r.kills}</td><td class="num">${r.opening}</td>`+
           `<td class="num">${rate}%</td><td>${spot}${share?` <span class="pct">${share}</span>`:""}</td><td class="read">${read}</td></tr>`;
  }).join("");
  $("#oper").innerHTML = `<table class="optable"><thead><tr><th>Player</th><th class="num">Kills</th>`+
    `<th class="num">Open</th><th class="num">Rate</th><th>Top hold</th><th>Spread</th></tr></thead>`+
    `<tbody>${body}</tbody></table>`+
    `<div class="sample">Top hold is the cluster of Operator kill positions; the callout is the nearest named area.</div>`;
}
function teamsFor(map, side){
  const out=[];
  for(const [k,v] of Object.entries(DATA.rounds)){
    const [m,s,t]=k.split("|");
    if(m===map && s===side && v>0) out.push([t,v]);
  }
  return out.sort((a,b)=>b[1]-a[1]).map(d=>d[0]);
}
function refreshTeams(){
  const list=teamsFor(state.map, state.side);
  const sel=$("#team"); const prev=state.team;
  sel.innerHTML="";
  list.forEach(t=>{ const o=document.createElement("option"); o.value=t; o.textContent=t; sel.appendChild(o); });
  state.team = list.includes(prev) ? prev : (list[0]||"");
}
function fillTeams(){
  // pick the map and side with the deepest sample so the first screen is real data
  let best=[null,0];
  for(const [k,v] of Object.entries(DATA.rounds)){
    const [m,s]=k.split("|");
    if(v>best[1]) best=[[m,s],v];
  }
  const maps=[...new Set(Object.keys(DATA.rounds).map(k=>k.split("|")[0]))].sort();
  const ms=$("#map"); ms.innerHTML="";
  maps.forEach(m=>{ const o=document.createElement("option"); o.value=m; o.textContent=m; ms.appendChild(o); });
  state.map = best[0] ? best[0][0] : maps[0];
  state.side = best[0] ? best[0][1] : "defender";
  ms.value = state.map;
  [...$("#side").children].forEach(b=>b.classList.toggle("on", b.dataset.side===state.side));
  refreshTeams();
  const cs=$("#classes"); cs.innerHTML="";
  Object.keys(CLASS_LABEL).forEach(c=>{
    const b=document.createElement("button");
    b.className="chip"+(state.classes.has(c)?" on":""); b.textContent=CLASS_LABEL[c];
    b.style.background=state.classes.has(c)?CLASS_COLOR[c]:"";
    b.onclick=()=>{ state.classes.has(c)?state.classes.delete(c):state.classes.add(c);
      b.classList.toggle("on"); b.style.background=state.classes.has(c)?CLASS_COLOR[c]:""; render(); };
    cs.appendChild(b);
  });
}
async function boot(){
  const [d,t,c]=await Promise.all([fetch("data/scout.json").then(r=>r.json()), fetch("data/transforms.json").then(r=>r.json()), fetch("data/callouts.json").then(r=>r.json()).catch(()=>({}))]);
  DATA=d; T=t; C=c; fillTeams(); applyHash(); render(); brief(); coverage();
  window.addEventListener("hashchange", ()=>{ applyHash(); render(); brief(); coverage(); });
  $("#team").onchange=e=>{state.team=e.target.value; render(); brief();};
  $("#map").onchange=e=>{state.map=e.target.value; refreshTeams(); render(); brief();};
  $("#side").onclick=e=>{ if(e.target.dataset.side){ state.side=e.target.dataset.side;
    [...$("#side").children].forEach(b=>b.classList.toggle("on", b.dataset.side===state.side)); refreshTeams(); render(); brief(); } };
  $("#opToggle").onchange=e=>{ state.showOp=e.target.checked; render(); };
}
function applyHash(){
  // deep link: #team=..&map=..&side=..&classes=smoke,trap&op=1 - also what the demo capture uses
  const h=new URLSearchParams(location.hash.replace(/^#/,""));
  if(h.get("map")){ state.map=h.get("map"); $("#map").value=state.map; }
  const SIDES={attack:"attacker",attacker:"attacker",defence:"defender",defense:"defender",defender:"defender"};
  if(h.get("side")){ state.side=SIDES[h.get("side").toLowerCase()]||state.side;
    [...$("#side").children].forEach(b=>b.classList.toggle("on", b.dataset.side===state.side)); refreshTeams(); }
  if(h.get("team")){ const ts=$("#team"); if([...ts.options].some(o=>o.value===h.get("team"))){ state.team=h.get("team"); ts.value=state.team; } }
  if(h.get("classes")){ state.classes=new Set(h.get("classes").split(",").filter(Boolean));
    [...$("#classes").children].forEach(b=>{ const c=Object.keys(CLASS_LABEL).find(k=>CLASS_LABEL[k]===b.textContent);
      const on=state.classes.has(c); b.classList.toggle("on",on); b.style.background=on?CLASS_COLOR[c]:""; }); }
  if(h.get("op")){ state.showOp=h.get("op")==="1"; $("#opToggle").checked=state.showOp; }
}

function coverage(){
  const el=$("#coverage"); if(!el) return;
  const cv=DATA&&DATA.coverage;
  if(!cv||!cv.series_total){ el.textContent=""; return; }
  el.textContent = cv.series_in>=cv.series_total
    ? `built on all ${cv.series_total} series`
    : `building: ${cv.series_in} of ${cv.series_total} series - reload for more`;
  el.classList.toggle("partial", cv.series_in<cv.series_total);
}
boot();
