#!/usr/bin/env python3
"""Faux StudioMCP : JSON-RPC sur stdio, aucun port, aucun lien avec Studio."""
import json, os, sys, time, threading
time.sleep(float(os.environ.get("FAKE_BOOT", "0.3")))
lock = threading.Lock()
def out(m):
    with lock: sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
def later(d, m): time.sleep(d); out(m)
for line in sys.stdin:
    m = json.loads(line); i, me = m.get("id"), m.get("method")
    if me is None: out({"jsonrpc":"2.0","method":"notifications/message","params":{"data":m}}); continue
    if i is None: continue
    if os.environ.get("FAKE_MUET") and not os.path.exists(os.environ["FAKE_MUET"]):
        open(os.environ["FAKE_MUET"], "w").close(); time.sleep(60)   # muet au 1er lancement
    if me == "initialize":
        out({"jsonrpc":"2.0","id":i,"result":{"protocolVersion":m["params"].get("protocolVersion","2025-06-18"),"capabilities":{"tools":{}},"serverInfo":{"name":"Faux","version":"1"}}})
    elif me == "ping": out({"jsonrpc":"2.0","id":i,"result":{}})
    elif me == "tools/list": out({"jsonrpc":"2.0","id":i,"result":{"tools":[{"name":"echo","inputSchema":{"type":"object"}}]}})
    elif me == "tools/call":
        a = m["params"].get("arguments", {})
        if a.get("die"): os._exit(7)
        if a.get("gele"): time.sleep(60)                             # ne lit plus rien
        if a.get("brut"): out([1, "x"]); out(3)
        if a.get("gros"): out("x" * (65 * 1024 * 1024))
        if a.get("progres"): out({"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":m["params"]["_meta"]["progressToken"],"progress":1}})
        if a.get("demande"): out({"jsonrpc":"2.0","id":"q1","method":"elicitation/create","params":{"message":"ok ?"}})
        if m["params"]["name"] == "list_roblox_studios":
            out({"jsonrpc":"2.0","id":i,"result":{"content":[{"type":"text","text":'{"studios":[{"id":"1","name":"Ma place"}]}'}]}}); continue
        r = {"jsonrpc":"2.0","id":i,"result":{"content":[{"type":"text","text":str(a.get("text"))}],"pid":os.getpid()}}
        if a.get("hang"): continue
        threading.Thread(target=later, args=(a.get("delay", 0), r), daemon=True).start()
    else: out({"jsonrpc":"2.0","id":i,"error":{"code":-32601,"message":me}})
