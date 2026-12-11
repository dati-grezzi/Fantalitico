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

if not KEY:
    log("Manca il segreto PITCH_KEY"); sys.exit(1)

st, j, err = chiama("/leagues")
if err: log("1. /leagues fallita", err); open("prove/esito-pitch.txt", "w").write("\n\n".join(out)); sys.exit(0)
lista = primo_array(j.get("data"))
log("1. Campionati: %d" % len(lista), "Forma: " + forma(lista[0] if lista else None, 2))
sa = [l for l in lista if "serie a" in str(l.get("name", "")).lower() and str(l.get("country_code", "")).lower().startswith("it")]
if not sa:
    log("2. Serie A non trovata", "Italia: " + " · ".join("%s %s" % (l.get("id"), l.get("name")) for l in lista if "it" == str(l.get("country_code", "")).lower()))
    open("prove/esito-pitch.txt", "w").write("\n\n".join(out)); sys.exit(0)
L = sa[0]
log("2. Serie A: %s" % L.get("id"), "is_free: %s\nStagioni: %s" % (L.get("is_free"), L.get("seasons")))

ultima = None
for s, nome in (("2026/2027", "corrente"), ("2025/2026", "precedente")):
    st, j, err = chiama("/leagues/%s/matches?season=%s" % (L["id"], urllib.parse.quote(s, safe="")))
    if err: log("3. Partite %s (%s) non disponibili" % (nome, s), err); continue
    M = primo_array(j.get("data"))
    M.sort(key=lambda m: str(m.get("time_utc", "")))
    log("3. Partite %s (%s): %d" % (nome, s, len(M)),
        "Stati: %s\nForma: %s\nPrima: %s · Ultima: %s" % (sorted({str(m.get("status")) for m in M}), forma(M[0] if M else None, 2),
        M[0].get("time_utc") if M else "-", M[-1].get("time_utc") if M else "-"))
    if nome == "corrente" and M: ultima = M[-1]
    if nome == "precedente" and M: prima_prec = M[0]

if not ultima: log("Nessuna partita su cui provare il resto"); open("prove/esito-pitch.txt", "w").write("\n\n".join(out)); sys.exit(0)
mid = ultima["id"]
log("Partita usata", "%s · %s %s-%s %s · %s" % (mid, (ultima.get("home_team") or {}).get("name"), ultima.get("score_home"), ultima.get("score_away"), (ultima.get("away_team") or {}).get("name"), ultima.get("time_utc")))

st, j, err = chiama("/matches/%s/lineups" % mid)
pid = None
if err: log("4. Formazioni non disponibili", err)
else:
    d = j.get("data") or {}
    def lato(x): return "%d titolari, %d panchina" % (len((x or {}).get("starters", [])), len((x or {}).get("subs", [])))
    log("4. Formazioni: %s | %s" % (lato(d.get("home")), lato(d.get("away"))),
        "confirmed: %s\nForma titolare: %s\nForma panchinaro: %s" % ((d.get("home") or {}).get("confirmed"),
        forma(((d.get("home") or {}).get("starters") or [None])[0], 2), forma(((d.get("home") or {}).get("subs") or [None])[0], 2)))
    s0 = ((d.get("home") or {}).get("starters") or [None])[0]
    pid = s0 and s0.get("player_id")

st, j, err = chiama("/matches/%s/events" % mid)
if err: log("5. Eventi non disponibili", err)
else:
    d = j.get("data")
    E = d.get("events", []) if isinstance(d, dict) else primo_array(d)
    tipi = {}
    for e in E: tipi[str(e.get("event_type"))] = tipi.get(str(e.get("event_type")), 0) + 1
    gol = next((e for e in E if "goal" in str(e.get("event_type", "")).lower()), None)
    sost = next((e for e in E if "sub" in str(e.get("event_type", "")).lower()), None)
    log("5. Eventi: %d" % len(E), "Tipi: %s\nForma gol: %s\nForma cambio: %s" % (tipi, forma(gol or (E[0] if E else None), 3), forma(sost, 3)))

st, j, err = chiama("/matches/%s/players" % mid)
if err: log("6. Statistiche giocatori non disponibili", err)
else:
    P = primo_array(j.get("data"))
    p0 = P[0] if P else {}
    chiavi = []
    def cerca(v):
        if isinstance(v, list):
            for x in v:
                if isinstance(x, dict) and "key" in x and "value" in x:
                    if x["key"] not in chiavi: chiavi.append(x["key"])
                else: cerca(x)
        elif isinstance(v, dict):
            for x in v.values(): cerca(x)
    for p in P[:6]: cerca(p)
    log("6. Statistiche per giocatore: %d" % len(P), "Forma: %s\nChiavi stat (primi 6 giocatori): %s" % (forma(p0, 3), ", ".join(map(str, chiavi))))

if pid:
    st, j, err = chiama("/players/%s" % pid)
    log("7. Profilo giocatore %s" % pid, err or forma(j.get("data"), 2))
else: log("7. Profilo giocatore", "player_id non trovato")

log("Quota", "Richieste ancora disponibili oggi: %s" % quota)
open("prove/esito-pitch.txt", "w").write("\n\n".join(out) + "\n")
