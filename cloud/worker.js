import { shell } from "./design_system.js";
import { performance } from "./performance.js";
import { videoStudio } from "./video_studio.js";
import { library } from "./library.js";
import report from "./dashboard.generated.json";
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
const esc = v => String(v ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function table(rows, fields) {
  if (!rows.length) return "<p>Nenhum registro disponível.</p>";
  return "<div class='scroll'><table><thead><tr>"+fields.map(([k,label])=>"<th>"+esc(label)+"</th>").join("")+"</tr></thead><tbody>"+rows.map(r=>"<tr>"+fields.map(([k])=>"<td>"+esc(typeof r[k]==="object" && r[k]!==null?JSON.stringify(r[k]):r[k])+"</td>").join("")+"</tr>").join("")+"</tbody></table></div>";
}
export default {async fetch(request,env){
  if(!await authorized(request,env)) return new Response("Acesso restrito",{status:403,headers});
  const path=new URL(request.url).pathname;
  if(path==="/studio" || path==="/studio/video") return shell(await videoStudio(request,env,headers),path);
  if(path==="/performance") return shell(await performance(request,env,headers,report),path);
  if(path==="/library") return shell(await library(request,env,headers),path);
  if(request.method!=="GET") return new Response("Not found",{status:404,headers});
  if(path==="/api/history") {
    if(!env.REPORT_DB) return new Response("Storage unavailable",{status:503,headers});
    const rows=await env.REPORT_DB.prepare("SELECT generated_at FROM report_snapshots ORDER BY generated_at DESC LIMIT 100").all();
    return new Response(JSON.stringify(rows.results),{headers:{...headers,"Content-Type":"application/json; charset=utf-8"}});
  }
  if(path==="/api/history/report") {
    if(!env.REPORT_DB) return new Response("Storage unavailable",{status:503,headers});
    const date=new URL(request.url).searchParams.get("generated_at");
    if(!date || date.length>80) return new Response("Invalid date",{status:400,headers});
    const row=await env.REPORT_DB.prepare("SELECT report_json FROM report_snapshots WHERE generated_at = ?").bind(date).first();
    if(!row) return new Response("Report not found",{status:404,headers});
    return new Response(row.report_json,{headers:{...headers,"Content-Type":"application/json; charset=utf-8"}});
  }
  if(path==="/history") {
    if(!env.REPORT_DB) return new Response("Storage unavailable",{status:503,headers});
    const rows=await env.REPORT_DB.prepare("SELECT generated_at FROM report_snapshots ORDER BY generated_at DESC LIMIT 100").all();
    const links=rows.results.map(r=>"<li><a href='/api/history/report?generated_at="+encodeURIComponent(r.generated_at)+"'>"+esc(r.generated_at)+"</a></li>").join("");
    return new Response("<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Histórico ShadowInk</title><style>body{background:#111116;color:#e8e5ed;font:16px system-ui;padding:24px}a{color:#c8aaff}li{padding:12px}</style><h1>Histórico de relatórios</h1><a href='/'>Voltar ao painel</a><p>Últimos 100 registros. Selecione uma data para consultar o relatório JSON.</p><ul>"+links+"</ul></html>",{headers:{...headers,"Content-Type":"text/html; charset=utf-8"}});
  }
  if(path==="/api/report") return new Response(JSON.stringify(report),{headers:{...headers,"Content-Type":"application/json; charset=utf-8"}});
  if(path==="/campaigns.txt") {
    const drafts=report.creatives ?? [];
    const body=drafts.map(d=>[d.title,d.caption,(d.hashtags ?? []).join(" "),d.destination,"Roteiro:",...(d.scenes ?? []).map(s=>s.seconds+"s — "+s.overlay)].join("\n")).join("\n\n----------------\n\n");
    return new Response(body || "Nenhuma campanha elegível. Verifique o catálogo.",{headers:{...headers,"Content-Type":"text/plain; charset=utf-8","Content-Disposition":"attachment; filename=shadowink-campaigns.txt"}});
  }
  if(path==="/campaigns") {
    const drafts=report.creatives ?? [];
    const cards=drafts.map(d=>"<section><h2>"+esc(d.title)+"</h2><p>"+esc(d.status)+"</p>"+(d.image_url && /^https:\/\//i.test(d.image_url)?"<p><a rel='noreferrer noopener' target='_blank' href='"+esc(d.image_url)+"'>Abrir imagem original do catálogo</a></p>":"<p>Imagem precisa ser cadastrada manualmente.</p>")+"<textarea readonly rows='7'>"+esc(d.caption+"\n"+(d.hashtags ?? []).join(" "))+"</textarea><p>Destino: "+esc(d.destination)+"</p><ol>"+(d.scenes ?? []).map(s=>"<li>"+esc(s.seconds)+"s — "+esc(s.overlay)+"</li>").join("")+"</ol></section>").join("");
    return new Response("<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Central de campanhas</title><style>body{background:#111116;color:#eee;font:16px system-ui;max-width:800px;margin:auto;padding:20px}section{background:#211c2a;padding:16px;margin:16px 0;border-radius:12px}textarea{box-sizing:border-box;width:100%;background:#111116;color:#eee;padding:12px;font:inherit}a{color:#c8aaff}p{overflow-wrap:anywhere}</style><h1>Central de campanhas</h1><a href='/'>Painel</a> · <a href='/campaigns.txt'>Exportar textos</a><p>Copie a legenda, selecione a arte autorizada e publique manualmente após revisão.</p>"+(cards||"<p>Nenhuma campanha elegível. Confira o status do feed e os links do catálogo.</p>")+"</html>",{headers:{...headers,"Content-Type":"text/html; charset=utf-8"}});
  }
  if(path!=="/") return new Response("Not found",{status:404,headers});
  const uma=report.uma_penca ?? {status:"not_configured",products:[]};
  const sections=[
    ["Conteúdo para divulgação — revisão",report.creatives ?? [],[["title","Produto"],["caption","Legenda"],["hashtags","Hashtags"],["scenes","Roteiro"],["destination","Destino"],["status","Status"]]],
    ["Catálogo unificado",report.commerce ?? [],[["title","Item"],["platform","Plataforma"],["price","Preço"],["currency","Moeda"],["availability","Disponibilidade"],["status","Status"]]],
    ["Campanhas comerciais — rascunhos",report.commerce_campaigns ?? [],[["title","Item"],["country","Mercado"],["channel","Canal"],["objective","Objetivo"],["status","Status"]]],
    ["Uma Penca — "+uma.status+(uma.error?" ("+uma.error+")":""),uma.products,[["title","Produto"],["price","Preço (BRL)"],["available","Disponível"],["url","Link"]]],
    ["Catálogo Redbubble",report.designs,[["title","Arte"],["collection","Coleção"],["status","Status"]]],
    ["Revisão de catálogo",report.review,[["title","Arte"],["missing","Campos pendentes"]]],
    ["SEO — rascunhos",report.seo,[["design_id","Arte"],["drafts","Rascunhos"]]],
    ["Inteligência de mercado",report.keywords,[["keyword","Palavra-chave"],["country","País"],["priority","Prioridade"],["status","Status"]]],
    ["Campanhas",report.campaigns,[["design_id","Arte"],["country","País"],["status","Status"],["basis","Base"]]]
  ];
  const html="<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>ShadowInk Command Center</title><style>body{background:#111116;color:#e8e5ed;font:16px system-ui;max-width:1100px;margin:24px auto;padding:16px}section{background:#211c2a;border:1px solid #383142;border-radius:12px;padding:16px;margin:16px 0}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}.metrics div{background:#211c2a;padding:16px;border-radius:10px}.metrics strong{display:block;font-size:28px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;padding:10px;border-bottom:1px solid #40394a;min-width:90px;overflow-wrap:anywhere}a{color:#c8aaff}small{color:#bdb5c9}</style><h1>ShadowInk Command Center</h1><p><a href='/campaigns'>Abrir central de campanhas</a> · <a href='/studio'>Creative Studio</a> · <a href='/library'>Biblioteca de artes</a> · <a href='/performance'>Performance Intelligence</a></p><small>Relatório de "+esc(report.generated_at)+" · acesso administrativo</small><div class='metrics'><div><strong>"+report.designs.length+"</strong>Artes</div><div><strong>"+report.designs.filter(d=>d.status==='verified').length+"</strong>Verificadas</div><div><strong>"+report.keywords.filter(k=>k.status==='scored').length+"</strong>Termos avaliados</div><div><strong>"+report.campaigns.filter(c=>c.status==='pending_review').length+"</strong>Campanhas propostas</div></div>"+sections.map(([title,rows,fields])=>"<details><summary>"+esc(title)+" · "+rows.length+"</summary><section>"+table(rows,fields)+"</section></details>").join("")+"<section><h2>Desempenho</h2><p>Sem métricas de vendas ou cliques integradas.</p><p>Dados atualizados a cada deploy. Histórico persistente disponível quando o D1 estiver configurado.</p><a href='/api/report'>Relatório JSON</a> · <a href='/history'>Histórico de relatórios</a></section></html>";
  return shell(new Response(html,{headers:{...headers,"Content-Type":"text/html; charset=utf-8"}}),path);
}};
