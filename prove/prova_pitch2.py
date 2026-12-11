"""Prova una tantum di PitchAPI. Scrive un riepilogo delle FORME dei dati (non i dati)
in prove/esito-pitch.txt. La chiave arriva dalla variabile d'ambiente PITCH_KEY."""
import json, os, sys, urllib.request, urllib.parse, urllib.error

BASE = "https://api.pitchapi.dev/v1"
KEY = os.environ.get("PITCH_KEY", "").strip()
out = []
quota = None

def log(titolo, dettaglio=""):
    out.append(titolo + ("\n" + dettaglio if dettaglio else ""))
    print(titolo)

def forma(v, prof=3):
    if v is None: return "null"
    if isinstance(v, list): return "[%d] %s" % (len(v), forma(v[0], prof-1) if v and prof > 0 else "")
    if isinstance(v, dict):
        if prof <= 0: return "{" + ",".join(list(v)[:12]) + "}"
        return "{" + " | ".join("%s: %s" % (k, forma(x, prof-1)) for k, x in list(v.items())[:18]) + "}"
    if isinstance(v, str): return json.dumps(v if len(v) <= 24 else v[:24] + "…", ensure_ascii=False)
    return str(v)

def primo_array(d):
    if isinstance(d, list): return d
    if isinstance(d, dict):
        for v in d.values():
            if isinstance(v, list): return v
    return []

def chiama(percorso):
    global quota
    req = urllib.request.Request(BASE + percorso, headers={"X-API-KEY": KEY, "User-Agent": "fantalitico-prova/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            quota = r.headers.get("X-Quota-Remaining", quota)
            return r.status, json.load(r), None
    except urllib.error.HTTPError as e:
        try: j = json.load(e)
        except Exception: j = None
        err = (j or {}).get("error")
        return e.code, j, ("%s: %s" % (err.get("code"), err.get("message")) if err else "HTTP %d" % e.code)
    except Exception as e:
        return 0, None, "rete: %s" % e


OUT="prove/esito-pitch2.txt"
def fine():
    open(OUT,"w").write("\n\n".join(out)+"\n"); sys.exit(0)
if not KEY: log("Manca PITCH_KEY"); fine()
LEGA="l_0ALvwF"
st,j,err=chiama("/leagues/%s/matches?season=%s"%(LEGA,urllib.parse.quote("2026/2027",safe="")))
M=sorted(primo_array(j.get("data")),key=lambda m:str(m.get("time_utc",""))) if not err else []
log("Partite giocate 2026/27: %d"%len(M), err or "")
# a. statistiche per giocatore: struttura completa
mid=M[-1]["id"]
st,j,err=chiama("/matches/%s/players"%mid)
P=primo_array(j.get("data")) if not err else []
log("a. /players della partita %s: %d giocatori"%(mid,len(P)), err or "")
gruppi={}
for p in P:
    for g in p.get("stats") or []:
        d=g.get("stats") or {}
        e=gruppi.setdefault(g.get("key"),{})
        for k in d: e[k]=e.get(k,0)+1
for g,e in gruppi.items():
    log("Gruppo %s (chiavi con n. giocatori)"%g, ", ".join("%s(%d)"%(k,n) for k,n in sorted(e.items())))
def stat_di(p):
    o={}
    for g in p.get("stats") or []:
        if g.get("key")=="top_stats": o=g.get("stats") or {}
    return o
esempi=[]
for p in P[:3]+P[-2:]:
    esempi.append("%s (%s): %s"%((p.get("player") or {}).get("name"),p.get("team_id"),json.dumps(stat_di(p),ensure_ascii=False)[:700]))
log("Esempi top_stats (3 primi, 2 ultimi)", "\n".join(esempi))
# b. un giocatore singolo
if P:
    pid=P[0]["player"]["id"]
    st,j,err=chiama("/matches/%s/players/%s"%(mid,pid))
    log("b. /players/{pid}", err or forma(j.get("data"),3))
# c. eventi: tutte le chiavi
st,j,err=chiama("/matches/%s/events"%mid)
E=(j.get("data") or {}).get("events",[]) if not err else []
chiavi=set()
for e in E: chiavi|=set(e)
log("c. Chiavi eventi", ", ".join(sorted(chiavi)))
# d. formazioni previste: partite future
for stato in ("upcoming","all"):
    st,j,err=chiama("/leagues/%s/matches?season=%s&status=%s"%(LEGA,urllib.parse.quote("2026/2027",safe=""),stato))
    A=sorted(primo_array(j.get("data")),key=lambda m:str(m.get("time_utc",""))) if not err else []
    fut=[m for m in A if str(m.get("status"))!="finished"]
    log("d. Partite con status=%s: %d (non finite: %d)"%(stato,len(A),len(fut)), err or ("Stati: %s\nProssime: %s"%(sorted({str(m.get('status')) for m in A}), [m.get("time_utc") for m in fut[:3]])))
    if fut:
        nid=fut[0]["id"]
        st,j,err=chiama("/matches/%s/lineups"%nid)
        if err: log("Formazione prevista %s"%nid, err)
        else:
            d=j.get("data") or {}
            h=d.get("home") or {}
            log("Formazione prevista %s"%nid,"confirmed=%s lineup_type=%s titolari=%d panchina=%d"%(h.get("confirmed"),h.get("lineup_type"),len(h.get("starters",[])),len(h.get("subs",[]))))
        break
# e. altri endpoint ipotizzati (404 innocui)
tid=(M[-1].get("home_team") or {}).get("id")
for pth in ["/teams/%s"%tid,"/teams/%s/players"%tid,"/leagues/%s"%LEGA,"/leagues/%s/standings"%LEGA,"/leagues/%s/teams"%LEGA,"/injuries","/leagues/%s/injuries"%LEGA]:
    st,j,err=chiama(pth)
    log("e. GET %s"%pth, ("ERRORE "+str(err)) if err else forma(j.get("data"),2))
log("Quota","Richieste ancora disponibili oggi: %s"%quota)
fine()
