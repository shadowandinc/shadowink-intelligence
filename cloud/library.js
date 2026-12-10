const escape = s => String(s ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export async function library(request,env,headers) {
  const db=env.REPORT_DB, bucket=env.ARTWORK_BUCKET;
  const url=new URL(request.url);
  const reply=(body,status=200)=>new Response(body,{status,headers:{...headers,"Content-Type":"text/plain; charset=utf-8"}});
  if(!db) return reply("Banco indisponível",503);
  if(request.method==="POST"){
    if(request.headers.get("Origin")!==url.origin) return reply("Origem inválida",403);

    const length=Number(request.headers.get("Content-Length"));
    if(!length || length>25*1024*1024) return reply("Limite de 25 MB por envio",413);
    const form=await request.formData();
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
    return reply("Novas imagens processadas: "+saved+". Volte à biblioteca.");
  }
  if(request.method!=="GET") return reply("Método inválido",405);
  const rows=(await db.prepare("SELECT d.id,d.title,d.collection,COUNT(a.sha256) AS assets FROM master_designs d LEFT JOIN master_assets a ON a.design_id=d.id GROUP BY d.id ORDER BY d.title LIMIT 500").all()).results;
  const options=rows.map(r=>"<option value='"+escape(r.id)+"'>"+escape(r.title)+"</option>").join("");
  const html="<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Biblioteca ShadowInk</title><style>body{background:#111116;color:#eee;font:16px system-ui;max-width:800px;margin:auto;padding:20px}a{color:#c8aaff}form,li{padding:16px;background:#211c2a;margin:12px 0}input,select,button{max-width:100%;margin:8px 0;padding:8px}</style><h1>Biblioteca de artes</h1><a href='/'>Painel</a><p>"+(bucket?"Armazenamento disponível":"R2 ainda não configurado")+"</p><form method='post' enctype='multipart/form-data'><input type='hidden' name='action' value='create'><h2>Nova arte</h2><label>Título <input name='title' maxlength='200' required></label><p><label>Coleção <input name='collection' maxlength='100'></label></p><p><label>Descrição <textarea name='description' maxlength='2000'></textarea></label></p><button>Cadastrar arte</button></form><form method='post' enctype='multipart/form-data'><input type='hidden' name='action' value='link'><h2>Vincular Redbubble</h2><label>Arte <select name='design_id'>"+options+"</select></label><p><label>Link <input type='url' name='destination' required></label></p><p><label><input type='checkbox' name='confirmed' value='yes' required> Confirmei que o produto corresponde à arte</label></p><button>Vincular produto</button></form><form method='post' enctype='multipart/form-data'><label>Arte <select name='design_id'>"+options+"</select></label><p><input type='file' name='images' multiple accept='image/png,image/jpeg,image/webp' required></p><button "+(bucket&&rows.length?"":"disabled")+">Enviar imagens</button></form><ul>"+rows.map(r=>"<li>"+escape(r.title)+" — "+escape(r.assets)+" imagens</li>").join("")+"</ul></html>";
  return new Response(html,{headers:{...headers,"Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'","Content-Type":"text/html; charset=utf-8"}});
}
