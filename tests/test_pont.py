#!/usr/bin/env python3
"""Tests du pont avec un faux StudioMCP, dans un dossier isolé.
Ne touche ni au pont en service, ni au port 13469, ni à Studio.
  test_pont.py <nom>   un test ;  test_pont.py   tous, en parallèle"""
import glob, json, os, queue, re, shutil, signal, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
ICI = os.path.dirname(os.path.abspath(__file__))
PONT = os.path.join(ICI, "..", "studio-mcp-bridge")
ANCIENS = sorted(glob.glob(os.path.join(ICI, "..", "sauvegardes", "studio-mcp-bridge.*")))
FAUX = [sys.executable, ICI + "/faux_studio.py"]

ENVS = []
class Env:
    def __init__(self, **kw):
        self.d = tempfile.mkdtemp(prefix="pt")
        os.mkdir(self.d + "/.cache")
        self.e = {**os.environ, "XDG_RUNTIME_DIR": self.d, "HOME": self.d, "STUDIO_MCP_BRIDGE_LANG": "fr",
                  "STUDIO_MCP_BRIDGE_CHILD": json.dumps(FAUX), **kw}
        self.cl = []; ENVS.append(self)
    def client(self, pont=PONT):
        c = Cl(self, pont); self.cl.append(c); return c
    def pid(self): return int(open(self.d + "/studio-mcp-bridge.pid").read())
    def log(self): return open(self.d + "/.cache/studio-mcp-bridge.log").read()
    def cmd(self, *a): return subprocess.run([sys.executable, PONT, *a], env=self.e, capture_output=True, text=True).stdout.strip()
    def stop(self): self.cmd("--stop")
    def fin(self):
        ENVS.remove(self)
        for c in self.cl: c.p.stdin.close()
        for c in self.cl: c.p.wait(5)          # le client doit s'arrêter avec Claude
        self.stop(); time.sleep(.3); shutil.rmtree(self.d, ignore_errors=True)

class Cl:
    def __init__(self, env, pont):
        self.p = subprocess.Popen([sys.executable, pont], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, env=env.e)
        self.q = queue.Queue(); self.n = 0; self.got = {}
        threading.Thread(target=lambda: [self.q.put(json.loads(l)) for l in self.p.stdout], daemon=True).start()
    def tx(self, method, params=None):
        self.n += 1
        self.p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method,
                                        "params": params or {}}) + "\n").encode()); self.p.stdin.flush()
        return self.n
    def rx(self, i, t=10):
        end = time.time() + t
        while i not in self.got:
            m = self.q.get(timeout=max(.01, end - time.time()))
            if "method" in m: continue
            assert m.get("id") not in self.got, "réponse en double"
            self.got[m.get("id")] = m
        return self.got[i]
    def attend(self, method, t=5):
        "première notification ou requête reçue avec cette méthode, sinon None"
        end = time.time() + t
        while time.time() < end:
            try: m = self.q.get(timeout=max(.01, end - time.time()))
            except queue.Empty: return None
            if m.get("method") == method: return m
            if "method" not in m: self.got[m.get("id")] = m
    def init(self, sonde=True, t=10, version="2025-06-18", caps=None):
        if sonde: self.tx("server/discover")
        i = self.tx("initialize", {"protocolVersion": version, "capabilities": caps or {},
                                   "clientInfo": {"name": "t", "version": "1"}})
        r = self.rx(i, t); assert "result" in r, r
        self.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); self.p.stdin.flush(); return r["result"]
    def call(self, **a): return self.tx("tools/call", {"name": "echo", "arguments": a})
    def echo(self, txt, t=10):
        r = self.rx(self.call(text=txt), t); assert r["result"]["content"][0]["text"] == txt, r

def demarrage_froid():
    "11 sessions avec sonde, StudioMCP lent (3 s)"
    e = Env(FAKE_BOOT="3"); t = time.time(); cs = [e.client() for _ in range(11)]
    th = [threading.Thread(target=c.init) for c in cs]; [x.start() for x in th]; [x.join() for x in th]
    for k, c in enumerate(cs): c.echo(f"s{k}")
    d = time.time() - t; assert d < 12, d
    e.fin(); return f"11/11 connectées en {d:.1f} s"
def plusieurs_clients():
    "10 sessions, mêmes identifiants, 200 appels mêlés"
    e = Env(); cs = [e.client() for _ in range(10)]; [c.init() for c in cs]
    ids = [(c, c.call(text=f"{k}-{j}", delay=.02 * ((j * 7 + k) % 5)), f"{k}-{j}") for j in range(20) for k, c in enumerate(cs)]
    for c, i, w in ids: assert c.rx(i)["result"]["content"][0]["text"] == w
    e.fin(); return "200/200 réponses à la bonne session"
