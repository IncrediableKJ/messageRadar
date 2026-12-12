"use strict";

const paths = {
  dashboard:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  radar:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/><path d="m12 12 7-7"/>',
  feed:'<path d="M4 6h16M4 12h12M4 18h16"/><circle cx="20" cy="12" r="1"/>',
  users:'<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v2M16 5a3 3 0 0 1 0 6m2 3a4 4 0 0 1 3 4v2"/>',
  inbox:'<path d="M3.5 4.5h17L22 15v4a1.5 1.5 0 0 1-1.5 1.5h-17A1.5 1.5 0 0 1 2 19v-4Z"/><path d="M2 15h6l1.5 2h5l1.5-2h6"/>',
  activity:'<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="M10 3h4l.7 3 2.1 1.2 3-.9 2 3.4-2.3 2.3v2l2.3 2.3-2 3.4-3-.9-2.1 1.2-.7 3h-4l-.7-3-2.1-1.2-3 .9-2-3.4 2.3-2.3v-2L2.2 9.7l2-3.4 3 .9L9.3 6Z" transform="translate(1 0) scale(.92)"/>',
  logout:'<path d="M10 17l5-5-5-5m5 5H3m11-8h5a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-5"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  refresh:'<path d="M20.5 9a8.5 8.5 0 1 0-.6 7M20.5 4v5h-5"/>',
  bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
  menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  arrow:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
  external:'<path d="M13 5h6v6m0-6-9 9M19 13v5a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5"/>',
  spark:'<path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5L12 2Z"/>',
  check:'<path d="m5 12 4 4L19 6"/>',
  checkcircle:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  layers:'<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5"/>',
  warning:'<path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v4m0 3v.1"/>',
  pause:'<path d="M9 5H6v14h3zM18 5h-3v14h3z"/>',
  play:'<path d="m8 5 11 7-11 7V5Z"/>',
  close:'<path d="m6 6 12 12M18 6 6 18"/>',
  chevron:'<path d="m9 6 6 6-6 6"/>',
  file:'<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
  shield:'<path d="m12 3 8 4v5c0 5-4 7.5-8 9-4-1.5-8-4-8-9V7z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
  link:'<path d="m10 13 4-4m-5 7-2 2a4 4 0 0 1-5-5l5-5a4 4 0 0 1 5 0m0 8a4 4 0 0 0 5 0l5-5a4 4 0 0 0-5-5l-2 2" transform="translate(1 1) scale(.92)"/>',
  globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  archive:'<rect x="3" y="3" width="18" height="5" rx="1.5"/><path d="M5 8v12h14V8m-9 5h4"/>',
  eye:'<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="2.8"/>',
  chart:'<path d="M4 4v16h16M8 15l4-5 4 2 5-7"/>',
  cpu:'<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M9 2v5m6-5v5M9 17v5m6-5v5M2 9h5m-5 6h5m10-6h5m-5 6h5"/>',
  message:'<path d="M20 15a2 2 0 0 1-2 2H9l-5 4V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2Z"/><path d="M8 9h8m-8 4h5"/>',
};
const icon = name => '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'+(paths[name]||paths.radar)+'</svg>';
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const safeUrl = v => { try {const u=new URL(v);return ["https:","http:"].includes(u.protocol)?esc(u.href):"";} catch {return "";} };
const routes = [
  ["overview","总览","dashboard"],["feed","信息流","feed"],["subscriptions","订阅管理","users"],
  ["inbox","消息中心","inbox"],["connections","平台授权","shield"],["monitor","运行监控","activity"],["settings","系统设置","settings"]
];
const sourceName = s => ({nga:"NGA",bluesky:"Bluesky",mastodon:"Mastodon",feed:"RSS / Atom",replay:"回放源"})[s] || s;
const kindName = s => ({reply:"回复",post:"帖子",article:"资讯",first:"首报",update:"实质补充",digest:"日报",withdraw:"撤回"})[s] || s;
const fieldName = s => ({action:"动作",entity:"对象",speech:"表达",headline:"标题",project:"项目",version:"版本",opinion:"观点"})[s] || s;
const statusName = s => ({active:"监听中",pending:"待验证",paused:"已暂停",auth_required:"待授权",accepted:"已受理",ready:"待发送",sending:"发送中",unknown:"回执未知",dead:"失败",suppressed:"已抑制",settled:"已结算"})[s] || s;
const errorName = s => ({"login_required":"平台要求登录授权","401":"平台要求登录授权","403":"平台访问受限","429":"平台触发限流","transport":"网络暂不可用","unrecognized_or_empty_listing":"列表格式或覆盖范围待核验","nga_authorization_offline":"NGA 授权服务未运行","post_not_public":"回复无法匿名确认公开性"})[s] || s;
const ngaStateName = s => ({"offline":"授权服务未启动","busy":"授权服务正在检查","disabled":"未启用","unconfirmed":"待确认会话","login_pending":"等待你登录","login_required":"需要重新登录","ready":"已确认列表可访问","listing_unrecognized":"列表格式待核验"})[s]||s;
const pageTitles = Object.fromEntries(routes.map(([id,title])=>[id,title]));
let mode = "live", state = null, page = "overview", filter = "all", query="", activeRequest=0;
let modalReturn = null;
let ngaAuthFlow = null, ngaAutoChecked = null, ngaAuthBusy = false;
const motionReady = import("/taste-motion.js");
let radarPaused = false;
const selection = {feed:null,inbox:null};
let selectedDetail = null;
let detailLoading = null;
let readerSerial = 0;
const desktopReader = () => matchMedia("(min-width: 761px)").matches;
function refreshMotion(){
  motionReady.then(m=>{
    m.refresh();
    const control=document.querySelector(".loop-pause");
    if(control){
      if(radarPaused && !control.classList.contains("is-paused"))control.click();
      const translate=()=>{
        const label=control.classList.contains("is-paused")?"播放扫描动画":"暂停扫描动画";
        control.setAttribute("aria-label",label);control.title=label;
      };
      translate();control.addEventListener("click",()=>{setTimeout(()=>{radarPaused=control.classList.contains("is-paused");translate();},0);});
    }
  }).catch(()=>{});
}
let authorized = false, authEpoch=0;
function showIcons(){document.querySelectorAll("[data-icon]").forEach(e=>{e.innerHTML=icon(e.dataset.icon);});}
function status(s, label=null){
  const cls=s==="active"||s==="accepted"?"live":s==="pending"||s==="auth_required"||s==="unknown"?"warn":s==="dead"?"bad":"neutral";
  return '<span class="status '+cls+'"><i class="dot"></i>'+esc(label||statusName(s))+'</span>';
}
function avatar(s, label=""){const c=({nga:"N",bluesky:"B",mastodon:"M",feed:"F",replay:"R"})[s]||String(label||"R").slice(0,1);return '<div class="source-avatar '+esc(s)+'">'+esc(c)+'</div>';}
const pad = n => String(n).padStart(2,"0");
const time = (n,withDate=false) => n ? new Intl.DateTimeFormat("zh-CN",{timeZone:state?.settings.timezone||"Asia/Shanghai",...(withDate?{month:"2-digit",day:"2-digit"}:{}),hour:"2-digit",minute:"2-digit",hour12:false}).format(new Date(n*1000)) : "—";
const dateFull = n => new Intl.DateTimeFormat("zh-CN",{timeZone:state?.settings.timezone||"Asia/Shanghai",year:"numeric",month:"long",day:"numeric",weekday:"long"}).format(new Date(n*1000));
const ago = n => {if(!n)return "尚未同步";let s=Math.max(0,Math.floor((state.now-n)));return s<60?"刚刚":s<3600?Math.floor(s/60)+" 分钟前":s<86400?Math.floor(s/3600)+" 小时前":Math.floor(s/86400)+" 天前";};
const btn = (label, action, iconName=null, cls="secondary", extra="")=>'<button type="button" class="'+cls+(cls==="primary"?" btn btn--primary":cls==="secondary"?" btn btn--secondary":"")+'" data-action="'+esc(action)+'" '+extra+'>'+ (iconName?icon(iconName):"")+esc(label)+'</button>';
const heading = (title,subtitle,actions="")=>'<div class="page-heading"><div><h1>'+esc(title)+'</h1><p>'+esc(subtitle)+'</p></div><div class="heading-actions">'+actions+'</div></div>';
const panel = (title,subtitle,body,action="")=>'<section class="panel"><div class="panel-head"><div><h2>'+esc(title)+'</h2>'+(subtitle?'<p>'+esc(subtitle)+'</p>':"")+'</div>'+action+'</div>'+body+'</section>';
const empty = (sym,title,description,action="",compact=false)=>'<div class="empty '+(compact?'compact':'')+'"><div class="empty-art">'+icon(sym)+'</div><strong>'+esc(title)+'</strong><p>'+esc(description)+'</p>'+action+'</div>';
const notice = (text,warn=false)=>'<div class="notice '+(warn?"warn":"")+'">'+icon(warn?"warning":"shield")+'<span>'+esc(text)+'</span></div>';
const sLabel=s=>s.user_label||s.name||s.actor||"未命名";

