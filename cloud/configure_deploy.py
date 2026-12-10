"""Generate deployment config only after verifying the existing Access policy."""
import json
import os
import pathlib
import urllib.request
import urllib.error

HOST = "intelligence.shadownink.com"
ACCOUNT = os.environ["CLOUDFLARE_ACCOUNT_ID"]
BASE = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}"

def get(path):
    req = urllib.request.Request(BASE + path, headers={
        "Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Cloudflare API {path}: HTTP {exc.code}. Check token permissions.") from None
    if not data.get("success"):
        raise SystemExit("Cloudflare API request failed: " + path)
    return data["result"]

apps = get("/access/apps?per_page=100")
def covers_host(app):
    if app.get("type") != "self_hosted":
        return False
    domains = [app.get("domain"), *(app.get("self_hosted_domains") or [])]
    domains.extend(d.get("uri") for d in (app.get("destinations") or [])
                   if isinstance(d, dict) and d.get("type") == "public")
    return any(isinstance(d, str) and d.lower().removeprefix("https://").rstrip("/") == HOST
               for d in domains)

matches = [a for a in apps if covers_host(a)]
print(f"Access discovery: {len(apps)} applications, {len(matches)} exact host matches; types: " +
      ", ".join(sorted({str(a.get("type")) for a in apps})))
if len(matches) != 1:
    raise SystemExit("Expected exactly one self-hosted Access application for the dashboard.")
app = matches[0]
policies = get("/access/apps/" + app["id"] + "/policies")
if len(policies) != 1 or policies[0].get("decision") != "allow":
    raise SystemExit("Expected exactly one Allow policy; review Access configuration.")
rules = policies[0].get("include", [])
if len(rules) != 1 or set(rules[0]) != {"email"}:
    raise SystemExit("Expected one explicit administrator email rule.")
email = rules[0]["email"]["email"]
org = get("/access/organizations")
issuer = org["auth_domain"].rstrip("/")
if not issuer.startswith("https://"):
    issuer = "https://" + issuer
if not issuer.endswith(".cloudflareaccess.com") or not app.get("aud") or "@" not in email:
    raise SystemExit("Invalid Access configuration.")
config = pathlib.Path("wrangler.toml").read_text()
config += "\n[[routes]]\npattern = " + json.dumps(HOST) + "\ncustom_domain = true\n"
config += "\n[vars]\n"
for key, value in {"ACCESS_ISSUER": issuer, "ACCESS_AUD": app["aud"], "ADMIN_EMAIL": email}.items():
    config += key + " = " + json.dumps(value) + "\n"
pathlib.Path("wrangler.generated.toml").write_text(config)
print("Access application and administrator rule verified; deployment configuration generated.")