def _coupure(tuer):
    e = Env(); cs = [e.client() for _ in range(5)]; [c.init() for c in cs]
    pids = set()
    for tour in range(3):
        a = [c.call(text="x", delay=30) for c in cs]; time.sleep(.3)
        pids.add(e.pid()); tuer(e); t = time.time()
        for c, i in zip(cs, a): assert "error" in c.rx(i)
        for k, c in enumerate(cs): c.echo(f"{tour}{k}", 15)
        d = time.time() - t
    pids.add(e.pid()); assert len(pids) == 4 and all(c.p.poll() is None for c in cs)
    e.fin(); return f"3 coupures, 5/5 sessions revenues seules (dernière : {d:.1f} s)"
def demon_tue(): "démon tué brutalement"; return _coupure(lambda e: os.kill(e.pid(), signal.SIGKILL))
def demon_redemarre(): "démon redémarré par --restart"; return _coupure(lambda e: e.cmd("--restart"))
def studiomcp_plante():
    "StudioMCP plante pendant des appels"
    e = Env(); a, b = e.client(), e.client(); a.init(); b.init()
    i = b.call(text="x", delay=30); j = a.call(die=1)
    assert "error" in a.rx(j) and "error" in b.rx(i); t = time.time()
    a.echo("ok"); b.echo("ok"); e.fin(); return f"reprise en {time.time() - t:.1f} s"
def mise_a_jour():
    "StudioMCP introuvable puis de retour"
    d = tempfile.mkdtemp(prefix="pm"); exe = d + "/studio"
    e = Env(STUDIO_MCP_BRIDGE_CHILD=json.dumps([exe])); c = e.client(); time.sleep(4)
    with open(exe + ".t", "w") as f: f.write(f'#!/bin/sh\nexec "{FAUX[0]}" "{FAUX[1]}"\n')
    os.chmod(exe + ".t", 0o755); os.rename(exe + ".t", exe)
    c.init(); c.echo("ok"); assert "lancement impossible" in e.log(); e.fin(); shutil.rmtree(d); return "connexion dès le retour du fichier"
def pas_pret():
    "StudioMCP jamais prêt : erreur claire, sonde et ping répondent"
    e = Env(FAKE_BOOT="60", STUDIO_MCP_BRIDGE_READY_TIMEOUT="3"); c = e.client()
    t = time.time(); assert c.rx(c.tx("server/discover"))["error"]["code"] == -32601
    i = c.tx("tools/list"); assert "result" in c.rx(c.tx("ping")); d = time.time() - t
    assert "error" in c.rx(i); assert d < 2, d; e.fin(); return f"sonde et ping en {d:.1f} s"
def versions_melangees():
    "nouveau client + ancien démon, puis ancien client + nouveau démon"
    for src in ANCIENS:
        d = tempfile.mkdtemp(prefix="pa"); vieux = d + "/studio-mcp-bridge"
        # La toute première version ignorait le faux StudioMCP : l'imposer, sinon
        # le test lancerait le vrai.
        t = open(src).read(); k = t.rindex("\nif __name__")
        with open(vieux, "w") as f: f.write(t[:k] + "\ndef child_cmd(): return json.loads(os.environ['STUDIO_MCP_BRIDGE_CHILD'])\n" + t[k:])
        e = Env(); o = e.client(vieux); o.init(sonde=False); n = e.client(); n.init(); o.echo("a"); n.echo("b")
        assert "autre version" in e.cmd("--status"); e.fin()
        e = Env(); n = e.client(); n.init(); o = e.client(vieux); o.init(sonde=False); o.echo("a"); n.echo("b"); e.fin()
        shutil.rmtree(d)
    return f"les deux sens marchent avec {len(ANCIENS)} ancienne(s) version(s)"
def reponse_illisible():
    "messages inattendus ignorés ; réponse de 65 Mo : relance au lieu d'un blocage"
    e = Env(); c = e.client(); c.init(); i = c.call(text="a", brut=1); assert "result" in c.rx(i)
    i = c.call(text="b", gros=1); assert "peut-être été exécutée" in c.rx(i)["error"]["message"]
    t = time.time(); c.echo("ok", 15); e.fin(); return f"reprise en {time.time() - t:.1f} s"
def studiomcp_muet():
    "StudioMCP muet au démarrage : relancé"
    e = Env(STUDIO_MCP_BRIDGE_INIT_TIMEOUT="2"); e.e["FAKE_MUET"] = e.d + "/muet"
    c = e.client(); t = time.time(); c.init(t=20); c.echo("ok"); e.fin(); return f"connecté en {time.time() - t:.1f} s"
