const escape = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export async function library(request,env,headers,report={}) {
  const db=env.REPORT_DB, bucket=env.ARTWORK_BUCKET;
  const url=new URL(request.url);
  const reply=(body,status=200)=>new Response(body,{status,headers:{...headers,"Content-Type":"text/plain; charset=utf-8"}});
  if(!db) return reply("Banco indisponível",503);
  if(request.method==="POST"){
    if(request.headers.get("Origin")!==url.origin) return reply("Origem inválida",403);

    const length=Number(request.headers.get("Content-Length"));
    if(!length || length>25*1024*1024) return reply("Limite de 25 MB por envio",413);
    const form=await request.formData();
    if(form.get("action")==="edit"){
      const id=String(form.get("design_id")||"");
      const title=String(form.get("title")||"").trim(), collection=String(form.get("collection")||"").trim(), description=String(form.get("description")||"").trim();
      if(!title||title.length>200||collection.length>100||description.length>2000) return reply("Dados inválidos",400);
      if(!await db.prepare("SELECT id FROM master_designs WHERE id=?").bind(id).first()) return reply("Arte inexistente",404);
      await db.prepare("UPDATE master_designs SET title=?,collection=?,description=? WHERE id=?").bind(title,collection,description,id).run();
      return new Response(null,{status:303,headers:{...headers,Location:"/library?design="+encodeURIComponent(id)}});
    }
    if(form.get("action")==="create"){
      const title=String(form.get("title")||"").trim();
      const collection=String(form.get("collection")||"").trim();
      const description=String(form.get("description")||"").trim();
      if(!title||title.length>200||collection.length>100||description.length>2000) return reply("Dados inválidos",400);
      const id="si:"+crypto.randomUUID();
      await db.prepare("INSERT INTO master_designs VALUES (?,?,?,?,?)").bind(id,title,collection,description,"needs_review").run();
      return new Response(null,{status:303,headers:{...headers,Location:"/library"}});
    }
    if(form.get("action")==="link"){
      const id=String(form.get("design_id")||"");
      if(form.get("confirmed")!=="yes") return reply("Confirme o vínculo",400);
      let target;
      try { target=new URL(String(form.get("destination")||"")); } catch { return reply("URL inválida",400); }
      const match=target.pathname.match(/^\/shop\/ap\/(\d+)\/?$/);
      if(target.protocol!=="https:"||!["redbubble.com","www.redbubble.com"].includes(target.hostname)||target.username||target.password||target.port||!match) return reply("Use um link Redbubble /shop/ap/ válido",400);
      if(!await db.prepare("SELECT id FROM master_designs WHERE id=?").bind(id).first()) return reply("Arte inexistente",400);
      const existing=await db.prepare("SELECT design_id FROM master_listings WHERE platform=? AND external_id=?").bind("redbubble",match[1]).first();
      if(existing && existing.design_id!==id) return reply("Produto já associado a outra arte",409);
      await db.batch([
        db.prepare("INSERT OR IGNORE INTO master_listings VALUES (?,?,?,?)").bind("redbubble",match[1],id,"https://www.redbubble.com/shop/ap/"+match[1]),
        db.prepare("UPDATE master_designs SET review_status='verified' WHERE id=? AND EXISTS (SELECT 1 FROM master_listings WHERE design_id=? AND platform='redbubble' AND external_id=?)").bind(id,id,match[1])
      ]);
      return new Response(null,{status:303,headers:{...headers,Location:"/library"}});
    }
    if(!bucket) return reply("Armazenamento R2 ainda não configurado",503);
    const id=String(form.get("design_id")||"");
    if(!await db.prepare("SELECT id FROM master_designs WHERE id=?").bind(id).first()) return reply("Arte inexistente",400);
    const files=form.getAll("images");
    if(!files.length || files.length>10) return reply("Selecione até dez imagens",400);
    let saved=0;
    for(const file of files){
      if(!(file instanceof File)||file.size<12||file.size>10*1024*1024) continue;
      const bytes=await file.arrayBuffer(), b=new Uint8Array(bytes);
      const mime=b[0]===137&&b[1]===80&&b[2]===78&&b[3]===71&&b[4]===13&&b[5]===10&&b[6]===26&&b[7]===10?"image/png":b[0]===255&&b[1]===216&&b[2]===255?"image/jpeg":String.fromCharCode(...b.slice(0,4))==="RIFF"&&String.fromCharCode(...b.slice(8,12))==="WEBP"?"image/webp":null;
      if(!mime) continue;
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),v=>v.toString(16).padStart(2,"0")).join("");
      if(await db.prepare("SELECT sha256 FROM master_assets WHERE sha256=?").bind(hash).first()) continue;
      const key="artworks/"+hash;
      await bucket.put(key,bytes,{httpMetadata:{contentType:mime}});
      await db.prepare("INSERT OR IGNORE INTO master_assets VALUES (?,?,?,?,?)").bind(hash,id,key,mime,file.size).run();
      saved++;
    }
    return new Response(null,{status:303,headers:{...headers,Location:"/library?design="+encodeURIComponent(id)+"&uploaded="+saved}});
  }
  if(request.method!=="GET") return reply("Método inválido",405);
  const asset=url.searchParams.get("asset");
  if(asset!==null){
    if(!bucket || !/^[a-f0-9]{64}$/.test(asset)) return reply("Arquivo indisponível",404);
    const record=await db.prepare("SELECT object_key,mime_type FROM master_assets WHERE sha256=?").bind(asset).first();
    if(!record || !["image/png","image/jpeg","image/webp"].includes(record.mime_type)) return reply("Arquivo indisponível",404);
    const object=await bucket.get(record.object_key);
    if(!object) return reply("Arquivo indisponível",404);
    return new Response(object.body,{headers:{...headers,"Content-Type":record.mime_type,"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"}});
  }
  const selected=url.searchParams.get("design");
  if(selected!==null){
    const d=await db.prepare("SELECT * FROM master_designs WHERE id=?").bind(selected).first();
    if(!d) return reply("Arte inexistente",404);
    const [media,links]=await Promise.all([
      db.prepare("SELECT sha256,byte_count FROM master_assets WHERE design_id=? ORDER BY sha256").bind(selected).all(),
      db.prepare("SELECT platform,destination FROM master_listings WHERE design_id=? ORDER BY platform").bind(selected).all()
    ]);
    const key=selected.replace(/^redbubble:/,"");
    const matches=(rows,creative=false)=>(rows||[]).filter(r=>creative?r.item_id==="rb:"+key:r.design_id===key);
    const groups=[["SEO · rascunhos",matches(report.seo)],["Palavras-chave",matches(report.keywords)],["Estratégias comerciais",matches(report.campaigns)],["Experimentos",matches(report.advertising_experiments)],["Roteiros e legendas",matches(report.creatives,true)]];
    const format=(v)=>Array.isArray(v)?v.map(format).join(" · "):v&&typeof v==="object"?Object.entries(v).map(([k,x])=>k+": "+format(x)).join("\n"):String(v??"");
    const intelligence=groups.map(([name,items])=>'<section><h2>'+escape(name)+'</h2>'+(items.length?items.map(item=>'<details><summary>'+escape(item.keyword||item.channel||item.country||item.title||"Ver rascunho")+'</summary><dl>'+Object.entries(item).filter(([k])=>!["design_id","item_id","image_url"].includes(k)).map(([k,v])=>'<dt>'+escape(k.replaceAll("_"," "))+'</dt><dd>'+escape(format(v))+'</dd>').join("")+'</dl></details>').join(""):'<p>Sem dados associados no último relatório.</p>')+'</section>').join("");
    const hidden='<input type="hidden" name="design_id" value="'+escape(selected)+'">';
    const images=media.results.map(m=>'<a href="/library?asset='+escape(m.sha256)+'"><img loading="lazy" alt="'+escape(d.title)+'" src="/library?asset='+escape(m.sha256)+'"><small>'+Math.round(m.byte_count/1024)+' KB · Original</small></a>').join("");
    const products=links.results.map(l=>{let u;try{u=new URL(l.destination)}catch{return ""}return u.protocol==="https:"&&["www.redbubble.com","redbubble.com"].includes(u.hostname)?'<p><a href="'+escape(u.href)+'" rel="noopener noreferrer" target="_blank">'+escape(l.platform)+' ↗</a></p>':""}).join("");
    const html='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(d.title)+'</title><style>body{background:#101014;color:#eee;font:15px system-ui;margin:0}main{max-width:1000px;margin:auto;padding:20px}a{color:#bca2f4}h1{overflow-wrap:anywhere}section,form{background:#19191f;border:1px solid #303039;border-radius:14px;padding:16px;margin:16px 0}.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}.gallery img{width:100%;aspect-ratio:1;object-fit:contain;background:#111116;border-radius:8px}label{display:block;margin:12px 0}input:not([type=checkbox]),textarea{box-sizing:border-box;width:100%;padding:12px;background:#111116;color:#eee;border:1px solid #45404e;border-radius:8px;font:inherit}button{background:#bca2f4;color:#191321;border:0;border-radius:8px;padding:12px;font-weight:700}small{color:#aaa}.nav{display:flex;gap:16px;flex-wrap:wrap}details{border-top:1px solid #303039;padding:12px 0}summary{cursor:pointer;color:#bca2f4}dt{font-size:12px;color:#aaa;margin-top:12px}dd{margin:4px 0;white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body><main><a href="/library">← Biblioteca</a><h1>'+escape(d.title)+'</h1><p>'+escape(d.collection||"Sem coleção")+' · '+(d.review_status==="verified"?"Verificada":"Pendente")+'</p><section><h2>Arquivos originais</h2><div class="gallery">'+(images||"Nenhuma imagem cadastrada.")+'</div></section><form method="post" action="/library" enctype="multipart/form-data">'+hidden+'<input type="hidden" name="action" value="edit"><h2>Informações da arte</h2><label>Título<input name="title" required maxlength="200" value="'+escape(d.title)+'"></label><label>Coleção<input name="collection" maxlength="100" value="'+escape(d.collection)+'"></label><label>Descrição<textarea name="description" maxlength="2000" rows="5">'+escape(d.description)+'</textarea></label><button>Salvar alterações</button></form><section><h2>Produtos vinculados</h2>'+(products||"Nenhum produto vinculado.")+'</section><form method="post" action="/library" enctype="multipart/form-data">'+hidden+'<h2>Adicionar imagens</h2><label><input type="file" name="images" multiple required accept="image/png,image/jpeg,image/webp"></label><button '+(bucket?"":"disabled")+'>Enviar</button></form><form method="post" action="/library" enctype="multipart/form-data">'+hidden+'<input type="hidden" name="action" value="link"><h2>Vincular Redbubble</h2><label><input type="url" name="destination" required placeholder="https://www.redbubble.com/shop/ap/..."></label><label><input type="checkbox" name="confirmed" value="yes" required> Confirmei a correspondência da arte.</label><button>Vincular</button></form><section><h2>Inteligência comercial</h2><div class="nav"><a href="/campaigns">Campanhas</a><a href="/studio">Creative Studio</a><a href="/performance">Desempenho</a></div><p><small>Relatório: '+escape(report.generated_at||"Não disponível")+'</small></p></section>'+intelligence+'</main></body></html>';
    return new Response(html,{headers:{...headers,"Content-Type":"text/html; charset=utf-8","Content-Security-Policy":"default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"}});
  }
  const rows=(await db.prepare("SELECT d.id,d.title,d.collection,d.review_status,MIN(a.sha256) AS cover,COUNT(a.sha256) AS assets FROM master_designs d LEFT JOIN master_assets a ON a.design_id=d.id GROUP BY d.id ORDER BY d.title LIMIT 500").all()).results;
  const options=rows.map(r=>"<option value='"+escape(r.id)+"'>"+escape(r.title)+"</option>").join("");
  const uploaded=url.searchParams.get("uploaded");
  const notice=uploaded!==null && /^\d{1,2}$/.test(uploaded)?`<p role="status" class="pill ready">${Number(uploaded)} novas imagens armazenadas.</p>`:"";
  const total=rows.reduce((sum,r)=>sum+Number(r.assets),0);
  const cards=rows.map(r=>`<article class="art"><div class="thumb">${r.cover&&bucket?`<a href="/library?asset=${escape(r.cover)}" aria-label="Abrir imagem original"><img loading="lazy" src="/library?asset=${escape(r.cover)}" alt="${escape(r.title)}"></a>`:"Sem imagem"}</div><div class="artbody"><span class="eyebrow">${escape(r.collection||"Sem coleção")}</span><h3><a href="/library?design=${encodeURIComponent(r.id)}">${escape(r.title)}</a></h3><span class="muted">${escape(r.assets)} arquivos · ${r.review_status==="verified"?"Verificada":"Pendente"}</span></div><span class="pill ${r.assets?"ready":""}">${r.assets?"Com mídia":"Sem mídia"}</span></article>`).join("");
  const html=`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Asset Studio | ShadowInk</title><style>
  *{box-sizing:border-box} :root{color-scheme:dark;--bg:#101014;--panel:#19191f;--line:#303039;--muted:#a4a3b0;--accent:#bca2f4} body{margin:0;background:var(--bg);color:#f3f1f7;font:15px/1.5 system-ui,sans-serif} a{color:var(--accent);text-decoration:none} main,nav{max-width:1100px;margin:auto;padding:24px} header{border-bottom:1px solid var(--line)} nav{display:flex;justify-content:space-between;align-items:center;gap:12px;padding-block:16px} .brand{font-weight:800;letter-spacing:.12em;font-size:13px} .eyebrow{font-size:11px;text-transform:uppercase;letter-spacing:.12em;color:var(--accent)} h1{font-size:clamp(32px,6vw,52px);line-height:1.1;margin:10px 0} h2{font-size:19px;margin:0 0 14px} h3{font-size:15px;line-height:1.35;margin:5px 0} .muted,p{color:var(--muted)} .hero{padding:20px 0 24px} .stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 28px} .stat,.panel,.art{background:var(--panel);border:1px solid var(--line);border-radius:16px} .stat{padding:14px;min-width:0} .stat strong{display:block;font-size:24px;overflow-wrap:anywhere} .stat small{color:var(--muted);font-size:11px} .pill{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:4px 9px;font-size:11px;color:var(--muted);white-space:nowrap} .ready{color:#9dd9bb;border-color:#355748} .sectionhead{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px} .sectionhead h2{margin:0} .catalog{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:28px} .art{display:flex;align-items:center;gap:12px;padding:12px;min-width:0} .thumb{width:54px;height:66px;flex:none;display:grid;place-items:center;border-radius:10px;background:#292333;color:var(--accent);font-size:25px} .artbody{flex:1;min-width:0;overflow-wrap:anywhere} .actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px} .panel{padding:18px;margin:0} .upload{grid-column:1/-1} label{display:block;font-size:13px;font-weight:600;margin:12px 0 5px} input:not([type=checkbox]),select,textarea{display:block;width:100%;min-width:0;background:#111116;color:#f3f1f7;border:1px solid #41404b;border-radius:9px;padding:12px;font:inherit} textarea{min-height:85px;resize:vertical} input:focus,select:focus,textarea:focus{outline:2px solid var(--accent);outline-offset:2px} button,.primary{display:inline-block;background:var(--accent);color:#191321;border:0;border-radius:9px;padding:12px 16px;font:600 14px system-ui;cursor:pointer;margin-top:14px} button:disabled{opacity:.45;cursor:not-allowed} .drop{border:1px dashed #625477;border-radius:12px;padding:16px;margin-top:14px} .drop input{border:0;padding:0;background:none} input::file-selector-button{background:#30283e;color:#eee;border:0;border-radius:7px;padding:10px;margin-right:8px} .check{display:flex;align-items:flex-start;gap:8px;font-weight:400;color:var(--muted)} .check input{accent-color:var(--accent);margin-top:4px} footer{margin-top:28px;color:var(--muted);font-size:12px} @media(max-width:650px){main,nav{padding:16px}.catalog,.actions{grid-template-columns:1fr}.art{gap:9px}.stat{padding:10px}.stat strong{font-size:20px}.art .pill{font-size:10px}.upload{grid-column:auto}button{width:100%}}
  .catalog{grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}.art{display:flex;flex-direction:column;align-items:stretch;padding:0;overflow:hidden;gap:0}.thumb{width:100%;height:auto;aspect-ratio:4/5;border-radius:0;font-size:13px}.thumb a,.thumb img{display:block;width:100%;height:100%}.thumb img{object-fit:contain;background:#111116}.artbody{padding:12px}.art>.pill{align-self:flex-start;margin:0 12px 12px}@media(max-width:650px){.catalog{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.artbody{padding:9px}.art h3{font-size:13px}.art>.pill{margin:0 9px 9px}}
  </style></head><body><header><nav><span class="brand">SHADOW&INK / STUDIO</span><a href="/">← Painel</a></nav></header><main><section class="hero"><span class="eyebrow">Intelligence · Asset management</span><h1>Biblioteca de artes</h1><p>Organize suas criações, arquivos originais e vínculos comerciais.</p><span class="pill ${bucket?"ready":""}">${bucket?"● Armazenamento disponível":"R2 não configurado"}</span></section>${notice}<section class="stats"><div class="stat"><small>Artes</small><strong>${rows.length}</strong></div><div class="stat"><small>Arquivos</small><strong>${total}</strong></div><div class="stat"><small>Com mídia</small><strong>${rows.filter(r=>r.assets>0).length}</strong></div></section><div class="sectionhead"><h2>Seu catálogo</h2><a href="#upload">Enviar mídia ↓</a></div><section class="catalog">${cards||'<p>Nenhuma arte cadastrada.</p>'}</section><section class="actions"><form id="upload" class="panel upload" method="post" enctype="multipart/form-data"><span class="eyebrow">01 / Arquivos</span><h2>Enviar imagens</h2><label>Selecione a arte<select name="design_id" required>${options}</select></label><div class="drop"><label>Arquivos originais<input type="file" name="images" multiple accept="image/png,image/jpeg,image/webp" required></label><p>PNG, JPEG ou WebP · até 10 MB por arquivo · 25 MB por envio.</p></div><button ${bucket&&rows.length?"":"disabled"}>Enviar imagens</button></form><form class="panel" method="post" enctype="multipart/form-data"><input type="hidden" name="action" value="create"><span class="eyebrow">02 / Catálogo</span><h2>Nova arte</h2><label>Título<input name="title" maxlength="200" required></label><label>Coleção<input name="collection" maxlength="100"></label><label>Descrição<textarea name="description" maxlength="2000"></textarea></label><button>Cadastrar arte</button></form><form class="panel" method="post" enctype="multipart/form-data"><input type="hidden" name="action" value="link"><span class="eyebrow">03 / Comércio</span><h2>Vincular Redbubble</h2><label>Arte<select name="design_id" required>${options}</select></label><label>Link do produto<input type="url" name="destination" placeholder="https://www.redbubble.com/shop/ap/..." required></label><label class="check"><input type="checkbox" name="confirmed" value="yes" required> Confirmei que o produto corresponde à arte.</label><button>Vincular produto</button></form></section><footer>ShadowInk Intelligence · Biblioteca privada</footer></main></body></html>`;
  return new Response(html,{headers:{...headers,"Content-Security-Policy":"default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'","Content-Type":"text/html; charset=utf-8"}});
}
