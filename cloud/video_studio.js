const pattern=/^campaigns\/[0-9]+-[0-9]+\/campaign-[0-9]+\.mp4$/;
export async function videoStudio(request,env,headers){
  const url=new URL(request.url), bucket=env.ARTWORK_BUCKET;
  const fail=(message,status)=>new Response(message,{status,headers});
  if(!bucket)return fail("Armazenamento indisponível",503);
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
  const cards=videos.map(o=>{const src="/studio/video?key="+encodeURIComponent(o.key);return '<article><video controls playsinline preload="none" src="'+src+'"></video><div class="info"><small>REVISÃO EDITORIAL</small><h2>'+o.key.split("/").pop()+'</h2><p>'+o.uploaded.toISOString().slice(0,10)+' · '+(o.size/1048576).toFixed(2)+' MB</p><a class="button" href="'+src+'&amp;download=1">Baixar MP4</a></div></article>';}).join("");
  return new Response('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Creative Studio</title><style>*{box-sizing:border-box}body{background:#101014;color:#f3f1f7;font:15px system-ui;margin:0}main,nav{max-width:1100px;margin:auto;padding:20px}nav{border-bottom:1px solid #303039;display:flex;gap:20px;flex-wrap:wrap}a,small{color:#bca2f4}h1{font-size:36px;margin-bottom:8px}p{color:#aaa}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}article{background:#19191f;border:1px solid #303039;border-radius:16px;overflow:hidden}video{display:block;width:100%;aspect-ratio:9/16;max-height:480px;background:#08080b}.info{padding:16px}h2{font-size:17px}.button{display:block;text-align:center;background:#bca2f4;color:#191321;padding:12px;border-radius:9px;text-decoration:none;font-weight:600}</style><nav><strong>SHADOW&INK / STUDIO</strong><a href="/">Painel</a><a href="/library">Artes</a><a href="/campaigns">Roteiros</a></nav><main><small>INTELLIGENCE · CREATIVE STUDIO</small><h1>Campanhas audiovisuais</h1><p>Vídeos privados para revisão antes da publicação.</p><section>'+(cards||'<p>Nenhum vídeo nesta página. Execute o workflow de renderização.</p>')+'</section>'+(page.truncated?'<p><a href="/studio?cursor='+encodeURIComponent(page.cursor)+'">Próxima página</a></p>':'')+'</main></html>',{headers:{...headers,"Content-Type":"text/html; charset=utf-8","Content-Security-Policy":"default-src \'none\'; media-src \'self\'; style-src \'unsafe-inline\'; frame-ancestors \'none\'"}});
}
