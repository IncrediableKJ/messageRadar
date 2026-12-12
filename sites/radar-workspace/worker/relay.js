function blankState(mode){
  const d=new Date(),trend=Array.from({length:7},(_,i)=>({date:new Date(d.getTime()-(6-i)*86400000).toISOString().slice(0,10),count:0}));
  return {mode,now:now(),stats:{events:0,received:0,unread:0,jobs:0},subscriptions:[],feed:[],inbox:[],targets:[],trend,heartbeat:null,healthy:false,queue:[],gaps:[],failures:[],usage:[],report:{},nga_session:{state:"offline",interactive:false},settings:{poll_seconds:120,timezone:"Asia/Shanghai",digest_hour:21,backup_days:7,channels:[{name:"inbox",type:"inbox"}],allowed_hosts:[],models:[],budget:0}};
}
async function readSnapshot(env,user,mode){
  const [row,c]=await Promise.all([dbGet(env,"SELECT body,updated,origin FROM snapshots WHERE user_id=? AND mode=?",user,mode),dbGet(env,"SELECT label,seen,kind FROM connectors WHERE user_id=?",user)]);
  const matching=row&&(!c||row.origin===c.kind),payload=matching?JSON.parse(row.body):blankState(mode),updated=matching?row.updated:0,age=updated?Math.max(0,now()-updated):null;
  payload.bridge={paired:!!c,online:!!c&&age!==null&&age<45&&now()-c.seen<45,updated,age,label:c?.label||null,kind:c?.kind||null};
  payload.bridge.central=await centralStatus(env);
  if(!payload.bridge.online){payload.healthy=false;payload.nga_session={state:"offline",interactive:false};}
  if(c?.kind==="central")payload.nga_session={state:"disabled",interactive:false};
  return payload;
}
async function bridge(request,env,path){
  const m=/^Bearer ([a-f0-9]{64})$/.exec(request.headers.get("Authorization")||"");
  if(!m)return err("Unauthorized",401);
  const hash=await digest(m[1]),c=await dbGet(env,"SELECT c.user_id,u.username FROM connectors c JOIN users u ON u.id=c.user_id WHERE c.token_hash=? AND c.kind='local'",hash);
  if(!c)return err("Unauthorized",401);
  if(path==="/bridge/identity"&&request.method==="GET")return json({id:c.user_id,username:c.username});
  if(path!=="/bridge/exchange"||request.method!=="POST")return err("Not found",404);
  const raw=await request.text();if(raw.length>4_500_000)return err("Payload too large",413);
  return exchangeFor(env,c,hash,"local",JSON.parse(raw));
}
async function exchangeFor(env,c,hash,kind,data){
  const stamp=now();
  for(const mode of ["live","demo"]){
    if(data.snapshots?.[mode]){
      const body=JSON.stringify(data.snapshots[mode]);if(body.length>1_500_000)return err("Snapshot too large",413);
      await dbRun(env,"INSERT INTO snapshots(user_id,mode,body,updated,origin) SELECT user_id,?,?,?,? FROM connectors WHERE user_id=? AND token_hash=? AND kind=? ON CONFLICT(user_id,mode) DO UPDATE SET body=excluded.body,updated=excluded.updated,origin=excluded.origin",mode,body,stamp,kind,c.user_id,hash,kind);
    }
  }
  await dbRun(env,"UPDATE connectors SET seen=? WHERE user_id=? AND token_hash=?",stamp,c.user_id,hash);
  if(data.result){
    const r=data.result,body=JSON.stringify(r.body??{error:"操作未完成"}),status=Number(r.status);
    if(typeof r.id!=="string"||body.length>1_500_000||!Number.isInteger(status)||status<200||status>599)return err("Invalid response",400);
    await dbRun(env,"UPDATE operations SET response=?,http_status=?,status='done' WHERE id=? AND user_id=? AND connector_hash=? AND status='running' AND EXISTS(SELECT 1 FROM connectors WHERE user_id=? AND token_hash=?)",body,status,r.id,c.user_id,hash,c.user_id,hash);
  }
  await dbRun(env,"DELETE FROM operations WHERE user_id=? AND expires<? AND status!='running'",c.user_id,stamp-120);
  await dbRun(env,"UPDATE operations SET status='expired' WHERE user_id=? AND expires<? AND status IN ('queued','running')",c.user_id,stamp);
  if(!data.accept)return json({ok:true,command:null});
  const command=await dbGet(env,"UPDATE operations SET status='running' WHERE id=(SELECT id FROM operations WHERE user_id=? AND connector_hash=? AND status='queued' AND expires>? AND EXISTS(SELECT 1 FROM connectors WHERE user_id=? AND token_hash=?) ORDER BY created,id LIMIT 1) RETURNING id,method,path,data",c.user_id,hash,stamp,c.user_id,hash);
  if(command&&command.data)command.data=JSON.parse(command.data);
  return json({ok:true,command:command||null});
}
