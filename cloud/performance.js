const esc=v=>String(v??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export async function performance(request,env,headers,report){
 const reply=(body,status=200)=>new Response(body,{status,headers:{...headers,"Content-Type":"text/html; charset=utf-8","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"}});
 if(!env.REPORT_DB)return reply("Banco indisponível",503);
 const plans=report.advertising_experiments??[];
 if(request.method==="POST"){
  if(request.headers.get("Origin")!==new URL(request.url).origin)return reply("Origem inválida",403);
  const body=await request.text();if(body.length>4096)return reply("Solicitação muito grande",413);
  const f=new URLSearchParams(body),id=f.get("id"),date=f.get("date");
  const count=k=>/^\d{1,9}$/.test(f.get(k)??"")?Number(f.get(k)):null;
  const impressions=count("impressions"),clicks=count("clicks"),sales=count("sales");
  if(!plans.some(p=>p.experiment_id===id)||!/^\d{4}-\d{2}-\d{2}$/.test(date??"")||!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date||impressions===null||clicks===null||clicks>impressions||(f.get("sales")!==""&&sales===null))return reply("Dados inválidos. Volte e revise os campos.",400);
  await env.REPORT_DB.prepare("INSERT INTO experiment_observations VALUES (?,?,?,?,?,?) ON CONFLICT(experiment_id,period_start) DO UPDATE SET impressions=excluded.impressions,clicks=excluded.clicks,sales=excluded.sales,updated_at=excluded.updated_at").bind(id,date,impressions,clicks,sales,new Date().toISOString()).run();
  return new Response(null,{status:303,headers:{...headers,Location:"/performance"}});
 }
 if(request.method!=="GET")return reply("Método inválido",405);
 const rows=(await env.REPORT_DB.prepare("SELECT * FROM experiment_observations ORDER BY period_start DESC LIMIT 200").all()).results;
 const names=new Map((report.designs??[]).map(d=>[d.design_id,d.title]));
 const label=p=>[names.get(p.design_id)??p.design_id,p.country,p.channel,p.variant].join(" · ");
 const lookup=new Map(plans.map(p=>[p.experiment_id,label(p)]));
 const options=plans.map(p=>'<option value="'+esc(p.experiment_id)+'">'+esc(label(p))+'</option>').join("");
 const cards=rows.map(r=>'<article><strong>'+esc(lookup.get(r.experiment_id)??r.experiment_id)+'</strong><p>Semana de '+esc(r.period_start)+'</p><div class="stats"><span>Impressões <b>'+r.impressions+'</b></span><span>Cliques <b>'+r.clicks+'</b></span><span>CTR <b>'+(r.impressions?(100*r.clicks/r.impressions).toFixed(2)+"%":"—")+'</b></span><span>Vendas <b>'+esc(r.sales)+'</b></span></div></article>').join("");
 return reply('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Performance Intelligence</title><style>*{box-sizing:border-box}body{background:#111116;color:#eee;font:16px system-ui;max-width:900px;margin:auto;padding:24px}a{color:#c8aaff}article,form{background:#211e29;border:1px solid #393344;border-radius:16px;padding:20px;margin:16px 0}label{display:block;margin:12px 0}input,select,button{width:100%;padding:12px;border-radius:8px;border:1px solid #51485e;background:#15131a;color:#eee;font:inherit}button{background:#bba1ef;color:#17121f;font-weight:700}.stats{display:grid;grid-template-columns:1fr 1fr;gap:12px}.stats b{display:block;font-size:24px}small{color:#bbb}</style><a href="/">Painel</a> · <a href="/studio">Creative Studio</a><h1>Performance Intelligence</h1><p>Resultados orgânicos informados manualmente. Compare períodos de sete dias equivalentes.</p>'+(options?'<form method="post"><h2>Registrar resultados</h2><label>Experimento<select name="id" required>'+options+'</select></label><label>Início da semana<input type="date" name="date" required></label><label>Impressões<input type="number" name="impressions" min="0" max="999999999" required></label><label>Cliques externos<input type="number" name="clicks" min="0" max="999999999" required></label><label>Vendas atribuídas (opcional)<input type="number" name="sales" min="0" max="999999999"></label><small>Salvar novamente a mesma semana substitui seus valores.</small><button>Salvar resultados</button></form>':'<p>Nenhum experimento elegível.</p>')+'<h2>Histórico</h2>'+(cards||'<p>Nenhuma observação registrada.</p>')+'</html>');
}
