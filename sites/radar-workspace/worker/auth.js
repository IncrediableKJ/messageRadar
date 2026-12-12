const COOKIE="__Host-radar_session", SESSION_TTL=7*86400, enc=new TextEncoder();
const hex=x=>Array.from(new Uint8Array(x),v=>v.toString(16).padStart(2,"0")).join("");
const random=()=>hex(crypto.getRandomValues(new Uint8Array(32)));
async function digest(x){return hex(await crypto.subtle.digest("SHA-256",enc.encode(x)));}
async function passwordHash(password,salt,env){
  if(!env.RADAR_PASSWORD_PEPPER)throw new Error("Password secret missing");
  const hmac=await crypto.subtle.importKey("raw",enc.encode(env.RADAR_PASSWORD_PEPPER),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
  const inner=await crypto.subtle.sign("HMAC",hmac,enc.encode(password));
  const key=await crypto.subtle.importKey("raw",inner,"PBKDF2",false,["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:enc.encode(salt),iterations:100000},key,256));
}
function equal(a,b){if(typeof a!=="string"||typeof b!=="string"||a.length!==b.length)return false;let d=0;for(let i=0;i<a.length;i++)d|=a.charCodeAt(i)^b.charCodeAt(i);return d===0;}
function sessionCookie(token,ttl=SESSION_TTL){return COOKIE+"="+token+"; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age="+ttl;}
async function identity(request,env){
  const part=(request.headers.get("Cookie")||"").split(";").map(s=>s.trim()).find(s=>s.startsWith(COOKIE+"="));
  const token=part?.slice(COOKIE.length+1);if(!/^[a-f0-9]{64}$/.test(token||""))return null;
  const hash=await digest(token);
  const user=await dbGet(env,"SELECT u.id,u.username FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?",hash,now());
  return user?{...user,hash}:null;
}
async function rate(env,bucket,limit,seconds){
  const t=now(),r=await dbGet(env,"INSERT INTO rate_limits(bucket,count,expires) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=CASE WHEN expires<=? THEN 1 ELSE count+1 END,expires=CASE WHEN expires<=? THEN excluded.expires ELSE expires END RETURNING count",bucket,t+seconds,t,t);
  return r.count<=limit;
}
async function postBody(request,url,limit=32768){
  if(request.method!=="POST"||request.headers.get("X-Radar-Request")!=="1"||request.headers.get("Origin")!==url.origin||!request.headers.get("Content-Type")?.startsWith("application/json"))return null;
  const text=await request.text();if(text.length>limit)return null;
  try{const d=JSON.parse(text);return d&&typeof d==="object"&&!Array.isArray(d)?d:null;}catch{return null;}
}
async function issueSession(env,user){
  const token=random();
  await dbRun(env,"INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?)",await digest(token),user.id,now()+SESSION_TTL);
  await dbRun(env,"DELETE FROM sessions WHERE expires<=?",now());
  return json({authenticated:true,username:user.username},200,{"Set-Cookie":sessionCookie(token)});
}
async function authenticate(request,env,url,path){
  const data=await postBody(request,url,4096);if(!data)return err("无效请求",400);
  const username=typeof data.username==="string"?data.username.trim().toLowerCase():"";
  const password=typeof data.password==="string"?data.password:"";
  if(!/^[a-z0-9][a-z0-9._-]{2,31}$/.test(username)||password.length<12||password.length>128)return err("账号须为 3–32 位字母、数字或 ._-，密码至少 12 位。",400);
  const ip=request.headers.get("CF-Connecting-IP")||"unknown";
  if(!await rate(env,"auth:ip:"+await digest(ip),25,600)||!await rate(env,"auth:user:"+await digest(username),8,600))return err("尝试过于频繁，请稍后重试。",429);
  if(path==="/api/register"){
    if(!await rate(env,"register:ip:"+await digest(ip),5,3600))return err("注册次数过多，请稍后重试。",429);
    const salt=random(),hash=await passwordHash(password,salt,env),id=crypto.randomUUID();
    const result=await dbRun(env,"INSERT OR IGNORE INTO users(id,username,salt,password_hash,created) VALUES(?,?,?,?,?)",id,username,salt,hash,now());
    if(!result.meta?.changes)return err("此账号不可用，请使用其他名称。",409);
    await enableCentral(env,id);
    return issueSession(env,{id,username});
  }
  const user=await dbGet(env,"SELECT id,username,salt,password_hash FROM users WHERE username=?",username);
  const hash=await passwordHash(password,user?.salt||"dummy-radar-salt",env);
  if(!user||!equal(hash,user.password_hash))return err("账号或密码不正确。",401);
  return issueSession(env,user);
}
