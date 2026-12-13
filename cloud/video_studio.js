const pattern=/^campaigns\/[0-9]+-[0-9]+\/campaign-[0-9]+\.mp4$/;
export async function videoStudio(request,env,headers){
  const url=new URL(request.url), bucket=env.ARTWORK_BUCKET;
  const fail=(message,status)=>new Response(message,{status,headers});
  if(!bucket)return fail("Armazenamento indisponível",503);
  if(request.method==="POST" && url.pathname==="/studio"){
    if(request.headers.get("Origin")!==url.origin)return fail("Origem inválida",403);
    if(!env.REPORT_DB)return fail("Banco indisponível",503);
    const body=await request.text();
    if(body.length>4096)return fail("Solicitação muito grande",413);
    const form=new URLSearchParams(body),key=form.get("key")||"",status=form.get("status")||"";
    if(form.get("action")==="publication"){
      const platform=form.get("platform"),date=form.get("date");
      if(!pattern.test(key)||!["instagram","pinterest","tiktok"].includes(platform)||!/^\d{4}-\d{2}-\d{2}$/.test(date||"")||!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date||date>new Date().toISOString().slice(0,10))return fail("Publicação inválida",400);
      if(!await bucket.head(key))return fail("Vídeo não encontrado",404);
      await env.REPORT_DB.prepare("CREATE TABLE IF NOT EXISTS campaign_publications (object_key TEXT NOT NULL, platform TEXT NOT NULL, published_date TEXT NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY(object_key,platform,published_date))").run();
      const result=await env.REPORT_DB.prepare("INSERT OR IGNORE INTO campaign_publications SELECT ?,?,?,? WHERE EXISTS (SELECT 1 FROM campaign_reviews WHERE object_key=? AND status='approved')").bind(key,platform,date,new Date().toISOString(),key).run();
      if(!result.meta.changes){const existing=await env.REPORT_DB.prepare("SELECT 1 FROM campaign_publications WHERE object_key=? AND platform=? AND published_date=?").bind(key,platform,date).first();if(!existing)return fail("Aprove o vídeo antes de registrar a publicação",409);}
      return new Response(null,{status:303,headers:{...headers,Location:"/studio"}});
    }
    if(!pattern.test(key)||!["approved","rejected","revision_requested","pending"].includes(status))return fail("Revisão inválida",400);
    if(!await bucket.head(key))return fail("Vídeo não encontrado",404);
    await env.REPORT_DB.prepare("INSERT INTO campaign_reviews(object_key,status,updated_at) VALUES(?,?,?) ON CONFLICT(object_key) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at").bind(key,status,new Date().toISOString()).run();
    return new Response(null,{status:303,headers:{...headers,Location:"/studio"}});
  }
  if(!["GET","HEAD"].includes(request.method))return fail("Método inválido",405);
  if(url.pathname==="/studio/video"){
    const key=url.searchParams.get("key")||"";
    if(!pattern.test(key))return fail("Vídeo inválido",400);
    const meta=await bucket.head(key);
    if(!meta)return fail("Vídeo não encontrado",404);
    const h={...headers,"Content-Type":"video/mp4","Accept-Ranges":"bytes","Content-Length":String(meta.size),"Content-Disposition":(url.searchParams.has("download")?"attachment":"inline")+'; filename="'+key.split("/").pop()+'"'};
    if(request.method==="HEAD")return new Response(null,{headers:h});
    const range=request.headers.get("Range");
    let offset=0,length=meta.size,status=200;
    if(range){
      const m=/^bytes=(\d*)-(\d*)$/.exec(range);
      const invalid=()=>new Response(null,{status:416,headers:{...headers,"Content-Range":"bytes */"+meta.size}});
      if(!m||(!m[1]&&!m[2]))return invalid();
      if(!m[1]){const suffix=Number(m[2]);if(!Number.isSafeInteger(suffix)||suffix<=0)return invalid();offset=Math.max(0,meta.size-suffix);}
      else offset=Number(m[1]);
      const end=m[1]&&m[2]?Math.min(Number(m[2]),meta.size-1):meta.size-1;
      if(!Number.isSafeInteger(offset)||!Number.isSafeInteger(end)||offset>=meta.size||end<offset)return invalid();
      length=end-offset+1;status=206;h["Content-Range"]="bytes "+offset+"-"+end+"/"+meta.size;h["Content-Length"]=String(length);
    }
    const obj=await bucket.get(key,range?{range:{offset,length}}:{});
    if(!obj)return fail("Vídeo não encontrado",404);
    return new Response(obj.body,{status,headers:h});
  }
  const cursor=url.searchParams.get("cursor")||undefined;
  const page=await bucket.list({prefix:"campaigns/",limit:50,cursor});
  const videos=page.objects.filter(o=>pattern.test(o.key)).sort((a,b)=>b.uploaded-a.uploaded);
  const reviews=new Map();
  if(env.REPORT_DB && videos.length){const rows=await env.REPORT_DB.prepare("SELECT object_key,status FROM campaign_reviews WHERE object_key IN ("+videos.map(()=>"?").join(",")+")").bind(...videos.map(o=>o.key)).all();for(const r of rows.results)reviews.set(r.object_key,r.status);}
  const publications=new Map();
  if(env.REPORT_DB && videos.length){
    await env.REPORT_DB.prepare("CREATE TABLE IF NOT EXISTS campaign_publications (object_key TEXT NOT NULL, platform TEXT NOT NULL, published_date TEXT NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY(object_key,platform,published_date))").run();
    const rows=await env.REPORT_DB.prepare("SELECT object_key,platform,published_date FROM campaign_publications WHERE object_key IN ("+videos.map(()=>"?").join(",")+") ORDER BY published_date DESC").bind(...videos.map(o=>o.key)).all();
    for(const r of rows.results){if(!publications.has(r.object_key))publications.set(r.object_key,[]);publications.get(r.object_key).push(r);}
  }
  const publicationForm=o=>'<details><summary>Registrar publicação realizada</summary><form method="post" action="/studio"><input type="hidden" name="action" value="publication"><input type="hidden" name="key" value="'+o.key+'"><label>Plataforma<select name="platform" required><option value="instagram">Instagram</option><option value="pinterest">Pinterest</option><option value="tiktok">TikTok</option></select></label><label>Data<input type="date" name="date" required max="'+new Date().toISOString().slice(0,10)+'"></label><button>Registrar publicação</button></form></details>';
  const publicationHistory=o=>(publications.get(o.key)||[]).map(r=>'<p>Publicado (registro manual): '+({instagram:"Instagram",pinterest:"Pinterest",tiktok:"TikTok"}[r.platform]||"Outro")+' · '+r.published_date.replace(/[^0-9-]/g,"")+'</p>').join("");
  const labels={approved:"APROVADO",rejected:"REJEITADO",revision_requested:"REVISÃO SOLICITADA",pending:"AGUARDANDO REVISÃO"};
  const counts={approved:0,rejected:0,revision_requested:0,pending:0};
  for(const o of videos){const s=reviews.get(o.key);counts[Object.hasOwn(counts,s)?s:"pending"]++;}
  const overview='<div class="studio-summary">'+Object.entries(counts).map(([s,n])=>'<div><small>'+labels[s]+'</small><strong>'+n+'</strong></div>').join("")+'</div>';
  const cards=videos.map(o=>{const src="/studio/video?key="+encodeURIComponent(o.key);return '<article><video controls playsinline preload="none" src="'+src+'"></video><div class="info"><small>'+(labels[reviews.get(o.key)]||labels.pending)+'</small><h2>'+o.key.split("/").pop()+'</h2><p>'+o.uploaded.toISOString().slice(0,10)+' · '+(o.size/1048576).toFixed(2)+' MB</p><a class="button" href="'+src+'&amp;download=1">Baixar MP4</a>'+(reviews.get(o.key)==="approved"?'<p>Pronto para publicação manual. <a href="/campaigns">Consultar legendas</a> · <a href="/performance">Registrar resultados</a></p>':'')+'<form method="post" action="/studio"><input type="hidden" name="key" value="'+o.key+'"><button name="status" value="approved">Aprovar</button><button name="status" value="rejected">Rejeitar</button><button name="status" value="revision_requested">Solicitar revisão</button><button name="status" value="pending">Reabrir</button></form>'+publicationHistory(o)+(reviews.get(o.key)==="approved"?publicationForm(o):"")+'</div></article>';}).join("");
  return new Response('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Creative Studio</title><style>*{box-sizing:border-box}body{background:#101014;color:#f3f1f7;font:15px system-ui;margin:0}main,nav{max-width:1100px;margin:auto;padding:20px}nav{border-bottom:1px solid #303039;display:flex;gap:20px;flex-wrap:wrap}a,small{color:#bca2f4}h1{font-size:36px;margin-bottom:8px}p{color:#aaa}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}article{background:#19191f;border:1px solid #303039;border-radius:16px;overflow:hidden}video{display:block;width:100%;aspect-ratio:9/16;max-height:480px;background:#08080b}.info{padding:16px}h2{font-size:17px}.button{display:block;text-align:center;background:#bca2f4;color:#191321;padding:12px;border-radius:9px;text-decoration:none;font-weight:600}form{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}button{background:#25232e;color:#eee;border:1px solid #494453;border-radius:8px;padding:10px;cursor:pointer;flex:1}.studio-summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:20px 0}.studio-summary div{padding:14px;background:#19191f;border:1px solid #303039;border-radius:12px}.studio-summary strong{display:block;font-size:26px;margin-top:6px}@media(min-width:760px){.studio-summary{grid-template-columns:repeat(4,minmax(0,1fr))}}details{margin-top:16px}summary{cursor:pointer}details form{display:grid}details label{display:grid;gap:6px}details input,details select{width:100%;min-width:0;padding:10px;background:#15131a;color:#eee;border:1px solid #494453;border-radius:8px;color-scheme:dark}</style><nav><strong>SHADOW&INK / STUDIO</strong><a href="/">Painel</a><a href="/library">Artes</a><a href="/campaigns">Roteiros</a></nav><main><small>INTELLIGENCE · CREATIVE STUDIO</small><h1>Campanhas audiovisuais</h1><p>Vídeos privados para revisão antes da publicação. Indicadores desta página, não do catálogo inteiro.</p>'+overview+'<section>'+(cards||'<p>Nenhum vídeo nesta página. Execute o workflow de renderização.</p>')+'</section>'+(page.truncated?'<p><a href="/studio?cursor='+encodeURIComponent(page.cursor)+'">Próxima página</a></p>':'')+'</main></html>',{headers:{...headers,"Content-Type":"text/html; charset=utf-8","Content-Security-Policy":"default-src \'none\'; media-src \'self\'; style-src \'unsafe-inline\'; frame-ancestors \'none\'; form-action \'self\'"}});
}
