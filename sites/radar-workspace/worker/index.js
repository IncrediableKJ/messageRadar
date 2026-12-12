const json=(value,status=200,extraHeaders={})=>new Response(JSON.stringify(value),{status,headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff",...extraHeaders}});
const err=(message,status)=>json({error:message},status);
const now=()=>Math.floor(Date.now()/1000);
const publicHeaders={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"};
async function dbRun(env,sql,...args){return env.DB.prepare(sql).bind(...args).run();}
async function dbGet(env,sql,...args){return env.DB.prepare(sql).bind(...args).first();}
function modeOf(url){const mode=url.searchParams.get("mode")||"live";return ["live","demo"].includes(mode)?mode:null;}
function validRPC(method,path,data){
  const url=new URL(path,"https://radar.invalid");
  if(url.origin!=="https://radar.invalid")return false;
  if(method==="GET")return !!modeOf(url)&&(/^\/api\/event\/[0-9]+$/.test(url.pathname)||url.pathname==="/api/digest");
  if(method!=="POST"||!data||typeof data!=="object"||Array.isArray(data))return false;
  if(!["live","demo"].includes(data.mode||"live"))return false;
  if(url.pathname==="/api/inbox/read")return data.id===undefined||Number.isSafeInteger(data.id)&&data.id>0;
  if((data.mode||"live")!=="live")return false;
  if(url.pathname==="/api/subscriptions")return ["nga","bluesky","mastodon","feed"].includes(data.source)&&typeof data.name==="string"&&data.name.length<=600;
  if(!Number.isSafeInteger(data.id)||data.id<1)return false;
  if(url.pathname==="/api/subscription/action")return ["pause","resume","check","verify","sync"].includes(data.action);
  if(url.pathname==="/api/nga/session")return ["authorize","check","disconnect"].includes(data.action);
  return false;
}
export default {async fetch(request,env){
  const url=new URL(request.url),path=url.pathname;
  try{
    if(path.startsWith("/bridge/"))return await bridge(request,env,path);
    if(path.startsWith("/central/"))return await central(request,env,path);
    if(path.startsWith("/api/")){
      if(["/api/register","/api/login"].includes(path))return await authenticate(request,env,url,path);
      const user=await identity(request,env);
      if(path==="/api/session"&&request.method==="GET")return json(user?{authenticated:true,username:user.username}:{authenticated:false});
      if(!user)return err("请先登录雷达账号",401);
      if(path==="/api/state"&&request.method==="GET"){
        const mode=modeOf(url);if(!mode)return err("无效工作区",400);
        const state=await readSnapshot(env,user.id,mode);state.account={username:user.username};return json(state);
      }
      if(path.startsWith("/api/operation/")&&request.method==="GET"){
        const id=path.split("/").pop();
        const op=await dbGet(env,"SELECT status,response,http_status,expires FROM operations WHERE id=? AND user_id=?",id,user.id);
        if(!op)return err("请求不存在",404);
        if(op.status==="done")return new Response(op.response,{status:op.http_status,headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store"}});
        if(op.status==="expired"||op.expires<now())return err("操作确认超时，请刷新查看实际结果，不要重复提交。",504);
        return json({request_id:id},202);
      }
      let data=null;
      if(request.method==="POST"){
        data=await postBody(request,url);if(!data)return err("无效请求来源",403);
        if(path==="/api/logout"){
          await dbRun(env,"DELETE FROM sessions WHERE token_hash=? AND user_id=?",user.hash,user.id);
          return json({ok:true},200,{"Set-Cookie":sessionCookie("",0)});
        }
        if(path==="/api/password"){
          const current=String(data.current||""),next=String(data.next||"");
          if(current.length>128||next.length<12||next.length>128)return err("新密码须为 12–128 位。",400);
          if(!await rate(env,"password:"+user.id,5,600))return err("尝试过于频繁",429);
          const row=await dbGet(env,"SELECT salt,password_hash FROM users WHERE id=?",user.id);
          if(!equal(await passwordHash(current,row.salt,env),row.password_hash))return err("当前密码不正确",403);
          const salt=random(),hash=await passwordHash(next,salt,env);
          await dbRun(env,"UPDATE users SET salt=?,password_hash=? WHERE id=?",salt,hash,user.id);
          await dbRun(env,"DELETE FROM sessions WHERE user_id=?",user.id);
          return issueSession(env,user);
        }
        if(path==="/api/central/enable"){
          const result=await enableCentral(env,user.id);
          return result.ok?json(result):err(result.error,result.status);
        }
        if(path==="/api/central/disable"){
          await dbRun(env,"DELETE FROM connectors WHERE user_id=? AND kind='central'",user.id);
          await dbRun(env,"UPDATE operations SET status='expired' WHERE user_id=? AND status IN ('queued','running')",user.id);
          return json({ok:true});
        }
        if(path==="/api/connector/issue"){
          if((await dbGet(env,"SELECT kind FROM connectors WHERE user_id=?",user.id))?.kind==="central")return err("请先停用平台托管再绑定个人采集端。",409);
          if(!await rate(env,"pair:"+user.id,10,3600))return err("配对次数过多",429);
          const token=random(),hash=await digest(token);
          await dbRun(env,"INSERT INTO connectors(user_id,token_hash,label,created,seen) VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET token_hash=excluded.token_hash,label=excluded.label,created=excluded.created,seen=0 WHERE connectors.kind='local'",user.id,hash,String(data.label||"我的采集端").slice(0,80),now());
          await dbRun(env,"UPDATE operations SET status='expired' WHERE user_id=? AND status IN ('queued','running')",user.id);
          return json({token,site:url.origin});
        }
        if(path==="/api/connector/revoke"){
          await dbRun(env,"DELETE FROM connectors WHERE user_id=? AND kind='local'",user.id);
          await dbRun(env,"UPDATE operations SET status='expired' WHERE user_id=? AND status IN ('queued','running')",user.id);
          return json({ok:true});
        }
        if(path==="/api/nga/session"&&data.action==="status"){
          const snap=await readSnapshot(env,user.id,"live");return json(snap.nga_session);
        }
      }
      const rpcPath=path+url.search;
      if(!validRPC(request.method,rpcPath,data))return err("无效操作",400);
      const snap=await readSnapshot(env,user.id,"live");
      if(!snap.bridge.online)return err("采集端离线，请先绑定并运行你的专属采集端。",503);
      const c=await dbGet(env,"SELECT token_hash,kind FROM connectors WHERE user_id=?",user.id);
      if(!c)return err("采集服务未连接",503);
      if(c.kind==="central"){
        if(path==="/api/nga/session"||(path==="/api/subscriptions"&&data.source==="nga"))return err("NGA 需要官方授权，平台托管暂未支持；公开来源可直接订阅。",409);
        if(path==="/api/subscriptions"&&snap.subscriptions.length>=20)return err("平台托管试运行每账号最多 20 个订阅。",409);
      }
      const count=await dbGet(env,"SELECT count(*) AS n FROM operations WHERE user_id=? AND status IN ('queued','running') AND expires>?",user.id,now());
      if(count.n>=8)return err("已有操作正在处理，请稍候",429);
      const id=crypto.randomUUID(),created=now();
      await dbRun(env,"INSERT INTO operations(id,user_id,connector_hash,method,path,data,status,created,expires) VALUES(?,?,?,?,?,?,'queued',?,?)",id,user.id,c.token_hash,request.method,rpcPath,data?JSON.stringify(data):null,created,created+75);
      return json({request_id:id},202);
    }
    const asset=ASSETS[path==="/"?"index.html":path.slice(1)];
    if(asset&&(request.method==="GET"||request.method==="HEAD")){
      const bytes=Uint8Array.from(atob(asset[1]),c=>c.charCodeAt(0));
      const headers={...publicHeaders,"Content-Type":asset[0]};if(path.endsWith(".zip"))headers["Content-Disposition"]="attachment; filename=radar-connector.zip";
      return new Response(request.method==="HEAD"?null:bytes,{headers});
    }
    return new Response("Not found",{status:404});
  }catch(e){console.warn("Radar Site request failed",e?.name||"Error");return err("服务暂不可用，请稍后刷新。",503);}
}};