async function api(path, data){
  const epoch=authEpoch;
  const opts={credentials:"same-origin",cache:"no-store"};
  if(data!==undefined){opts.method="POST";opts.headers={"Content-Type":"application/json","X-Radar-Request":"1"};opts.body=JSON.stringify(data);}
  const r=await fetch(path,opts);
  let response=r;
  let body;try{body=await response.json();}catch{throw new Error("服务返回了无效数据");}
  if(response.status===202&&body.request_id){
    const operation=body.request_id;
    for(let attempt=0;attempt<75&&response.status===202;attempt++){
      await new Promise(resolve=>setTimeout(resolve,1000));
      response=await fetch("/api/operation/"+encodeURIComponent(operation),{credentials:"same-origin",cache:"no-store"});
      body=await response.json();
    }
    if(response.status===202)throw new Error("操作确认超时，请刷新状态，不要重复提交。");
  }
  if(epoch!==authEpoch)throw new Error("账号已切换");
  if(response.status===401 && !["/api/login","/api/register"].includes(path)){locked();throw new Error("会话已过期");}
  if(!response.ok)throw new Error(body.error||"操作未完成");
  return body;
}
function toast(message,error=false){
  const node=document.createElement("div");node.className="toast"+(error?" error":"");
  node.innerHTML=icon(error?"warning":"checkcircle")+'<span>'+esc(message)+'</span>';
  $("toasts").append(node);setTimeout(()=>node.remove(),4500);
}
function locked(){
  authEpoch++;authorized=false;state=null;activeRequest++;selection.feed=null;selection.inbox=null;selectedDetail=null;detailLoading=null;readerSerial++;$("main").innerHTML="";$("toasts").innerHTML="";$("app").hidden=true;$("login").hidden=false;closeModal();
}
async function unlock(){
  authEpoch++;authorized=true;$("login").hidden=true;$("app").hidden=false;
  page=routes.some(r=>"#"+r[0]===location.hash)?location.hash.slice(1):"overview";
  $("main").innerHTML='<div class="skeleton"></div><div class="skeleton section-gap"></div>';
  await refresh();
}
async function refresh(options={}){
  const currentMode=mode, seq=++activeRequest;
  $("refresh-button").classList.add("spin");
  try{
    const data=await api("/api/state?mode="+currentMode);
    if(seq!==activeRequest||currentMode!==mode)return;
    state=data;
    render(options.animate??false);
    if(options.notify)toast("已同步最新状态");
  }catch(e){
    if(seq!==activeRequest||!authorized)return;
    if(!state)$("main").innerHTML=empty("warning","采集后端暂未连接",e.message,btn("重试","refresh","refresh"),false);
    if(options.notify)toast(e.message,true);
  }finally{if(seq===activeRequest)$("refresh-button").classList.remove("spin");}
}
function renderNav(){
  $("nav").innerHTML=routes.map(([id,title,sym])=>'<a class="nav-link '+(page===id?"active":"")+'" href="#'+id+'" '+(page===id?'aria-current="page"':'')+'>'+icon(sym)+'<span>'+title+'</span>'+(id==="inbox"&&state.stats.unread?'<span class="badge">'+state.stats.unread+'</span>':"")+'</a>').join("");
  $("current-page").textContent=pageTitles[page]||"总览";$("workspace-name").textContent=state.account?.username||"我的工作区";
  document.querySelectorAll("[data-mode]").forEach(e=>e.classList.toggle("active",e.dataset.mode===mode));
  $("unread-dot").hidden=!state.stats.unread;
  $("side-health").innerHTML='<div class="status-title"><i class="dot" style="background:'+ (mode==="demo"?"#e2b976":state.healthy?"var(--action)":"#ab3f3c")+'"></i>'+ (mode==="demo"?"独立回放空间":state.healthy?"系统运行正常":"心跳待确认")+'</div><small>'+ (mode==="demo"?"合成样本 · 与生产隔离":state.heartbeat?"最近心跳 "+esc(ago(state.heartbeat)):"尚未检测到运行心跳")+'</small>';
  $("last-refresh").textContent=(mode==="demo"?"回放时间 ":"状态更新 ")+time(state.now);
}
function navTo(id){
  if(!pageTitles[id])return;
  if(page===id){closeMenu();return;}
  location.hash=id;
}
function render(animate=false){
  if(!state)return;
  const oldPause=document.querySelector(".loop-pause");if(oldPause)radarPaused=oldPause.classList.contains("is-paused");
  renderNav();
  const fn={overview,feed:feedPage,subscriptions:subsPage,inbox:inboxPage,monitor:monitorPage,settings:settingsPage,connections:connectionsPage}[page]||overview;
  const samePage=$("main").dataset.renderedPage===page;
  const previousBar=samePage?$("main").querySelector(".filter-bar"):null;
  const previousScroll=samePage?$("main").querySelector(".reader-list")?.scrollTop:0;
  const focusId=document.activeElement?.id;
  const caret=document.activeElement?.selectionStart;
  $("main").innerHTML=(state.bridge&&!state.bridge.online?'<div class="site-offline-banner">'+icon("warning")+'<span>'+esc(state.bridge.kind==="central"?"平台采集服务正在连接 · 显示最近同步数据":state.bridge.paired?"个人采集端离线 · 显示最近同步数据":"尚未启用采集 · 前往平台授权开通托管")+'</span><a href="#connections">平台授权</a></div>':"")+(mode==="demo"?'<div class="demo-banner"><div>'+icon("play")+'<span>回放空间 · 使用隔离的合成数据，订阅管理为只读</span></div>'+btn("返回实时","live","arrow","text-button")+'</div>':"")+'<div class="'+(animate?"page-enter":"")+'">'+fn()+'</div>';
  $("main").dataset.renderedPage=page;
  const newBar=$("main").querySelector(".filter-bar");
  if(previousBar&&newBar){
    for(const tab of previousBar.querySelectorAll("[data-filter]")){
      const active=tab.dataset.filter===filter;
      tab.classList.toggle("active",active);
      tab.setAttribute("aria-selected",String(active));
    }
    previousBar.querySelector("input").value=query;
    newBar.replaceWith(previousBar);
  }
  const readerList=$("main").querySelector(".reader-list");
  if(readerList&&previousScroll)readerList.scrollTop=previousScroll;
  if(focusId&&$(""+focusId)&&["filter-search"].includes(focusId)){
    $(focusId).focus();try{$(focusId).setSelectionRange(caret,caret);}catch{}
  }
  refreshMotion();
  if(page==="feed"&&desktopReader())ensureReaderDetail();
}
function metrics(cards){
  return '<div class="metrics">'+cards.map(c=>'<section class="metric"><div class="metric-label"><span>'+esc(c[0])+'</span><span class="metric-icon '+(c[4]?"amber":"")+'">'+icon(c[3])+'</span></div><div class="metric-value">'+esc(c[1])+(c[5]?'<small>'+esc(c[5])+'</small>':"")+'</div><div class="metric-note">'+esc(c[2])+'</div></section>').join("")+'</div>';
}
function radarGraphic(active, pending){
  let points=active>0?'<i class="radar-point p1"></i>'+(active>1?'<i class="radar-point p2"></i>':"")+(active>2?'<i class="radar-point p3"></i>':""):"";
  if(pending>0) points+='<i class="radar-point pending p2"></i>';
  return '<div class="scan-visual" data-m-loop aria-hidden="true"><div class="radar-stage stage"><div class="radar-sweep"></div>'+[1,2,3,4,5].map(i=>'<i class="radar-ring radar-r'+i+'"></i>').join("")+'<i class="radar-cross"></i><i class="radar-cross v"></i><i class="radar-cross d1"></i><i class="radar-cross d2"></i><i class="radar-center"></i>'+points+'<span class="radar-coordinate radar-n">N</span><span class="radar-coordinate radar-e">E</span><span class="radar-coordinate radar-s">S</span><span class="radar-coordinate radar-w">W</span></div><span class="radar-caption">SCAN INTERVAL<br><b>'+esc(state.settings.poll_seconds)+'s</b></span></div>';
}
function chart(){
  const max=Math.max(4,...state.trend.map(x=>x.count)), top=Math.ceil(max/4)*4;
  return '<div class="chart"><div class="chart-axis">'+[top,top*.75,top*.5,top*.25,0].map(x=>'<span>'+x+'</span>').join("")+'</div><div class="chart-graph"><div class="chart-grid"><i></i><i></i><i></i><i></i><i></i></div><div class="chart-bars">'+state.trend.map(x=>'<div class="bar-slot"><div class="bar-area" title="'+esc(x.date)+' · '+x.count+' 条"><div class="bar" style="--h:'+Math.round(x.count/top*100)+'%"></div></div><span class="bar-label">'+esc(x.date.slice(5).replace("-","/"))+'</span></div>').join("")+'</div></div></div><div class="chart-legend"><span><i class="dot"></i> 已受理消息</span><span>近 7 天 <b>'+state.trend.reduce((a,b)=>a+b.count,0)+'</b> 条</span></div>';
}
function shortInbox(r, isReader=false){
  const snapshot=r.snapshot||{};
  const title=r.kind==="digest"?"每日摘要 · "+(snapshot.date||""):r.kind==="withdraw"?"内容已撤回":snapshot.text||"消息记录";
  const summary=snapshot.analysis?.claims?.[0]?.value||snapshot.analysis?.unknown?.[0]|| (r.kind==="digest"?(snapshot.items?.length||0)+" 条主题内容":"查看消息详情");
  return '<button class="list-row clickable '+(isReader&&selection.inbox===r.id?"selected":"")+'" data-action="'+(isReader?"select-notice":"open-notice")+'" data-id="'+r.id+'"><div class="source-avatar">'+icon(r.kind==="update"?"spark":r.kind==="digest"?"file":"message")+'</div><div class="row-content"><div class="row-title"><span>'+esc(title)+'</span><span class="feed-kind '+(r.kind==="update"?"update":"")+'">'+esc(kindName(r.kind))+'</span>'+(!r.read_at?'<i class="unread-mark"></i>':"")+'</div><div class="row-preview">'+esc(summary)+'</div></div><div class="row-end"><span>'+esc(time(r.accepted,true))+'</span>'+icon("chevron")+'</div></button>';
}
function targetRow(s){
  return '<a href="#subscriptions" class="list-row">'+avatar(s.source)+'<div class="row-content"><div class="row-title"><span>'+esc(sLabel(s))+'</span></div><div class="row-meta">'+esc(sourceName(s.source))+' · '+esc(s.error?errorName(s.error):s.last_ok?ago(s.last_ok):"尚未同步")+'</div></div><div class="row-end">'+status(s.status)+'</div></a>';
}
function overview(){
  const active=state.subscriptions.filter(s=>s.status==="active").length;
  const pending=state.subscriptions.filter(s=>["pending","auth_required"].includes(s.status)).length;
  const daily=state.trend.at(-1)?.count||0;
  const info=[["订阅目标",state.subscriptions.length,"个",pending+" 个待核验"],["累计入库",state.stats.events,"条","公开信息及上下文"],["待分析",state.stats.jobs,"个",state.stats.jobs?"任务排队中":"队列已清空"]];
  const stats='<div class="brief-stats">'+info.map(c=>'<div class="brief-stat"><div class="metric-value">'+esc(c[1])+'<small>'+esc(c[2])+'</small></div><div class="metric-label">'+esc(c[0])+'</div><div class="metric-note">'+esc(c[3])+'</div></div>').join("")+'</div>';
  const brief='<section class="brief-card"><div class="brief-top"><h2>消息简报</h2><div class="period-tag">'+icon("clock")+'近 7 天</div></div><div class="brief-body"><div><div class="brief-number">'+daily+'<small>条</small></div><div class="brief-caption">今日受理消息</div><div class="brief-unread"><i class="dot"></i>'+state.stats.unread+' 条未读 · '+state.stats.received+' 条累计受理</div></div><div>'+chart()+'</div></div><div class="brief-divider"></div>'+stats+'</section>';
  const scan='<section class="radar-panel" data-ui-pause-host><div class="radar-panel-top"><h2>采集雷达</h2><span class="live-chip"><i class="dot"></i>'+ (mode==="demo"?"隔离回放":state.healthy?"服务在线":"心跳待确认")+'</span></div>'+
    '<div class="scan-insight"><div class="scan-insight-label">正在监听</div><div class="scan-insight-count">'+pad(active)+'<small>个</small></div><div class="scan-insight-text">'+(pending?pending+' 个目标等待核验':active?'采集任务按计划运行':'暂无启用的采集目标')+'</div></div>'+radarGraphic(active,pending)+
    '<div class="radar-panel-bottom"><span>'+state.settings.poll_seconds+' 秒轮询间隔</span>'+btn("查看来源","goto-subscriptions","arrow","text-button")+'</div></section>';
  return heading("今日雷达",dateFull(state.now)+(mode==="demo"?" · 回放日期":" · "+(state.settings.timezone==="Asia/Shanghai"?"上海时间":state.settings.timezone)),mode==="live"?btn("新增订阅","add","plus","primary"):status("neutral","回放模式"))+
    '<div class="overview-lead">'+brief+scan+'</div><div class="overview-lower">'+
    panel("最新消息","最近受理的首报与补充",state.inbox.length?'<div>'+state.inbox.slice(0,5).map(r=>shortInbox(r)).join("")+'</div>':empty("inbox","还没有消息",pending?"待核验的来源尚未开始采集。":"新信息将按采集和投递结果出现在这里。",mode==="live"?btn("体验回放","demo","play"):""),btn("查看消息","goto-inbox","arrow","text-button"))+
    panel("追踪目标","采集状态与最近成功同步",'<div class="target-list">'+(state.subscriptions.length?state.subscriptions.slice(0,5).map(targetRow).join(""):empty("radar","暂无追踪目标","添加一个信息源。","",true))+'</div><div class="source-health"><div class="health-line"><span>'+icon("activity")+' 运行心跳</span><b>'+esc(mode==="demo"?"回放空间":state.heartbeat?ago(state.heartbeat):"暂无记录")+'</b></div><div class="health-line"><span>'+icon("layers")+' 覆盖缺口</span><b>'+state.gaps.length+' 个</b></div><div class="health-line"><span>'+icon("message")+' 异常投递</span><b>'+state.failures.length+' 条</b></div><div class="health-link">'+btn("运行详情","goto-monitor","arrow","text-button")+'</div></div>',btn("管理订阅","goto-subscriptions","arrow","text-button"))+'</div>';
}
function filterBar(items){
  return '<div class="filter-bar"><div class="tabs" role="tablist">'+items.map(([id,label])=>'<button class="tab '+(filter===id?"active":"")+'" data-filter="'+id+'" role="tab" aria-selected="'+(filter===id)+'">'+esc(label)+'</button>').join("")+'</div><label class="inline-search">'+icon("search")+'<input id="filter-search" type="search" aria-label="筛选内容" placeholder="筛选当前列表" value="'+esc(query)+'"></label></div>';
}
function analysisHtml(a){
  if(!a)return '<div class="analysis-box"><div class="analysis-box-title">'+icon("clock")+' 分析待完成</div></div>';
  return '<div class="analysis-box"><div class="analysis-box-title">'+icon("spark")+' 证据分析</div><div class="claims">'+(a.claims||[]).map(c=>'<div class="claim"><strong>'+esc(fieldName(c.field))+'</strong>'+esc(c.value)+'</div>').join("")+'</div>'+((a.unknown||[]).length?'<div class="analysis-unknown">'+icon("warning")+' '+esc(a.unknown.join("；"))+'</div>':"")+'</div>';
}
function filteredFeed(){
  return state.feed.filter(r=>(filter==="all"||r.event.kind===filter)&&(!query||[r.event.text,r.event.author,r.label,r.name,sourceName(r.source),JSON.stringify(r.analysis)].join(" ").toLowerCase().includes(query.toLowerCase())));
}
function readerToolbar(list,id,type){
  const i=list.findIndex(r=>r.id===id);
  return '<div class="reader-toolbar"><span class="reader-counter">'+(i+1)+' / '+list.length+'</span><div class="heading-actions">'+
    btn("上一条","reader-step",null,"secondary",'data-type="'+type+'" data-step="-1" '+(i<=0?"disabled":""))+
    btn("下一条","reader-step",null,"secondary",'data-type="'+type+'" data-step="1" '+(i>=list.length-1?"disabled":""))+'</div></div>';
}
function evidenceRows(detail){
  const quotes=(detail?.analysis?.claims||[]).map(c=>'<div class="evidence-item"><strong>'+esc(fieldName(c.field))+' · '+esc(c.value)+'</strong><blockquote>'+esc(c.quote)+'</blockquote><small>'+esc(c.source)+'</small></div>').join("");
  const evidence=(detail?.evidence||[]).map(v=>'<div class="evidence-item"><strong>'+esc(v.event.author)+' · '+esc(kindName(v.event.kind))+'</strong><blockquote>'+esc(v.event.text)+'</blockquote><small>证据版本 '+v.revision+' · '+esc(time(v.event.published,true))+'</small></div>').join("");
  return '<div class="reader-section-title">'+icon("link")+' 结论依据</div>'+(quotes||'<div class="row-meta">暂无可引用的结论。</div>')+
    '<div class="reader-section-title">'+icon("layers")+' 上下文</div>'+(evidence||'<div class="row-meta">当前没有上下文引用。</div>');
}
function detailKey(row){
  return mode+"|"+row.id+"|"+JSON.stringify(row.analysis)+"|"+row.event.text;
}
function ensureReaderDetail(){
  const row=filteredFeed().find(r=>r.id===selection.feed);
  if(!row)return;
  const key=detailKey(row);
  if(selectedDetail?.key===key||detailLoading===key)return;
  detailLoading=key;
  const id=++readerSerial;
  api("/api/event/"+row.id+"?mode="+mode).then(detail=>{
    if(readerSerial!==id)return;
    selectedDetail={key,data:detail};detailLoading=null;
    if(page==="feed"&&selection.feed===row.id&&$("reader-evidence"))$("reader-evidence").innerHTML=evidenceRows(detail);
  }).catch(err=>{
    if(readerSerial!==id)return;detailLoading=null;
    if(page==="feed"&&$("reader-evidence"))$("reader-evidence").innerHTML='<div class="notice warn">'+esc(err.message)+'</div>';
  });
}
function feedPage(){
  const list=filteredFeed();
  if(!list.some(r=>r.id===selection.feed))selection.feed=(list.find(r=>r.event.kind==="reply")||list[0])?.id??null;
  const selected=list.find(r=>r.id===selection.feed);
  const rows=list.map(r=>{
    const e=r.event;
    return '<button class="list-row clickable '+(r.id===selection.feed?"selected":"")+'" data-action="select-event" data-id="'+r.id+'">'+avatar(r.source)+'<div class="row-content"><div class="row-title"><span>'+esc(r.label||e.author)+'</span><span class="feed-kind">'+esc(kindName(e.kind))+'</span></div><div class="row-preview">'+esc(e.text)+'</div><div class="row-meta">'+esc(sourceName(r.source))+' · '+esc(time(e.published,true))+'</div></div><div class="row-end">'+icon("chevron")+'</div></button>';
  }).join("");
  let right=empty("feed","选择一条信息","原文、分析结论和引文将在此展示。","",true);
  if(selected){
    const e=selected.event;const href=mode==="live"?safeUrl(e.link):"";
    const cached=selectedDetail?.key===detailKey(selected)?selectedDetail.data:null;
    right=readerToolbar(list,selected.id,"feed")+'<div class="reader-content"><div class="reader-kicker">'+avatar(selected.source)+'<span>'+esc(selected.label||e.author)+' · '+esc(kindName(e.kind))+'</span></div><h2>'+esc(e.text.length>60?e.text.slice(0,60)+"…":e.text)+'</h2><div class="reader-meta">'+esc(sourceName(selected.source))+' · 发布 '+esc(time(e.published,true))+' · 发现 '+esc(time(selected.seen,true))+'</div>'+
      (e.text.length>60?'<div class="detail-original">'+esc(e.text)+'</div>':"")+analysisHtml(selected.analysis)+
      '<div id="reader-evidence">'+(cached?evidenceRows(cached):'<div class="row-meta">加载原始证据…</div>')+'</div><div class="card-actions">'+(href?'<a href="'+href+'" class="secondary btn btn--secondary" target="_blank" rel="noopener noreferrer">'+icon("external")+' 查看原文</a>':"")+
      btn("展开详情","open-event","eye","text-button",'data-id="'+selected.id+'"')+'</div></div>';
  }
  return heading("信息流","浏览原文、结论与上下文证据",btn("刷新","refresh","refresh"))+
    '<section class="reader-shell">'+filterBar([["all","全部"],["reply","回复"],["post","帖子"],["article","资讯"]])+
    (rows?'<div class="reader-columns"><div class="reader-list">'+rows+'</div><div class="reader-pane">'+right+'</div></div>':empty("feed",query||filter!=="all"?"没有匹配的信息":"暂无已采集信息",query||filter!=="all"?"调整筛选条件后重试。":"来源开始监听后，新信息将在此展示。",mode==="live"?btn("查看回放","demo","play"):""))+'</section>';
}
function subsPage(){
  const add=mode==="live"&&state.bridge?.online!==false?btn("新增订阅","add","plus","primary"):"";
  return heading("订阅管理","管理追踪目标、覆盖核验与采集频率",add)+
    (state.subscriptions.some(s=>s.status==="pending")?notice("待验证的人物订阅不会开始实时采集。确认公开回复覆盖后方可启用。",true):"")+
    '<div class="subscription-grid">'+state.subscriptions.map(s=>{
      const mutable=mode==="live"&&state.bridge?.online!==false;
      let buttons=mutable?btn(s.status==="paused"?"恢复":"暂停",s.status==="paused"?"resume":"pause",s.status==="paused"?"play":"pause","secondary",'data-id="'+s.id+'"')+btn("连通检查","check","activity","secondary",'data-id="'+s.id+'"'):"";
      if(mutable&&s.source==="nga")buttons=btn(state.nga_session?.state==="ready"?"授权管理":"连接 NGA","nga-auth","shield","primary",'data-id="'+s.id+'"')+buttons;
      if(mutable&&s.status==="active")buttons+=btn("立即同步","sync","refresh","secondary",'data-id="'+s.id+'"');
      if(mutable&&s.topic==="person"&&!s.verified&&s.status!=="paused")buttons+=btn("覆盖核验","verify","shield","text-button",'data-id="'+s.id+'"');
      const authState=s.source==="nga"?'<div><span>平台授权</span><b>'+esc(ngaStateName(state.nga_session?.state||"offline"))+'</b></div>':"";
      return '<article class="subscription-card"><div class="subscription-head">'+avatar(s.source)+'<div><h3>'+esc(sLabel(s))+'</h3><p>'+esc(sourceName(s.source))+' · '+esc(s.name)+'</p></div>'+status(s.status)+'</div><div class="sub-info"><div><span>订阅类型</span><b>'+esc(s.topic==="person"?"重点作者":s.topic==="all"?"全部资讯":s.topic)+'</b></div><div><span>覆盖核验</span><b>'+esc(s.topic!=="person"?"主题源":s.verified?"已验证":"待验证")+'</b></div><div><span>通知渠道</span><b>'+esc(s.channel==="inbox"?"站内收件箱":s.channel)+'</b></div><div><span>最近成功同步</span><b>'+esc(s.last_ok?time(s.last_ok,true):"尚未同步")+'</b></div>'+authState+'</div>'+(s.error?'<div class="sub-warning">'+icon("warning")+esc(errorName(s.error))+'</div>':"")+'<div class="subscription-actions">'+buttons+'</div></article>';
    }).join("")+(mode==="live"&&state.bridge?.online!==false?'<button data-action="add" class="add-card"><div><div class="plus">'+icon("plus")+'</div><strong>添加新的追踪目标</strong><p>'+(state.bridge.kind==="central"?"Bluesky · Mastodon · RSS / Atom":"NGA · Bluesky · Mastodon · RSS / Atom")+'</p></div></button>':"")+'</div>';
}
function filteredInbox(){
  return state.inbox.filter(r=>(filter==="all"||filter==="unread"&&!r.read_at||r.kind===filter)&&(!query||JSON.stringify(r.snapshot).toLowerCase().includes(query.toLowerCase())));
}
function inboxPage(){
  const list=filteredInbox();
  if(!list.some(r=>r.id===selection.inbox))selection.inbox=list[0]?.id??null;
  const r=list.find(r=>r.id===selection.inbox);
  let right=empty("inbox","选择一条消息","首报、补充及摘要内容将在此展开。","",true);
  if(r){
    const snap=r.snapshot||{};
    right=readerToolbar(list,r.id,"inbox")+'<div class="reader-content"><div class="reader-kicker">'+esc(kindName(r.kind))+' · '+esc(r.channel)+(!r.read_at?' · <span class="unread-mark"></span> 未读':' · 已读')+'</div><h2>'+esc(snap.text|| (r.kind==="digest"?"每日摘要":r.kind==="withdraw"?"内容已撤回":"消息记录"))+'</h2><div class="reader-meta">'+esc(time(r.accepted,true))+' 受理</div>'+
      (r.kind==="digest"?digestBody([snap]):snap.analysis?analysisHtml(snap.analysis):"")+
      '<div class="card-actions">'+(!r.read_at?btn("标为已读","read-single","check","secondary",'data-id="'+r.id+'"'):"")+
      (r.obs?btn("查看当前证据","open-event","link","primary",'data-id="'+r.obs+'"'):"")+'</div></div>';
  }
  return heading("消息中心",state.stats.unread+" 条未读",btn("日报预览","digest","file")+btn("全部标为已读","read-all","check","primary",!state.stats.unread?"disabled":""))+
    '<section class="reader-shell">'+filterBar([["all","全部"],["unread","未读"],["first","首报"],["update","补充"],["digest","日报"]])+
    (list.length?'<div class="reader-columns"><div class="reader-list">'+list.map(r=>shortInbox(r,true)).join("")+'</div><div class="reader-pane">'+right+'</div></div>':empty("inbox","没有消息",filter==="unread"?"所有消息均已读。":"新消息会自动出现在此。",mode==="live"?btn("体验回放","demo","play"):""))+'</section>';
}
function makeTable(headers,rows){
  return '<div class="table-wrap"><table><thead><tr>'+headers.map(x=>'<th>'+esc(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(c=>'<tr>'+c.map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
}
function monitorPage(){
  const latency=x=>x?.p95_s==null?"—":Math.round(x.p95_s*10)/10;
  const active=state.subscriptions.filter(s=>s.status==="active").length;
  const rep={discovery:{n:0},delivery:{n:0},...state.report};
  return heading("运行监控","查看采集可用性、任务队列与延迟报告",btn("刷新","refresh","refresh"))+
  metrics([["运行心跳",mode==="demo"?"回放":state.healthy?"正常":"待确认",state.heartbeat?ago(state.heartbeat):"未记录心跳","activity",!state.healthy&&mode!=="demo"],["监听目标",active,"已启用的订阅","radar",false,"个"],["发现延迟 P95",latency(rep.discovery),rep.discovery.n+" 条有效样本","clock",false,rep.discovery.n?"秒":""],["投递延迟 P95",latency(rep.delivery),rep.delivery.n+" 条已受理样本","chart",false,rep.delivery.n?"秒":""]])+
  panel("来源状态","每个采集目标的健康信息",state.targets.length?makeTable(["平台","目标","最近成功","当前状态","异常次数"],state.targets.map(t=>[esc(sourceName(t.source)),esc(t.name),esc(time(t.last_ok,true)),t.error?status("unknown",errorName(t.error)):status(t.verified?"active":"neutral",t.verified?"覆盖已核验":t.last_ok?"来源可读":"尚未核验"),esc(t.failures)])):empty("radar","暂无采集目标","添加来源后开始记录状态。","",true))+
  '<div class="settings-grid section-gap">'+panel("投递队列","已登记通知义务的处理状态",state.queue.length?makeTable(["状态","数量","最早登记"],state.queue.map(q=>[status(q.status),esc(q.n),esc(time(q.oldest,true))])):empty("layers","队列为空","暂无待处理或已受理的投递义务。","",true))+
  panel("待处理异常","回执未知、永久拒绝与采集缺口",state.failures.length||state.gaps.length?makeTable(["类型","状态 / 原因"],[...state.failures.map(f=>[esc(kindName(f.kind)),esc(statusName(f.status)+" · "+(f.error||""))]),...state.gaps.map(g=>["覆盖缺口",esc(g.reason||"未补齐")])]):empty("checkcircle","暂无记录的异常","当前没有失败投递和持久化覆盖缺口。","",true))+'</div>';
}
function settingRow(label,description,value){
  return '<div class="setting-row"><div><strong>'+esc(label)+'</strong><small>'+esc(description)+'</small></div><div class="setting-value">'+value+'</div></div>';
}
function connectionsPage(){
  if(mode!=="live")return heading("平台授权","请在实时工作区管理自己账号的授权",btn("返回实时","live","arrow","primary"));
  const c=state.bridge||{}, sub=state.subscriptions.find(x=>x.source==="nga"), nga=state.nga_session||{};
  const central=c.kind==="central", personal=c.kind==="local";
  const serviceLabel=central?(c.online?"平台托管已在线":"已开通 · 正在等待平台服务"):personal?"个人采集端模式":"尚未开通平台采集";
  const detail=central?"平台统一运行采集、去重、分析和消息投递。你只需要在网页添加订阅，无需安装程序或保持电脑开机。":"公开来源可由平台服务自动采集，不需要在个人电脑安装采集端。";
  const mainAction=central?(c.online?btn("添加订阅","add","plus","primary"):btn("刷新状态","refresh","refresh","secondary")):!personal?btn("启用平台托管","central-enable","play","primary"):btn("停用个人采集端","revoke-connector","pause","secondary");
  const cards=[
    ["nga","NGA","需要独立官方登录授权",central?"托管授权待接入":personal&&c.online?(nga.state==="ready"?"已授权":nga.state==="login_pending"?"等待登录":"待授权"):"暂未连接",personal&&c.online?(sub?btn("管理 NGA 授权","nga-auth","shield","secondary",'data-id="'+sub.id+'"'):btn("添加 NGA 订阅","add","plus","secondary")):""],
    ["bluesky","Bluesky","公开接口 · 无需登录","支持平台采集",""],
    ["mastodon","Mastodon","批准实例公开接口 · 无需登录","支持平台采集",""],
    ["feed","RSS / Atom","批准的公开订阅源 · 无需登录","支持平台采集",""]
  ];
  return heading("平台授权","统一平台采集 · 每个雷达账号的订阅与授权独立隔离",btn("修改密码","password-dialog","shield","secondary"))+
    '<div class="connector-card central-card"><div class="connector-label">'+icon("cpu")+'<div><h2>平台托管采集</h2><p>'+esc(serviceLabel)+'</p></div>'+status(c.central?.online?"active":"pending",c.central?.online?"平台在线":"平台离线")+'</div><p>'+esc(detail)+'</p><div class="subscription-actions">'+mainAction+(central?btn("停用托管","central-disable",null,"secondary"):"")+'</div><div class="central-foot">'+icon("shield")+'<span>订阅和消息按账号隔离 · 当前试运行最多 20 个公开来源/账号</span></div></div>'+
    '<div class="platform-grid">'+cards.map(([source,title,description,label,action])=>'<section class="panel platform-card"><div class="connector-label">'+avatar(source)+'<div><h2>'+esc(title)+'</h2><p>'+esc(description)+'</p></div></div><div class="platform-status">'+status(label==="已授权"||label==="支持平台采集"?"active":"pending",label)+action+'</div>'+(source==="nga"&&central?'<p class="platform-note">NGA 尚未确认官方第三方授权接口，暂不在共享服务接收账号密码。</p>':"")+'</section>').join("")+'</div>'+
    '<details class="panel advanced-collector"><summary>高级选项 · 独立采集端（可选）</summary><p>只有需要在自己设备上完成 NGA 官方登录时，才考虑使用独立采集端。切换模式前可先停用平台托管；旧数据仍保留在原采集服务。</p><div class="subscription-actions">'+(!central?btn(personal?"重新配对":"绑定个人采集端","pair-connector","link","secondary"):"")+'<a class="secondary btn btn--secondary" href="/radar-connector.zip" download>下载独立采集端</a></div></details>';
}
async function pairDialog(){
  if(state.bridge?.paired&&!confirm("生成新配对码会断开旧采集端，是否继续？"))return;
  const r=await api("/api/connector/issue",{label:"我的专属采集端"});
  openModal("绑定专属采集端","此配对码仅属于当前雷达账号。",'<div class="nga-auth-step"><b>下载并启动采集端</b><p>解压后在 Linux 图形桌面运行 sh start.sh（需要 Python 3.12+）。</p><a class="secondary btn btn--secondary" href="/radar-connector.zip" download>下载采集端</a></div><div class="nga-auth-step"><b>输入配对码</b><p>在采集端提示时粘贴下方专用配对码。这不是 NGA 密码。请勿分享给其他人。</p><input id="pair-code" class="pair-code" readonly value="'+esc(r.token)+'"><button id="copy-pair" type="button" class="secondary">复制配对码</button></div><div class="nga-auth-step"><b>返回授权页面</b><p>配对成功后，采集端会独立保存当前账号的数据和平台会话。</p></div>',btn("完成","close"));
  $("copy-pair").addEventListener("click",async()=>{try{await navigator.clipboard.writeText($("pair-code").value);$("copy-pair").textContent="已复制";}catch{$("pair-code").select();}});
  await refresh();
}
function passwordDialog(){
  openModal("修改雷达密码","修改后会注销其他网页登录会话。",'<form id="pw-form"><label>当前密码<input name="current" type="password" required minlength="12" maxlength="128" autocomplete="current-password"></label><label>新密码<input name="next" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label><div id="pw-error" class="error-text"></div></form>',btn("取消","close")+'<button type="submit" form="pw-form" class="primary">保存密码</button>');
  $("pw-form").addEventListener("submit",async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));try{await api("/api/password",d);closeModal();toast("密码已修改");}catch(err){$("pw-error").textContent=err.message;}});
}
function settingsPage(){
  const cfg=state.settings;
  return heading("系统设置","查看后端当前生效配置与接入能力")+
    notice("此页展示服务实际配置。模型密钥、通知接收端和采集主机白名单由部署配置管理。")+
    '<div class="settings-grid">'+panel("采集与计划","服务的调度参数",settingRow("轮询间隔","重点目标默认采集周期",esc(cfg.poll_seconds)+" 秒")+settingRow("时区","消息与日报使用的时区",esc(cfg.timezone))+settingRow("日报时间","每日汇总生成时间",pad(cfg.digest_hour)+":00")+settingRow("备份保留","本机一致性快照",esc(cfg.backup_days)+" 天"))+
    panel("通知渠道","已配置的收件目的地",cfg.channels.map(c=>settingRow(c.name==="inbox"?"站内收件箱":c.name,c.type==="inbox"?"本地持久化，Web 端同步读取":esc(c.type),status("active","已配置"))).join("")+settingRow("邮箱","接收端尚未绑定",status("neutral","未启用"))+settingRow("微信","接收端尚未绑定",status("neutral","未启用")))+
    panel("分析模型","证据分析、预算与外部模型",settingRow("本地分析","规则分析与结构化证据",status("active","可用"))+(cfg.models.length?cfg.models.map(m=>settingRow(m.tier==="small"?"小模型":"大模型",m.name||"未命名",status(m.credential_ready?"active":"pending",m.credential_ready?"凭证已配置":"凭证未配置"))).join(""):settingRow("外部模型","未配置付费模型",status("neutral","未启用")))+settingRow("每日预算","配置金额上限（微单位）",esc(cfg.budget)))+
    panel("已批准来源","当前允许访问的 HTTPS 主机",'<div class="host-tags">'+cfg.allowed_hosts.map(h=>'<code>'+esc(h)+'</code>').join("")+'</div>')+'</div>'+
    '<div class="section-gap">'+panel("模型费用账本","实际 token 结算及未知费用",state.usage.length?makeTable(["日期","模型","状态","调用","输入","输出","已结算"],state.usage.map(u=>[esc(u.day),esc(u.model),esc(statusName(u.state)),esc(u.calls),esc(u.input??"—"),esc(u.output??"—"),esc(u.charged??"—")])):empty("cpu","暂无模型费用","当前使用本地分析，无外部模型账单。","",true))+'</div>';
}
function openModal(title,subtitle,body,foot="",wide=false){
  if(title!=="NGA 授权管理")stopNgaAuthPolling();
  $("modal").classList.toggle("sheet",title==="添加订阅"||title==="覆盖核验"||title==="NGA 授权管理"||(!desktopReader()&&title!=="搜索"));
  if($("modal").hidden)modalReturn=document.activeElement;
  $("modal").innerHTML='<section class="dialog '+(wide?"wide":"")+'" role="dialog" aria-modal="true" aria-label="'+esc(title)+'"><div class="dialog-header"><div><h2>'+esc(title)+'</h2><p>'+esc(subtitle)+'</p></div><button class="icon-button" data-action="close" aria-label="关闭">'+icon("close")+'</button></div><div class="dialog-body">'+body+'</div>'+(foot?'<div class="dialog-footer">'+foot+'</div>':"")+'</section>';
  $("modal").hidden=false;document.body.style.overflow="hidden";
  setTimeout(()=>{const target=$("modal").querySelector("input:not([type=checkbox]),select,button");target?.focus();},60);
}
function closeModal(){
  stopNgaAuthPolling();
  if($("modal").hidden)return;
  $("modal").hidden=true;$("modal").innerHTML="";document.body.style.overflow="";
  if(modalReturn?.isConnected)modalReturn.focus();modalReturn=null;
}
function formField(label,content,hint="",full=false){
  const existing=content.match(/ id="([^"]+)"/);
  const name=content.match(/ name="([^"]+)"/);
  const inputId=existing?.[1]||"field-"+(name?.[1]||Math.random().toString(36).slice(2,8));
  if(!existing)content=content.replace(/<(input|select|textarea)/,'<$1 id="'+inputId+'"');
  return '<div class="form-field '+(full?"full":"")+'"><label for="'+esc(inputId)+'">'+esc(label)+'</label>'+content+(hint?'<small>'+esc(hint)+'</small>':"")+'</div>';
}
function addDialog(){
  if(mode!=="live")return;
  openModal("添加订阅","选择公开信息来源，配置追踪方式。",'<form id="sub-form"><div class="form-grid">'+
    formField("信息来源",'<select name="source" id="source-select">'+(state.bridge.kind!=="central"?'<option value="nga">NGA</option>':'')+'<option value="bluesky">Bluesky</option><option value="mastodon">Mastodon</option><option value="feed">RSS / Atom</option></select>')+
    formField("名称（可选）",'<input name="label" placeholder="例如：关注的作者" maxlength="100">')+
    formField("账号或 Feed 地址",'<input name="name" id="target-input" placeholder="请输入数字 UID" required maxlength="600">','仅支持配置中允许的公网信息源。',true)+
    formField("订阅模式",'<select name="kind" id="topic-select"><option value="person">重点作者</option><option value="all">全部资讯</option><option value="keyword">关键词主题</option></select>')+
    formField("通知渠道",'<select name="channel">'+state.settings.channels.map(c=>'<option value="'+esc(c.name)+'">'+esc(c.name==="inbox"?"站内收件箱":c.name)+'</option>').join("")+'</select>')+
    '<div id="keyword-field" class="form-field full" hidden><label for="keyword-input">主题关键词</label><input id="keyword-input" name="keyword" maxlength="100" placeholder="例如：新品发布"></div></div><label class="check-row"><input type="checkbox" name="instant"> 非重点作者的匹配内容也立即推送（默认仅日报汇总）</label><div id="form-error" class="error-text" role="alert"></div></form>',
    btn("取消","close",null,"secondary")+'<button class="primary btn btn--primary" type="submit" form="sub-form">'+icon("plus")+'创建订阅</button>');
  const update=()=>{
    const source=$("source-select").value;
    const kind=$("topic-select");
    kind.options[0].disabled=source==="feed";
    if(source==="feed"&&kind.value==="person")kind.value="all";
    $("target-input").placeholder=({nga:"请输入数字 UID",bluesky:"例如 bsky.app 或 DID",mastodon:"https://实例/@用户名",feed:"https://来源/feed.xml"})[source];
    $("keyword-field").hidden=kind.value!=="keyword";
    $("keyword-field").querySelector("input").required=kind.value==="keyword";
  };
  $("source-select").addEventListener("change",update);$("topic-select").addEventListener("change",update);
  $("sub-form").addEventListener("submit",async e=>{
    e.preventDefault();let d=Object.fromEntries(new FormData(e.target));
    const button=$("modal").querySelector('button[type="submit"]');
    button.disabled=true;button.textContent="正在创建…";$("form-error").textContent="";
    try{const result=await api("/api/subscriptions",{source:d.source,name:d.name.trim(),label:d.label,topic:d.kind==="keyword"?d.keyword:d.kind,channel:d.channel,instant:d.instant==="on",mode});
      closeModal();toast(result.status==="pending"?"已创建，等待账号覆盖核验":"订阅已创建");navTo("subscriptions");await refresh();
    }catch(err){$("form-error").textContent=err.message;button.disabled=false;button.innerHTML=icon("plus")+"创建订阅";}
  });
}
function verifyDialog(id){
  const s=state.subscriptions.find(x=>x.id===id);
  if(!s)return;
  openModal("覆盖核验","为 "+sLabel(s)+" 提供两个独立确认的公开回复样本。",'<form id="verify-form">'+
    formField("第三方主帖下的回复",'<input name="third" required maxlength="1000" placeholder="公开回复链接或规范对象 ID">',"样本必须确实由该账号发布。")+
    formField("楼中楼 / 嵌套回复",'<input name="nested" required maxlength="1000" placeholder="公开回复链接或规范对象 ID">',"应独立确认其嵌套关系。")+
    '<div id="verify-error" class="error-text" role="alert"></div></form>',btn("取消","close")+ '<button type="submit" form="verify-form" class="primary">'+icon("shield")+'开始核验</button>');
  $("verify-form").addEventListener("submit",async e=>{
    e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
    const b=$("modal").querySelector('button[type="submit"]');b.disabled=true;b.textContent="正在核验…";
    try{
      const r=await api("/api/subscription/action",{id,action:"verify",mode,samples:[{ref:d.third,case:"third_party"},{ref:d.nested,case:"nested"}]});
      closeModal();toast(r.verified?"覆盖核验通过":"核验未通过，命中 "+r.matched+"/"+r.expected+" 个样本",!r.verified);await refresh();
    }catch(err){$("verify-error").textContent=err.message;b.disabled=false;b.innerHTML=icon("shield")+"开始核验";await refresh();}
  });
}
function stopNgaAuthPolling(){
  if(ngaAuthFlow)clearTimeout(ngaAuthFlow.timer);
  ngaAuthFlow=null;
}
function ngaFlowActive(flow){
  return ngaAuthFlow===flow&&flow&&mode==="live"&&!$("modal").hidden;
}
function patchNgaHtml(id,html){
  const node=$(id);
  if(node&&node.dataset.content!==html){node.innerHTML=html;node.dataset.content=html;}
}
function updateNgaAuthDialog(flow){
  if(!ngaFlowActive(flow))return;
  const session=flow.session, sub=state?.subscriptions.find(s=>s.id===flow.id);
  if(!sub)return;
  const id=flow.id;
  const ready=session.state==="ready", pending=session.state==="login_pending";
  const desktopRequired=!ready&&!session.interactive&&["offline","login_required","disabled"].includes(session.state);
  const heading=ready?"已连接 NGA":pending?"等待官方登录":desktopRequired?"需要在专属采集端登录":ngaStateName(session.state);
  patchNgaHtml("nga-auth-state",icon("shield")+'<div><strong>'+esc(heading)+'</strong><small>'+esc(ready?"已确认 NGA 作者列表可访问。":pending?"登录窗口已打开，请在该窗口完成官方登录。":"NGA 授权与雷达 Web 登录相互独立。")+'</small></div>'+status(ready?"active":"pending",ready?"已连通":"待授权"));
  let guide="", actionLabel="", operation="";
  if(ready){
    guide='<div class="nga-auth-step"><b>连接已保存</b><p>后台会复用此专属会话，NGA 会话失效时才需要重新登录。</p></div>';
    operation="check";actionLabel="检查连接";
  }else if(desktopRequired){
    guide='<div class="nga-auth-step"><b>打开官方登录窗口</b><p>点击下方按钮后，你自己设备上运行的专属采集端会打开 NGA 官方页面。只在官方页面输入 NGA 账号密码，雷达不保存 NGA 密码。请保持采集端在线。</p></div>';
    operation="authorize";actionLabel="打开 NGA 官方登录";
  }else if(pending){
    guide='<div class="nga-auth-step"><b>请使用已打开的专属浏览器</b><p>完成 NGA 官方登录后回到这里。页面自动尝试确认一次；如果尚未确认，可手动检查。请勿重复开启登录窗口。</p></div>';
    operation="check";actionLabel="已登录，检查连接";
  }else{
    guide='<div class="nga-auth-step"><b>检查现有会话</b><p>如果已有有效会话将直接使用；需要登录时，请在专属 NGA 官方窗口完成登录。</p></div>';
    operation=session.state==="busy"?"status":"authorize";actionLabel=operation==="status"?"刷新连接状态":session.interactive?"连接或打开官方登录":"检查已有连接";
  }
  guide+='<div class="nga-auth-step"><b>开始采集</b><p>已核验的订阅在连接恢复后继续运行；新订阅仍需完成覆盖核验。</p></div>';
  patchNgaHtml("nga-auth-guide",guide);
  const controls=btn(flow.pending?"处理中…":actionLabel,"nga-"+operation,operation==="status"||operation==="check"?"refresh":"shield","primary",'data-id="'+id+'" '+(flow.pending||ngaAuthBusy?"disabled":""))+
    (ready&&!sub.verified?btn("继续覆盖核验","nga-next","shield","secondary",'data-id="'+id+'"'):"");
  patchNgaHtml("nga-auth-controls",controls);
  const feedback=$("nga-auth-feedback");
  if(feedback){
    const message=flow.message||"";
    if(feedback.textContent!==message)feedback.textContent=message;
    feedback.hidden=!message;
    feedback.classList.toggle("auth-error",!!flow.error);
  }
}
function applyNgaSession(flow,current){
  if(!ngaFlowActive(flow)||!current)return;
  // A briefly occupied broker is not a change of authorization state.
  if(current.state!=="busy"||flow.session.state==="busy"){
    const changed=flow.session.state!==current.state||flow.session.interactive!==current.interactive;
    flow.session=current;state.nga_session=current;
    if(changed){flow.message="";flow.error=false;}
  }
  updateNgaAuthDialog(flow);
}
function startNgaAuthPolling(flow){
  if(!ngaFlowActive(flow))return;
  clearTimeout(flow.timer);
  flow.timer=setTimeout(async()=>{
    if(!ngaFlowActive(flow))return;
    try{
      // Serialized requests; a slow response never starts a second polling loop.
      if(!ngaAuthBusy&&!flow.pending){
        const revision=flow.revision;
        const current=await api("/api/nga/session",{id:flow.id,action:"status",mode:"live"});
        if(!ngaFlowActive(flow)||flow.revision!==revision)return;
        applyNgaSession(flow,current);
        if(current.state==="login_pending"&&current.login_finished_hint&&current.login_started_at!=null&&current.login_started_at!==ngaAutoChecked){
          ngaAutoChecked=current.login_started_at;
          await ngaAuthAction(null,flow.id,"check",true);
        }
      }
    }catch(_err){/* Silent status polling. Manual action remains available. */}
    finally{if(ngaFlowActive(flow))startNgaAuthPolling(flow);}
  },2500);
}
function ngaAuthDialog(id){
  const sub=state.subscriptions.find(s=>s.id===id);
  if(!sub||mode!=="live"||state.bridge?.online===false)return null;
  if(ngaFlowActive(ngaAuthFlow)&&ngaAuthFlow.id===id)return ngaAuthFlow;
  stopNgaAuthPolling();
  const flow={id,session:state.nga_session||{state:"offline"},timer:null,pending:false,revision:0,message:"",error:false};
  openModal("NGA 授权管理",sLabel(sub)+" · UID "+sub.actor,'<div id="nga-auth-state" class="nga-auth-status" role="status" aria-live="polite"></div><div id="nga-auth-guide"></div><div id="nga-auth-feedback" class="nga-auth-feedback" role="status" aria-live="polite" hidden></div><div id="nga-auth-controls" class="nga-auth-buttons"></div>',btn("断开授权","nga-disconnect",null,"danger-button",'data-id="'+id+'"')+btn("关闭","close"));
  ngaAuthFlow=flow;updateNgaAuthDialog(flow);startNgaAuthPolling(flow);
  return flow;
}
async function ngaAuthAction(button,id,operation,automatic=false){
  const flow=ngaAuthFlow;
  if(!ngaFlowActive(flow)||flow.id!==id||ngaAuthBusy||flow.pending)return;
  // Clicking an already pending connection must not reopen or navigate the login window.
  if(operation==="authorize"&&flow.session.state==="login_pending")return;
  if(operation==="disconnect"&&!confirm("断开专属 NGA 会话将暂停全部 NGA 监听。确定断开？"))return;
  ngaAuthBusy=true;flow.pending=true;flow.revision++;flow.message="";flow.error=false;
  if(button)button.disabled=true;
  updateNgaAuthDialog(flow);
  try{
    const r=await api("/api/nga/session",{id,action:operation,mode:"live"});
    if(!ngaFlowActive(flow))return;
    applyNgaSession(flow,r);
    if(operation==="disconnect")flow.message="已断开专属 NGA 会话。";
    else if(r.state==="ready")flow.message="连接正常，授权已确认。";
    else if(r.state==="busy")flow.message="授权服务正在处理请求，请稍候。";
    else if(operation==="status")flow.message="连接状态已更新。";
    if(operation==="check"||operation==="disconnect"||r.state==="ready")await refresh();
  }catch(err){
    if(ngaFlowActive(flow)){
      flow.message=automatic?"自动确认未完成。请在登录后手动检查连接。":err.message;
      flow.error=!automatic;
    }
  }finally{
    ngaAuthBusy=false;flow.pending=false;
    if(ngaFlowActive(flow))updateNgaAuthDialog(flow);
    else if(ngaFlowActive(ngaAuthFlow))updateNgaAuthDialog(ngaAuthFlow);
  }
}
async function eventDialog(id){
  openModal("信息详情","读取当前事件及引用证据。",'<div class="skeleton"></div>','',true);
  try{
    const detail=await api("/api/event/"+id+"?mode="+mode);
    const e=detail.event;const href=mode==="live"?safeUrl(e.link):"";
    const evidence=detail.evidence.map(v=>'<div class="evidence-item"><strong>'+esc(v.event.author)+' · '+esc(kindName(v.event.kind))+'</strong><blockquote>'+esc(v.event.text)+'</blockquote><small>证据版本 '+v.revision+' · '+esc(time(v.event.published,true))+'</small></div>').join("");
    const quotes=(detail.analysis?.claims||[]).map(c=>'<div class="evidence-item"><strong>'+esc(fieldName(c.field))+' · '+esc(c.value)+'</strong><blockquote>'+esc(c.quote)+'</blockquote><small>'+esc(c.source)+'</small></div>').join("");
    openModal("信息详情",sourceName(detail.source)+" · "+time(e.published,true),'<div class="detail-title">'+icon("file")+' 原文</div><div class="detail-original">'+esc(e.text)+'</div>'+analysisHtml(detail.analysis)+'<div class="detail-title">'+icon("link")+' 结论依据</div>'+(quotes||'<div class="row-meta">暂无可引用的分析结论。</div>')+'<div class="detail-title">'+icon("layers")+' 上下文</div>'+(evidence||'<div class="row-meta">当前没有可展示的上下文引用。</div>'),
      btn("关闭","close")+ (href?'<a class="primary" href="'+href+'" target="_blank" rel="noopener noreferrer">'+icon("external")+' 查看原文</a>':""),true);
  }catch(err){closeModal();toast(err.message,true);}
}
async function noticeDialog(id){
  const r=state.inbox.find(x=>x.id===id);if(!r)return;
  const snap=r.snapshot||{};
  const body=r.kind==="digest"?digestBody([snap]):'<div class="detail-title">'+icon("file")+' 消息内容</div><div class="detail-original">'+esc(snap.text||(r.kind==="withdraw"?"该内容已撤回":"当前快照不可用"))+'</div>'+(snap.analysis?analysisHtml(snap.analysis):"");
  openModal(kindName(r.kind)+"详情",time(r.accepted,true)+" · "+r.channel,body,btn("关闭","close")+(r.obs?btn("查看当前证据","open-event","link","primary",'data-id="'+r.obs+'"'):""),true);
  if(!r.read_at){
    try{await api("/api/inbox/read",{id,mode});await refresh();}catch(err){toast(err.message,true);}
  }
}
function digestBody(items){
  return items.length?items.map(x=>'<div class="analysis-box"><div class="analysis-box-title">'+icon("file")+' '+esc(x.date||"日报")+' · '+(x.items?.length||0)+' 条</div>'+(x.items||[]).map(i=>'<div class="evidence-item">'+esc(i.headline||i.title||i.link||JSON.stringify(i))+'</div>').join("")+((x.gaps||[]).length?'<div class="analysis-unknown">存在 '+x.gaps.length+' 个覆盖缺口</div>':"")+'</div>').join(""):empty("file","当前没有可生成的日报","新增符合订阅条件的事件后，日报将在设定时间自动汇总。","",true);
}
async function digestDialog(){
  openModal("日报预览","查看当前窗口的合并摘要，不会发送外部通知。",'<div class="skeleton"></div>');
  try{const r=await api("/api/digest?mode="+mode);openModal("日报预览","预览当前可用的摘要内容",digestBody(r),btn("关闭","close"),true);}
  catch(err){closeModal();toast(err.message,true);}
}
function searchDialog(){
  openModal("搜索", "查找当前空间中的订阅、消息与信息。",'<div class="search-large">'+icon("search")+'<input id="global-query" placeholder="输入名称、关键词或平台" aria-label="全局搜索" type="search"></div><div id="search-results" class="search-results"></div>');
  const update=()=>{
    const q=$("global-query").value.trim().toLowerCase();
    if(!q){$("search-results").innerHTML='<div class="row-meta">输入关键词开始查找。</div>';return;}
    const results=[
      ...state.subscriptions.filter(x=>JSON.stringify(x).toLowerCase().includes(q)).map(x=>["subscriptions",x.id,sLabel(x),sourceName(x.source),"users"]),
      ...state.feed.filter(x=>JSON.stringify(x.event).toLowerCase().includes(q)).map(x=>["open-event",x.id,x.event.text,kindName(x.event.kind),"feed"]),
      ...state.inbox.filter(x=>JSON.stringify(x.snapshot).toLowerCase().includes(q)).map(x=>["open-notice",x.id,x.snapshot?.text||kindName(x.kind),"消息","inbox"])
    ].slice(0,30);
    $("search-results").innerHTML=results.map(([a,id,t,label,s])=>'<button class="search-result" data-action="'+(a==="subscriptions"?"search-sub":a)+'" data-id="'+id+'">'+icon(s)+'<span>'+esc(t)+'</span><small>'+esc(label)+'</small></button>').join("")||'<div class="row-meta">没有找到匹配结果。</div>';
  };
  $("global-query").addEventListener("input",update);update();setTimeout(()=>$("global-query")?.focus(),80);
}
async function action(button){
  const a=button.dataset.action,id=Number(button.dataset.id);
  if(a.startsWith("goto-")){navTo(a.slice(5));return;}
  if(a==="close"){closeModal();return;}
  if(a==="demo"||a==="live"){await switchMode(a);return;}
  if(a==="refresh"){await refresh({notify:true});return;}
  if(a==="add"){if(!state.bridge?.online){navTo("connections");return;}addDialog();return;}
  if(a==="central-enable"){
    button.disabled=true;
    try{await api("/api/central/enable",{});toast("平台托管已开通，正在初始化");await refresh();}
    catch(err){toast(err.message,true);button.disabled=false;}return;
  }
  if(a==="central-disable"){
    if(confirm("停用平台托管将暂停后台采集。原有平台数据仍保留，重新启用可以继续。")){await api("/api/central/disable",{});toast("平台托管已停用");await refresh();}return;
  }
  if(a==="pair-connector"){await pairDialog();return;}
  if(a==="revoke-connector"){if(confirm("断开采集端？已同步的记录会保留。")){await api("/api/connector/revoke",{});toast("采集端已断开");await refresh();}return;}
  if(a==="password-dialog"){passwordDialog();return;}
  if(a==="select-event"){
    if(!desktopReader()){await eventDialog(id);return;}
    selection.feed=id;render();return;
  }
  if(a==="select-notice"){
    if(!desktopReader()){await noticeDialog(id);return;}
    selection.inbox=id;render();
    const row=state.inbox.find(r=>r.id===id);
    if(row&&!row.read_at){await api("/api/inbox/read",{id,mode});await refresh();}
    return;
  }
  if(a==="read-single"){
    await api("/api/inbox/read",{id,mode});await refresh();return;
  }
  if(a==="reader-step"){
    const type=button.dataset.type,list=type==="feed"?filteredFeed():filteredInbox();
    const current=list.findIndex(r=>r.id===selection[type]), next=list[current+Number(button.dataset.step)];
    if(next){selection[type]=next.id;render();if(type==="inbox"&&!next.read_at){await api("/api/inbox/read",{id:next.id,mode});await refresh();}}
    return;
  }
  if(a==="open-event"){closeModal();await eventDialog(id);return;}
  if(a==="open-notice"){closeModal();await noticeDialog(id);return;}
  if(a==="digest"){await digestDialog();return;}
  if(a==="verify"){verifyDialog(id);return;}
  if(a==="nga-auth"){
    const flow=ngaAuthDialog(id);
    if(flow?.session.state==="unconfirmed")await ngaAuthAction(null,id,"authorize");
    return;
  }
  if(a==="nga-next"){closeModal();verifyDialog(id);return;}
  if(["nga-authorize","nga-status","nga-check","nga-disconnect"].includes(a)){await ngaAuthAction(button,id,a.slice(4));return;}
  if(a==="search-sub"){closeModal();navTo("subscriptions");return;}
  if(a==="read-all"){
    button.disabled=true;try{await api("/api/inbox/read",{mode});toast("已标为已读");await refresh();}catch(err){toast(err.message,true);button.disabled=false;}return;
  }
  if(["pause","resume","check","sync"].includes(a)){
    button.disabled=true;
    const old=button.innerHTML;button.textContent=a==="check"?"检查中…":"处理中…";
    try{
      const r=await api("/api/subscription/action",{id,action:a,mode});
      const text=a==="check"?"来源可读 · 本次返回 "+r.items+" 条":a==="sync"?"已提交采集任务":a==="pause"?"订阅已暂停":r.status==="pending"?"已恢复至待验证":"订阅已恢复";
      toast(text);await refresh();
    }catch(err){toast(err.message,true);await refresh();if(button.isConnected){button.disabled=false;button.innerHTML=old;}}
  }
}
async function switchMode(next){
  if(mode===next)return;closeModal();mode=next;state=null;filter="all";query="";selection.feed=null;selection.inbox=null;selectedDetail=null;detailLoading=null;readerSerial++;
  $("main").innerHTML='<div class="skeleton"></div><div class="skeleton section-gap"></div>';
  await refresh({animate:true});
}
function closeMenu(){$("sidebar").classList.remove("open");$("mobile-overlay").hidden=true;$("mobile-menu").setAttribute("aria-expanded","false");}

