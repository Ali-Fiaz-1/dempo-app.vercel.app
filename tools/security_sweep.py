# Usage: python tools/security_sweep.py  (API on http://localhost:8010 with demo data; run from the repo root). Part 5.2.
import httpx,re,json
pw=re.search(r"SEED_PASSWORD=(.*)",open("backend/.env.example").read()).group(1).strip().strip('"\'')
import sys
B=sys.argv[1] if len(sys.argv)>1 else "http://localhost:8010"; c=httpx.Client(timeout=60,base_url=B)
spec=c.get("/openapi.json").json()
def tok(e): return {"Authorization":"Bearer "+c.post("/api/v1/auth/login",json={"email":e,"password":pw}).json()["access_token"]}
emp=tok("employee@dempo.test"); adm=tok("admin@dempo.test")
open_ok={"/health","/api/v1/auth/login","/api/v1/auth/refresh","/api/v1/auth/forgot-password","/api/v1/auth/reset-password","/api/v1/auth/set-password","/api/v1/auth/logout","/api/v1/push/public-key","/api/v1/system/cron/tick","/api/v1/system/cron/nightly"}
def fill(p): return re.sub(r"\{[^}]+\}","00000000-0000-0000-0000-000000000000",p)
unauth=[];empleak=[];n=0
for p,ms in spec["paths"].items():
    for m in ms:
        if m not in("get","post","put","patch","delete"): continue
        n+=1; u=fill(p)
        if p not in open_ok and p!="/":
            r=c.request(m,u)
            if r.status_code not in(401,403): unauth.append((m,p,r.status_code))
        # employee against admin-ish paths: report any 2xx/5xx
        if any(k in p for k in("/settings","/users","/roles","/audit","/branches","/webhooks","/system/run","/threshold")) and m!="get":
            r=c.request(m,u,headers=emp,json={})
            if r.status_code<400 or r.status_code>=500: empleak.append((m,p,r.status_code))
print("operations",n); print("reachable WITHOUT token:",unauth); print("employee write on admin paths not rejected:",empleak)
# cron secret
print("cron no secret:",c.get("/api/v1/system/cron/tick").status_code, "wrong:",c.get("/api/v1/system/cron/tick",headers={"Authorization":"Bearer x"}).status_code)
# headers
h=c.get("/health").headers; print({k:h.get(k) for k in("x-content-type-options","strict-transport-security","x-frame-options","referrer-policy")})
# login lockout
for i in range(7): r=c.post("/api/v1/auth/login",json={"email":"manager.karachi@dempo.test","password":"wrong"})
print("after 7 bad logins:",r.status_code, r.json().get("detail") if r.status_code!=200 else "")
r=c.post("/api/v1/auth/login",json={"email":"manager.karachi@dempo.test","password":pw}); print("correct password while locked:",r.status_code)
# input validation / SQLi-ish
print("sqli-ish login:",c.post("/api/v1/auth/login",json={"email":"' OR 1=1 --","password":"x"}).status_code)
print("search injection:",c.get("/api/v1/employees",headers=adm,params={"search":"' OR 1=1; --"}).status_code)
# CNIC not in plain text
r=c.get("/api/v1/employees",headers=adm,params={"page_size":50}); print("employees list 200:",r.status_code, "raw cnic digits pattern in list:", bool(re.search(r"\d{5}-\d{7}-\d",r.text)))
# employee sees only self
r=c.get("/api/v1/employees",headers=emp); print("employee list:",r.status_code, len(r.json().get("items",[])) if r.status_code==200 else "")
# CORS
r=c.options("/api/v1/auth/login",headers={"Origin":"https://evil.example","Access-Control-Request-Method":"POST"}); print("CORS evil origin allowed:",r.headers.get("access-control-allow-origin"))
