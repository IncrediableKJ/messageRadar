// One backend per user; central mode never receives third-party credentials.
const CENTRAL_LIMIT=8;
async function centralStatus(env){
  const row=await dbGet(env,"SELECT seen FROM central_status WHERE id=1");
  const count=await dbGet(env,"SELECT count(*) AS n FROM connectors WHERE kind='central'");
  return {online:!!row&&now()-row.seen<45,used:count.n,capacity:CENTRAL_LIMIT};
}
async function enableCentral(env,id){
  const c=await dbGet(env,"SELECT kind FROM connectors WHERE user_id=?",id);
  if(c?.kind==="central")return {ok:true};
  if(c)return {error:"请先断开当前个人采集端，再启用平台托管。",status:409};
  const result=await dbRun(env,"INSERT OR IGNORE INTO connectors(user_id,token_hash,label,created,seen,kind) SELECT ?,?,'RADAR 平台服务',?,0,'central' WHERE (SELECT count(*) FROM connectors WHERE kind='central')<?",id,random(),now(),CENTRAL_LIMIT);
  if(!result.meta?.changes)return {error:"当前平台试运行容量已满，请稍后重试。",status:409};
  return {ok:true};
}
async function central(request,env,path){
  if(!env.RADAR_CENTRAL_KEY||!equal(request.headers.get("X-Radar-Central")||"",env.RADAR_CENTRAL_KEY))return err("Unauthorized",401);
  if(path==="/central/tenants"&&request.method==="GET"){
    await dbRun(env,"INSERT INTO central_status(id,seen) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET seen=excluded.seen",now());
    const result=await env.DB.prepare("SELECT user_id,token_hash AS generation FROM connectors WHERE kind='central' ORDER BY created LIMIT ?").bind(CENTRAL_LIMIT).all();
    return json({tenants:result.results});
  }
  if(path!=="/central/exchange"||request.method!=="POST")return err("Not found",404);
  const raw=await request.text();if(raw.length>4_500_000)return err("Payload too large",413);
  const data=JSON.parse(raw);
  if(!/^[a-f0-9-]{36}$/.test(data.user_id||"")||! /^[a-f0-9]{64}$/.test(data.generation||""))return err("Invalid tenant",400);
  const c=await dbGet(env,"SELECT user_id FROM connectors WHERE user_id=? AND token_hash=? AND kind='central'",data.user_id,data.generation);
  if(!c)return err("Tenant not enrolled",401);
  return exchangeFor(env,c,data.generation,"central",data);
}