let registerMode=false;
$("switch-auth").addEventListener("click",()=>{
  registerMode=!registerMode;$("login-error").textContent="";$("key").value="";
  $("login-submit").textContent=registerMode?"创建我的账号":"登录雷达";
  $("switch-auth").textContent=registerMode?"已有账号？返回登录":"还没有账号？立即注册";
  $("key").autocomplete=registerMode?"new-password":"current-password";
  $("login").querySelector("h1").textContent=registerMode?"创建雷达账号":"登录个人雷达";
});
$("login-form").addEventListener("submit",async e=>{
  e.preventDefault();const b=$("login-submit");b.disabled=true;$("login-error").textContent="";
  try{await api(registerMode?"/api/register":"/api/login",{username:$("username").value.trim(),password:$("key").value});$("key").value="";await unlock();if(registerMode){navTo("connections");$("switch-auth").click();}}
  catch(err){$("login-error").textContent=err.message;}finally{b.disabled=false;}
});
$("logout").addEventListener("click",async()=>{try{await api("/api/logout",{});$("key").value="";locked();}catch(e){toast(e.message,true);}});
$("refresh-button").addEventListener("click",()=>refresh({notify:true}));
$("notification-button").addEventListener("click",()=>navTo("inbox"));
$("search-button").addEventListener("click",()=>state&&searchDialog());
$("mobile-menu").addEventListener("click",()=>{$("sidebar").classList.toggle("open");$("mobile-overlay").hidden=!$("sidebar").classList.contains("open");$("mobile-menu").setAttribute("aria-expanded",String(!$("mobile-overlay").hidden));});
$("mobile-overlay").addEventListener("click",closeMenu);
$("nav").addEventListener("click",e=>{if(e.target.closest("a"))closeMenu();});
$("modal").addEventListener("click",e=>{if(e.target===$("modal"))closeModal();});
document.addEventListener("click",e=>{
  const b=e.target.closest("[data-action],[data-mode],[data-filter]");
  if(!b||b.disabled)return;
  if(b.dataset.mode){switchMode(b.dataset.mode);return;}
  if(b.dataset.filter){filter=b.dataset.filter;render();return;}
  action(b).catch(err=>toast(err.message,true));
});
document.addEventListener("input",e=>{if(e.target.id==="filter-search"){query=e.target.value;render();}});
window.addEventListener("hashchange",()=>{
  const next=location.hash.slice(1);
  if(pageTitles[next]&&next!==page){closeModal();page=next;filter="all";query="";closeMenu();window.scrollTo(0,0);render(true);}
});
document.addEventListener("keydown",e=>{
  if(e.key==="Escape"){closeModal();closeMenu();}
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"&&authorized&&state){e.preventDefault();searchDialog();}
  if(e.key==="Tab"&&!$("modal").hidden){
    const controls=[...$("modal").querySelectorAll("button:not([disabled]),input:not([disabled]),select:not([disabled]),a[href],textarea")].filter(el=>el.offsetParent!==null);
    if(controls.length){const first=controls[0],last=controls.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}
  }
});
setInterval(()=>{if(authorized&&state&&$("modal").hidden&&!document.hidden&&!document.activeElement?.matches("input,textarea,select"))refresh();},15000);
showIcons();
api("/api/session").then(s=>s.authenticated?unlock():locked()).catch(()=>locked());