def studiomcp_fige():
    "StudioMCP se fige en service : relancé"
    e = Env(STUDIO_MCP_BRIDGE_PING_INTERVAL="1", STUDIO_MCP_BRIDGE_PING_TIMEOUT="2"); c = e.client(); c.init()
    time.sleep(2.5); i = c.call(text="x", gele=1); assert "error" in c.rx(i, 15); c.echo("ok", 15)
    assert "figé" in e.log(); e.fin(); return "détecté et relancé"
def appel_perdu():
    "un appel sans réponse finit par une erreur, sans relancer StudioMCP ; un appel qui progresse continue"
    e = Env(STUDIO_MCP_BRIDGE_CALL_TIMEOUT="2"); c = e.client(); c.init(); t = time.time()
    i = c.call(hang=1); assert "error" in c.rx(i); d = time.time() - t; c.echo("ok")
    assert d < 5 and e.log().count("lancement de") == 1; e.fin(); return f"erreur après {d:.1f} s"
def messages_surs():
    "une action déjà envoyée n'est jamais présentée comme rejouable"
    e = Env(); c = e.client(); c.init(); i = c.call(text="x", delay=30); time.sleep(.3); os.kill(e.pid(), signal.SIGKILL)
    m = c.rx(i)["error"]["message"]; assert "peut-être été exécutée" in m, m; c.echo("ok"); e.fin(); return m[:40] + "..."
def progression():
    "même jeton dans deux sessions : chacune ne reçoit que la sienne"
    e = Env(); a, b = e.client(), e.client(); a.init(); b.init()
    a.tx("tools/call", {"name": "echo", "arguments": {"text": "x", "progres": 1}, "_meta": {"progressToken": "j"}})
    m = a.attend("notifications/progress"); assert m["params"]["progressToken"] == "j", m
    assert b.attend("notifications/progress", 1) is None; e.fin(); return "bien séparée"
def arret_definitif():
    "--stop tient avec une session ouverte ; --start la fait revenir ; une nouvelle session aussi"
    e = Env(); c = e.client(); c.init(); e.stop(); time.sleep(2.5); assert e.cmd("--status") == "démon arrêté"
    assert "arrêté par l'utilisateur" in c.rx(c.call(text="x"))["error"]["message"]
    e.cmd("--start"); time.sleep(1.5); c.echo("ok"); e.stop(); d = e.client(); d.init(); c.echo("ok2"); e.fin(); return "arrêt respecté"
def outils_a_jour():
    "les sessions relisent la liste d'outils après une relance de StudioMCP ou du démon"
    e = Env(); c = e.client(); assert c.init()["capabilities"]["tools"]["listChanged"] is True
    c.call(die=1); assert c.attend("notifications/tools/list_changed", 10); c.echo("a")
    e.cmd("--restart"); assert c.attend("notifications/tools/list_changed", 10); c.echo("b"); e.fin(); return "prévenues dans les deux cas"
def protocole():
    "chaque session garde sa version ; les lots JSON-RPC passent"
    e = Env(); a, b = e.client(), e.client(); assert a.init()["protocolVersion"] == "2025-06-18"
    assert b.init(version="2024-11-05")["protocolVersion"] == "2024-11-05"
    b.p.stdin.write(b'[{"jsonrpc":"2.0","id":90,"method":"ping"},5,{"jsonrpc":"2.0","id":91,"method":"tools/list"}]\nnull\n'); b.p.stdin.flush()
    assert "result" in b.rx(90) and "result" in b.rx(91); e.fin(); return "ok"
def demande_a_l_ia():
    "une demande de StudioMCP va à la session concernée, et sa réponse revient"
    e = Env(); a, b = e.client(), e.client(); a.init(caps={"elicitation": {}}); b.init(caps={"elicitation": {}})
    a.call(text="x", demande=1, delay=3); m = a.attend("elicitation/create"); assert m
    a.p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": {"action": "accept"}}) + "\n").encode()); a.p.stdin.flush()
    r = a.attend("notifications/message")["params"]["data"]; assert r["id"] == "q1" and r["result"]["action"] == "accept", r
    time.sleep(.3); b.q.queue.clear(); i = b.call(text="y", delay=2); a.call(text="x", demande=1, delay=2)   # deux sessions actives : doute
    r = b.attend("notifications/message")["params"]["data"]; assert "error" in r, r; e.fin(); return "transmise, refusée en cas de doute"
