// Private dashboard. Fail closed unless Access JWT validation is configured.
const enc = new TextEncoder();
function decode(s) {
  return Uint8Array.from(atob(s.replace(/-/g,"+").replace(/_/g,"/").padEnd(Math.ceil(s.length/4)*4,"=")), c=>c.charCodeAt(0));
}
async function authorized(request, env) {
  if (!env.ACCESS_ISSUER || !env.ACCESS_AUD || !env.ADMIN_EMAIL) return false;
  const token=request.headers.get("Cf-Access-Jwt-Assertion");
  if (!token) return false;
  try {
    const parts=token.split(".");
    if(parts.length!==3) return false;
    const [h,p,s]=parts;
    const header=JSON.parse(new TextDecoder().decode(decode(h)));
    const claims=JSON.parse(new TextDecoder().decode(decode(p)));
    if(header.alg!=="RS256" || claims.iss!==env.ACCESS_ISSUER ||
      !Array.isArray(claims.aud) || !claims.aud.includes(env.ACCESS_AUD) ||
      typeof claims.exp!=="number" || claims.exp<=Date.now()/1000 ||
      claims.email?.toLowerCase()!==env.ADMIN_EMAIL.toLowerCase()) return false;
    const response=await fetch(env.ACCESS_ISSUER+"/cdn-cgi/access/certs");
    if(!response.ok) return false;
    const jwk=(await response.json()).keys.find(k=>k.kid===header.kid);
    if(!jwk) return false;
    const key=await crypto.subtle.importKey("jwk",jwk,{name:"RSASSA-PKCS1-v1_5",hash:"SHA-256"},false,["verify"]);
    return await crypto.subtle.verify("RSASSA-PKCS1-v1_5",key,decode(s),enc.encode(h+"."+p));
  } catch { return false; }
}
const headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"};
export default {async fetch(request,env){
  if(!await authorized(request,env)) return new Response("Acesso restrito",{status:403,headers});
  if(request.method!=="GET" || new URL(request.url).pathname!=="/") return new Response("Not found",{status:404,headers});
  return new Response(`<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ShadowInk Command Center</title><style>body{background:#111116;color:#e8e5ed;font:16px system-ui;max-width:800px;margin:40px auto;padding:20px}section{background:#211c2a;border-radius:12px;padding:20px}</style><h1>ShadowInk Command Center</h1><section><h2>Acesso administrativo</h2><p>Autenticação validada. A integração com os relatórios Python e o armazenamento persistente ainda não foi configurada.</p></section></html>`,{headers:{...headers,"Content-Type":"text/html; charset=utf-8"}});
}};
