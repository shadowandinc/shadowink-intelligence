const repo="https://api.github.com/repos/shadowandinc/shadowink-intelligence";
const jobs={"deploy-cloudflare.yml":"Atualizar relatório e painel","render-campaigns.yml":"Gerar vídeos de campanhas"};
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
export async function operations(request,env,headers){
 const token=env.GITHUB_ACTIONS_TOKEN;
 const url=new URL(request.url);
 const active=run=>["queued","in_progress","waiting","requested","pending"].includes(run.status);
 const statusLabels={queued:"Na fila",in_progress:"Processando",waiting:"Aguardando",requested:"Solicitado",pending:"Pendente",success:"Concluído",failure:"Falhou",cancelled:"Cancelado",skipped:"Ignorado",timed_out:"Tempo esgotado"};
 const response=(body,status=200)=>new Response(body,{status,headers:{...headers,"Content-Type":"text/html; charset=utf-8"}});
 const api=(path,opts={})=>fetch(repo+path,{...opts,redirect:"error",headers:{Authorization:"Bearer "+token,Accept:"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"ShadowInk-Intelligence","Content-Type":"application/json"}});
 if(request.method==="POST"){
  if(request.headers.get("Origin")!==url.origin)return response("Origem inválida",403);
  if(!token)return response("Integração não configurada",503);
  const job=(await request.formData()).get("workflow");
  if(!Object.hasOwn(jobs,job))return response("Operação inválida",400);
  try{
   const check=await api("/actions/workflows/"+job+"/runs?per_page=10&branch=main");
   if(!check.ok)return response("Não foi possível verificar execuções existentes: "+check.status,502);
   if(((await check.json()).workflow_runs||[]).some(active))return new Response(null,{status:303,headers:{...headers,Location:"/operations?busy=1"}});
   const r=await api("/actions/workflows/"+job+"/dispatches",{method:"POST",body:JSON.stringify({ref:"main"})});
   if(!r.ok)return response("GitHub recusou a operação: "+r.status,502);
   return new Response(null,{status:303,headers:{...headers,Location:"/operations?submitted=1"}});
  }catch{return response("Falha de comunicação com GitHub",502);}
 }
 if(request.method!=="GET")return response("Método inválido",405);
 let cards="";
 for(const [job,label] of Object.entries(jobs)){
  let available=false;
  let history="<p>Configure a integração para consultar execuções.</p>";
  if(token)try{
   const r=await api("/actions/workflows/"+job+"/runs?per_page=5&branch=main");
   if(!r.ok)throw Error();
   const data=await r.json();
   available=!(data.workflow_runs||[]).some(active);
   history=(data.workflow_runs||[]).map(run=>"<p><a href=\"https://github.com/shadowandinc/shadowink-intelligence/actions/runs/"+encodeURIComponent(String(run.id))+"\">#"+esc(run.run_number)+"</a> · "+esc(statusLabels[run.conclusion||run.status]||run.status)+" · "+esc(run.created_at)+"</p>").join("")||"<p>Nenhuma execução.</p>";
  }catch{history="<p>Não foi possível consultar o GitHub.</p>";}
  cards+='<section><h2>'+esc(label)+'</h2><form method="post" action="/operations"><input type="hidden" name="workflow" value="'+job+'"><button '+(available?"":"disabled")+'>Executar</button></form>'+history+'</section>';
 }
 return response('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Operações</title></head><body><h1>Operações</h1><p>Processamento privado. Nenhum conteúdo será publicado automaticamente.</p>'+(token?'':'<p>Integração pendente: configure o segredo GITHUB_ACTIONS_TOKEN no Worker, com acesso Actions de leitura e escrita apenas neste repositório.</p>')+(url.searchParams.has("busy")?'<p>Já existe uma execução ativa. Aguarde a conclusão.</p>':'')+(url.searchParams.has("submitted")?'<p>Solicitação enviada. Atualize para acompanhar a execução.</p>':'')+'<p><a href="/operations">Atualizar status</a></p>'+cards+'</body></html>');
}