def demon_injoignable():
    "le démon ne peut pas démarrer : erreur claire au lieu d'une attente sans fin"
    e = Env(STUDIO_MCP_BRIDGE_UNREACHABLE="1"); os.mkdir(e.d + "/studio-mcp-bridge.sock"); c = e.client()
    m = c.rx(c.tx("initialize"), 25)["error"]["message"]; assert "ne démarre pas" in m, m
    e2 = Env(); e2.e["XDG_RUNTIME_DIR"] = e2.d + "/absent"; c2 = e2.client(); c2.init(); c2.echo("ok"); e2.fin(); e.fin(); return "ok, et dossier absent créé"
def journal():
    "le journal ne dépasse pas sa taille"
    e = Env(STUDIO_MCP_BRIDGE_LOG_MAX="5000")
    with open(e.d + "/.cache/studio-mcp-bridge.log", "w") as f: f.write("x" * 9000)
    c = e.client(); c.init(); assert len(e.log()) < 5000 and os.path.getsize(e.d + "/.cache/studio-mcp-bridge.log.1") >= 9000; e.fin(); return "ok"
def interface():
    "état détaillé, interface protégée, boutons"
    e = Env(); c = e.client(); c.init(); c.echo("a"); s = json.loads(e.cmd("--status", "--json"))
    assert s["studio"]["places"] == ["Ma place"] and s["sessions"][0]["calls"] == 1 and s["sessions"][0]["pending"] == 0 and s["studiomcp"]["state"] == "ready", s
    p = subprocess.Popen([sys.executable, PONT, "--ui", "--no-browser"], env=e.e, stdout=subprocess.PIPE, text=True)
    try:
        base, jeton = re.search(r"(http\S+/)#(\S+)", p.stdout.readline()).groups()
        def req(chemin, m="GET", **h):
            try: return urllib.request.urlopen(urllib.request.Request(base + chemin, method=m, headers=h), timeout=20).read().decode()
            except urllib.error.HTTPError as x: return x.code
        assert "<!DOCTYPE html>" in req("") and jeton not in req("")
        assert req("api/status") == 403 and req("api/stop", "POST") == 403 and req("", Host="mechant.example") == 403
        k = {"X-Token": jeton}; assert json.loads(req("api/status", **k))["running"] and "démon" in json.loads(req("api/log", **k))["text"]
        req("api/restart-studiomcp", "POST", **k); c.echo("b", 15)
        req("api/stop", "POST", **k); assert not json.loads(req("api/status", **k))["running"]
        req("api/start", "POST", **k); time.sleep(1.5); c.echo("c")
    finally: p.kill()
    e.fin(); return "ok"
def orphelins():
    "les restes d'un ancien pont sont arrêtés, jamais Studio"
    import importlib.machinery, importlib.util
    l = importlib.machinery.SourceFileLoader("pont", PONT); m = importlib.util.module_from_spec(importlib.util.spec_from_loader("pont", l)); l.exec_module(m)
    d = tempfile.mkdtemp(prefix="po")
    ps = [subprocess.Popen(["bwrap", "-c", "import time; time.sleep(30)", f"WINEPREFIX={d}/prefixes/{x}"], executable=sys.executable) for x in ("studiomcp", "studio")]
    try:
        time.sleep(.5); threading.Thread(target=ps[0].wait, daemon=True).start()
        assert m.tuer_orphelins(d) == 1; time.sleep(.2); assert ps[0].poll() is not None and ps[1].poll() is None
    finally: [p.kill() for p in ps]; shutil.rmtree(d)
    return "ok"
TESTS = [demarrage_froid, plusieurs_clients, demon_tue, demon_redemarre, studiomcp_plante, mise_a_jour, pas_pret, reponse_illisible,
         studiomcp_muet, studiomcp_fige, appel_perdu, messages_surs, progression, arret_definitif, outils_a_jour, protocole,
         demande_a_l_ia, demon_injoignable, journal, interface, orphelins] + ([versions_melangees] if ANCIENS else [])
if len(sys.argv) > 1:
    try: print(globals()[sys.argv[1]]())
    finally:
        for e in list(ENVS): e.fin()           # test raté : ne rien laisser tourner
else:
    # Par lots, selon la machine : tout lancer d'un coup fausserait les tests de durée.
    ko, lot = 0, max(4, min(os.cpu_count() or 4, 11))
    for k in range(0, len(TESTS), lot):
        ps = [(t, subprocess.Popen([sys.executable, "-B", __file__, t.__name__], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for t in TESTS[k:k + lot]]
        for t, p in ps:
            try: o = p.communicate(timeout=50)[0].strip()
            except subprocess.TimeoutExpired: p.kill(); o = "délai dépassé"
            ko += p.returncode != 0; print("OK   " if p.returncode == 0 else "ÉCHEC", t.__name__, ":", o[-900:], flush=True)
    print(f"{len(TESTS) - ko}/{len(TESTS)} réussis"); sys.exit(ko)
