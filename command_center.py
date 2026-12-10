"""Read-only local web dashboard, using only Python standard library."""
import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from orchestrator import run, ROOT
from publishing_engine import connect

SECTIONS = {"catalog":"Catálogo", "catalog_review":"Pendências do catálogo",
            "seo":"SEO", "market":"Pesquisa de mercado", "strategies":"Estratégias",
            "creative":"Estúdio criativo", "due_publications":"Publicações aprovadas e vencidas",
            "performance":"Desempenho", "adaptive":"Aprendizado adaptativo",
            "editorial_queue":"Fila editorial"}

def render(data):
    esc = html.escape
    cards = "".join('<article><small>'+esc(label)+'</small><strong>'+str(len(data.get(key,[])))+'</strong></article>'
                    for key,label in SECTIONS.items())
    sections = "".join('<details id="'+key+'"><summary>'+esc(label)+'</summary><pre>'+
                       esc(json.dumps(data.get(key,[]),ensure_ascii=False,indent=2))+
                       '</pre></details>' for key,label in SECTIONS.items())
    return """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShadowInk Command Center</title><style>
*{box-sizing:border-box}body{margin:0;background:#111116;color:#e8e5ed;font:16px system-ui}
main{max-width:1100px;margin:auto;padding:24px}header{border-bottom:1px solid #383340;padding-bottom:16px}
h1{font-size:clamp(24px,4vw,36px);margin:0}p,small{color:#b8b0c4}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:24px 0}
article,details{background:#1d1a24;border:1px solid #383340;border-radius:12px;padding:16px}
strong{display:block;font-size:30px;margin-top:8px}details{margin:10px 0}summary{cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;color:#d7c9ed}a{color:#d7c9ed}
</style></head><body><main><header><h1>ShadowInk Command Center</h1>
<p>Modo local · somente leitura · nenhuma ação externa</p></header>
<div class="grid">"""+cards+"</div><p>Atualizado: "+esc(data["generated_at"])+"</p>"+sections+"</main></body></html>"

def snapshot(db_path):
    db=connect(db_path)
    try:
        data=run(ROOT/"data/redbubble/designs.csv",ROOT/"data/market/keywords.csv",db)
        data["editorial_queue"]=[dict(r) for r in db.execute(
            "SELECT id,channel,scheduled_at,status FROM publications ORDER BY scheduled_at")]
        return data
    finally:
        db.close()

def handler_for(db_path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/","/api/report"):
                self.send_error(404)
                return
            try:
                data=snapshot(db_path)
                is_json=self.path=="/api/report"
                body=(json.dumps(data,ensure_ascii=False) if is_json else render(data)).encode("utf-8")
            except Exception:
                self.send_error(500,"Report generation failed; inspect local data")
                return
            self.send_response(200)
            self.send_header("Content-Type",("application/json" if is_json else "text/html")+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return Handler

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",type=Path,default=Path("shadowink.db"))
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler_for(args.db)) as server:
        print(f"http://127.0.0.1:{args.port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
