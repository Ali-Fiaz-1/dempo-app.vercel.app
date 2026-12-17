# Usage: python tools/load_test.py http://localhost:8000 100 3   (base URL, users, rounds). Needs the demo data. Run from the repo root.
import httpx,re,time,threading,statistics,sys
pw=re.search(r"SEED_PASSWORD=(.*)",open("backend/.env.example").read()).group(1).strip().strip('"\'')
B=sys.argv[1]; N=int(sys.argv[2]); ROUNDS=int(sys.argv[3])
accts=["admin@dempo.test","hr@dempo.test","manager.lahore@dempo.test","employee@dempo.test"]
paths=["/api/v1/auth/me","/api/v1/dashboard/summary","/api/v1/live/status","/api/v1/notifications","/api/v1/alerts?page_size=25","/api/v1/scores/rankings?period=day","/api/v1/employees?page_size=25","/api/v1/attendance/daily"]
per={};lat=[];errs=[];login_lat=[];lock=threading.Lock()
import random
def user(i):
    time.sleep(random.uniform(0,30))
    c=httpx.Client(timeout=60,base_url=B)
    t=time.time(); r=c.post("/api/v1/auth/login",json={"email":accts[i%4],"password":pw}); dt=time.time()-t
    with lock: login_lat.append(dt)
    if r.status_code!=200:
        with lock: errs.append(("login",r.status_code)); return
    h={"Authorization":"Bearer "+r.json()["access_token"]}
    for _ in range(ROUNDS):
        for p in paths:
            t=time.time()
            try: r=c.get(p,headers=h); ok=r.status_code<400 or r.status_code==403
            except Exception as e: r=None; ok=False
            dt=time.time()-t
            with lock:
                lat.append(dt); per.setdefault(p,[]).append(dt)
                if not ok: errs.append((p,getattr(r,"status_code","exc")))
            time.sleep(3)
ths=[threading.Thread(target=user,args=(i,)) for i in range(N)]
t0=time.time(); [t.start() for t in ths]; [t.join() for t in ths]
q=lambda a,p: sorted(a)[int(len(a)*p)-1]
print(f"users={N} requests={len(lat)} wall={time.time()-t0:.0f}s errors={len(errs)} {errs[:5]}")
print(f"page requests: p50={statistics.median(lat):.2f}s p95={q(lat,.95):.2f}s max={max(lat):.2f}s  under2s={100*sum(1 for x in lat if x<2)/len(lat):.1f}%")
print(f"logins: p50={statistics.median(login_lat):.2f}s p95={q(login_lat,.95):.2f}s max={max(login_lat):.2f}s")

for k,v in per.items(): print(f'  {k:45s} p50={statistics.median(v):.2f} p95={q(v,.95):.2f}')
