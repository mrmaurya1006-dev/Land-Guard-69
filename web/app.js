"use strict";
const $=id=>document.getElementById(id);
let mode="live",data=null,requestId=0,camTimer=null,camPoll=null,camId=0,simulation=true,scenario="normal",demoBusy=false,dashboard=false,apiConnected=false,refreshTimer=null;
const metricInfo={soil:{unit:"%",label:"Soil moisture",scale:100,threshold:75,color:"#489b65"},rain:{unit:"%",label:"Rain plate",scale:100,threshold:65,color:"#508bb8"},tilt:{unit:"°",label:"Slope tilt",scale:30,threshold:8,color:"#c6964a"},vibration:{unit:"",label:"Vibration",scale:10,threshold:3,color:"#9067bc"}};
const stateClass=s=>({"NORMAL":"normal","WATCH":"watch","WARNING":"warning","SENSOR FAULT":"fault"}[s]||"");
const fmt=(v,u="")=>v==null?"—":String(Number.isInteger(v)?v:Math.round(v*10)/10)+u;
const isDashboard=()=>["dashboard","analytics","connectivity","camera","alerts"].includes(location.hash.slice(1));
function route(){
  const next=isDashboard(),was=dashboard; dashboard=next;
  $("landing").hidden=next;$("dashboard").hidden=!next;
  document.querySelectorAll(".side").forEach(a=>a.classList.toggle("active",a.hash===location.hash));
  if(next){
    if(!was){refresh();if(mode==="demo"&&simulation)writeDemo();}
    requestAnimationFrame(()=>{draw();const id=location.hash.slice(1);if(id==="dashboard")window.scrollTo(0,0);else $(id)?.scrollIntoView({block:"start"});});
  }else{if(was){stopCam();window.scrollTo(0,0);}drawTerrain();if(location.hash==="#technology")requestAnimationFrame(()=>$("technology").scrollIntoView());else window.scrollTo(0,0);}
}
window.addEventListener("hashchange",route);
function setMode(m){
  mode=m;requestId++;data=null;simulation=true;scenario="normal";
  for(const [id,v] of [["liveMode","live"],["demoMode","demo"]]){$(id).classList.toggle("selected",m===v);$(id).setAttribute("aria-pressed",String(m===v));}
  $("source").textContent=m==="demo"?"SIMULATION ONLY":"LIVE HARDWARE";$("source").classList.toggle("sim",m==="demo");
  $("demoControls").hidden=m!=="demo";$("demoResult").textContent="";updateDemoControls();render(null);refresh();
  if(m==="demo")writeDemo();
}
$("liveMode").onclick=()=>{if(mode!=="live")setMode("live")};
$("demoMode").onclick=()=>{if(mode!=="demo")setMode("demo")};
function updateDemoControls(){
  document.querySelectorAll("[data-demo]").forEach(b=>{b.classList.toggle("scenario-active",b.dataset.demo===scenario);b.setAttribute("aria-pressed",String(b.dataset.demo===scenario))});
  $("autoDemo").textContent=simulation?"Pause simulation":"Resume simulation";
}
document.querySelectorAll("[data-demo]").forEach(b=>b.onclick=()=>{scenario=b.dataset.demo;updateDemoControls();writeDemo()});
$("autoDemo").onclick=()=>{simulation=!simulation;updateDemoControls();$("demoResult").textContent=simulation?"Simulation resumed.":"Simulation paused; samples will become stale after 10 seconds.";if(simulation)writeDemo()};
function random(base,delta,min=0,max=100){return Math.round(Math.max(min,Math.min(max,base+(Math.random()*2-1)*delta))*10)/10}
async function writeDemo(){
  if(!dashboard||mode!=="demo"||demoBusy)return;
  demoBusy=true;
  const selected=scenario;
  const base={normal:[34,10,1.2,0,"NORMAL"],watch:[83,15,2.4,0,"WATCH"],warning:[92,88,12.5,7,"WARNING"],fault:[null,16,2,0,"SENSOR FAULT"]}[selected];
  const p={mode:"demo",sequence:Math.floor(Date.now()%4294967295),soil:base[0]===null?null:random(base[0],3),rain:random(base[1],5),tilt:random(base[2],.5),vibration:base[3],state:base[4],rssi:Math.round(random(-62,4,-200,0)),snr:random(8.5,1,-40,40),lat:12.9716,lon:77.5946};
  try{const r=await fetch("/api/v1/telemetry",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(p)});if(!r.ok)throw Error("Rejected");if(mode==="demo"){ $("demoResult").textContent="Generated "+selected.replace("fault","sensor fault")+" sample recorded. GPS coordinates are illustrative.";await refresh();}}
  catch{if(mode==="demo")$("demoResult").textContent="Could not record simulation sample. Check the local server."}
  finally{demoBusy=false;if(mode==="demo"&&scenario!==selected)writeDemo()}
}
function setPill(id,label,kind){const x=$(id);x.textContent=label;x.className="health-pill"+(kind?" "+kind:"")}
function render(d){
  const t=d?.latest,online=d?.online===true,state=d?.status||(!apiConnected?"API OFFLINE":"WAITING FOR DATA");
  $("state").textContent=state.replaceAll("_"," ");$("banner").className="banner "+stateClass(state);
  $("stateIcon").textContent=state==="NORMAL"?"✓":state==="WARNING"||state==="WATCH"?"△":state==="SENSOR FAULT"?"!":"◌";
  $("stateReason").textContent=online?(mode==="demo"?"Simulation: "+t.reason:t.reason):!apiConnected?"Local API unavailable. Reconnect the server.":t?"Last packet is stale. Current sensor values are withheld.":"No packets received for this data source.";
  $("stateIndicator").textContent=online?mode==="demo"?"SIMULATED":"RECEIVING":t?"STALE":"OFFLINE";
  $("lastSeen").textContent=d?.age_seconds!=null?d.age_seconds.toFixed(1)+"s since last packet":"No packet received";
  for(const [key,info] of Object.entries(metricInfo)){const v=online?t?.[key]:null;$(key).textContent=fmt(v,info.unit);$(key+"Bar").style.width=Math.min(100,Math.max(0,(v??0)/info.scale*100))+"%"}
  $("seq").textContent=fmt(t?.sequence);$("rssi").textContent=fmt(t?.rssi," dBm");$("snr").textContent=fmt(t?.snr," dB");$("raw").textContent=fmt(t?.soil_raw)+" / "+fmt(t?.rain_raw);
  setPill("nodeA",mode==="demo"?(online?"Simulated":"Paused / stale"):(online?"Receiving":"Unknown"),online?"good":"bad");
  setPill("nodeB",mode==="demo"?(online?"Simulated":"Paused / stale"):(online?"Delivering":"Unknown"),online?"good":"bad");
  const gps=t?.lat!=null&&t?.lon!=null;
  $("gps").textContent=gps?t.lat.toFixed(5)+", "+t.lon.toFixed(5):"No GPS fix";
  setPill("gpsStatus",gps?(mode==="demo"?"Simulated":online?"Reported fix":"Last known"):"No fix",gps?"good":"");
  $("gpsNote").textContent=gps?(mode==="demo"?"Illustrative simulation coordinates, not a field location.":online?"Reported coordinates from the last packet.":"Historical fix; the current position is unknown."):"Coordinates appear when a valid fix is received. Offline display; no external map service.";
  drawEvents();draw();$("download").disabled=!d?.history?.length;
}
function drawEvents(){
  const tb=$("eventBody"),filter=$("severity").value;
  tb.replaceChildren();
  for(const e of (data?.events||[]).filter(e=>!filter||e.severity===filter)){
    const tr=document.createElement("tr");
    const time=document.createElement("td");time.textContent=new Date(e.ts).toLocaleString();
    const state=document.createElement("td"),badge=document.createElement("span");badge.className="alert-badge "+stateClass(e.severity);badge.textContent=e.severity;state.append(badge);
    const reason=document.createElement("td");reason.textContent=e.reason;tr.append(time,state,reason);tb.append(tr);
  }
  if(!tb.children.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=3;td.textContent=filter?"No matching events.":"No recorded events.";tr.append(td);tb.append(tr)}
}
$("severity").onchange=drawEvents;
async function refresh(){
  if(!dashboard)return;
  const id=++requestId,source=mode;
  try{const r=await fetch("/api/v1/overview?mode="+source,{cache:"no-store"});if(!r.ok)throw Error("API unavailable");const result=await r.json();if(id!==requestId||mode!==source)return;apiConnected=true;data=result;$("apiHealth").textContent="Local API connected";$("apiDot").style.background="#58bd70";render(result);}
  catch{if(id!==requestId||mode!==source)return;apiConnected=false;data=null;$("apiHealth").textContent="Local API offline";$("apiDot").style.background="#d75a51";render(null)}
}
function draw(){
  const cv=$("chart"),rect=cv.getBoundingClientRect();if(!rect.width||!rect.height)return;
  const scale=Math.min(2,window.devicePixelRatio||1),w=rect.width,h=rect.height;cv.width=w*scale;cv.height=h*scale;
  const ctx=cv.getContext("2d");ctx.scale(scale,scale);
  const k=$("metric").value,info=metricInfo[k],records=data?.history||[],values=records.map(x=>x[k]);
  const max=k==="rain"||k==="soil"?100:Math.max(info.scale,...values.filter(v=>v!=null))*1.1;
  const left=39,right=w-13,top=15,bottom=h-30;
  ctx.font="12px system-ui";ctx.textAlign="right";ctx.fillStyle="#75877a";ctx.strokeStyle="#e2eae3";ctx.lineWidth=1;
  for(let i=0;i<=4;i++){const y=top+(bottom-top)*i/4;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText(String(Math.round(max*(1-i/4))),left-6,y+4)}
  const y=v=>bottom-(bottom-top)*v/max,x=i=>left+(right-left)*i/Math.max(1,values.length-1);
  ctx.setLineDash([4,4]);ctx.strokeStyle="#c7a45d";ctx.beginPath();ctx.moveTo(left,y(info.threshold));ctx.lineTo(right,y(info.threshold));ctx.stroke();ctx.setLineDash([]);
  if(!values.some(v=>v!=null)){ctx.textAlign="center";ctx.fillStyle="#829185";ctx.fillText("Waiting for calibrated readings", (left+right)/2,(top+bottom)/2);$("chartStatus").textContent="No calibrated readings yet.";return}
  const grad=ctx.createLinearGradient(0,top,0,bottom);grad.addColorStop(0,info.color+"46");grad.addColorStop(1,info.color+"00");
  let segments=[],seg=[];values.forEach((v,i)=>{if(v==null){if(seg.length)segments.push(seg);seg=[]}else seg.push([x(i),y(v)])});if(seg.length)segments.push(seg);
  for(const s of segments){ctx.beginPath();ctx.moveTo(s[0][0],bottom);for(const pt of s)ctx.lineTo(...pt);ctx.lineTo(s[s.length-1][0],bottom);ctx.closePath();ctx.fillStyle=grad;ctx.fill();ctx.beginPath();s.forEach((pt,i)=>i?ctx.lineTo(...pt):ctx.moveTo(...pt));ctx.strokeStyle=info.color;ctx.lineWidth=2.5;ctx.stroke();ctx.fillStyle=info.color;for(const pt of s){ctx.beginPath();ctx.arc(...pt,3,0,Math.PI*2);ctx.fill()}}
  ctx.font="11px system-ui";ctx.fillStyle="#73877a";ctx.textAlign="left";const label=r=>new Date(r.received_at).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit",second:"2-digit"});ctx.fillText(label(records[0]),left,h-8);if(records.length>1&&w>200){ctx.textAlign="right";ctx.fillText(label(records[records.length-1]),right,h-8)}
  $("chartStatus").textContent=records.length+" samples · "+(mode==="demo"?"Simulation":data.online?"Current hardware stream":"Historical / stale");
  cv.setAttribute("aria-label",info.label+" historical chart; "+records.length+" readings; latest "+fmt(values.at(-1),info.unit));
}
$("metric").onchange=draw;
$("download").onclick=()=>{
  if(!data?.history?.length)return;
  const keys=["received_at","mode","boot","sequence","soil","rain","tilt","vibration","soil_raw","rain_raw","rssi","snr","lat","lon","state","reason"];
  const cell=v=>'"'+String(v??"").replaceAll('"','""')+'"';
  const csv=keys.join(",")+"\r\n"+data.history.map(r=>keys.map(k=>cell(r[k])).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"})),a=document.createElement("a");a.href=url;a.download="landguard-"+mode+"-"+new Date().toISOString().slice(0,10)+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
function stopCam(msg="Offline"){
  camId++;clearTimeout(camTimer);clearInterval(camPoll);const img=$("camImage");img.onload=null;img.onerror=null;img.removeAttribute("src");img.hidden=true;$("camPlaceholder").hidden=false;setPill("camStatus",msg,msg==="Offline"?"":"bad");
}
$("camForm").onsubmit=e=>{
  e.preventDefault();let u;try{u=new URL($("camUrl").value);if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error()}catch{stopCam("Invalid URL");return}
  stopCam();const id=camId;setPill("camStatus","Connecting");const img=$("camImage");img.hidden=false;$("camPlaceholder").hidden=true;
  const frame=()=>{if(id!==camId)return;clearTimeout(camTimer);clearInterval(camPoll);setPill("camStatus","Image received","good")};img.onload=frame;camPoll=setInterval(()=>{if(img.naturalWidth>0)frame()},500);
  img.onerror=()=>{if(id===camId)stopCam("Camera offline")};
  camTimer=setTimeout(()=>{if(id===camId)stopCam("No frame / timeout")},20000);
  img.src=u.href;
};
$("camStop").onclick=()=>stopCam();
function drawTerrain(){
  const c=$("terrain"),r=c.getBoundingClientRect();if(!r.width||!r.height)return;
  const s=Math.min(2,devicePixelRatio||1),w=r.width,h=r.height;c.width=w*s;c.height=h*s;const g=c.getContext("2d");g.scale(s,s);
  const bg=g.createLinearGradient(0,0,w,h);bg.addColorStop(0,"#183c2a");bg.addColorStop(1,"#0b211c");g.fillStyle=bg;g.fillRect(0,0,w,h);
  const z=(x,y)=>.53*Math.exp(-((x-.62)**2*11+(y-.35)**2*18))+.39*Math.exp(-((x-.86)**2*24+(y-.68)**2*14))+.19*Math.sin(x*17+y*5)*Math.cos(y*12)+.12*Math.sin(x*32-y*15);
  const p=(x,y)=>[w*(.25+x*1.05-y*.25),h*(.20+y*.79+x*.08-z(x,y)*.55)];
  for(let j=0;j<66;j++){let y=j/65;g.beginPath();for(let i=0;i<=110;i++){let a=p(i/110,y);i?g.lineTo(...a):g.moveTo(...a)}g.strokeStyle=j%5===0?"#9dcf806e":"#5b9a6662";g.lineWidth=j%5===0?1.2:.7;g.stroke()}
  for(let i=0;i<39;i++){let x=i/38;g.beginPath();for(let j=0;j<=65;j++){let a=p(x,j/65);j?g.lineTo(...a):g.moveTo(...a)}g.strokeStyle="#4f8b5b43";g.lineWidth=.65;g.stroke()}
  for(const [x,y,label] of [[.63,.35,"FIELD NODE"],[.84,.7,"RECEIVER"]]){const [a,b]=p(x,y);g.beginPath();g.arc(a,b,15,0,Math.PI*2);g.strokeStyle="#caf49b99";g.lineWidth=1;g.stroke();g.beginPath();g.arc(a,b,5,0,Math.PI*2);g.fillStyle="#c5ef70";g.fill();g.fillStyle="#cde5bb";g.font="bold 11px system-ui";g.fillText(label,a+22,b+4)}
}
window.addEventListener("resize",()=>{if(dashboard)draw();else drawTerrain()});
setInterval(()=>{if(dashboard)refresh()},2000);
setInterval(()=>{if(dashboard&&mode==="demo"&&simulation)writeDemo()},2500);
setInterval(()=>{$("clock").textContent=new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"})},1000);
route();
