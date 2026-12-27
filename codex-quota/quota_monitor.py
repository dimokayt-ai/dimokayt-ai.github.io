#!/usr/bin/env python3
"""Read-only, local Codex quota reader. Python 3.9+, no third-party packages."""
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

VERSION = "1.0.0"
DASHBOARD = "https://dimokayt-ai.github.io/codex-quota/"
MAX_LINE = 2 * 1024 * 1024
TIMEOUT = 18
ALLOWED_PLANS = {"free", "go", "plus", "pro", "business", "team",
                 "enterprise", "edu", "unknown", "pro100", "pro200", "pro500",
                 "businessstandard", "businesspremium"}

class QuotaError(Exception):
    pass

def _num(value, low, high):
    return value if type(value) in (int,float) and low <= value <= high and math.isfinite(value) else None

def sanitize(result):
    """Allowlist only shared quota windows; discard all account/credit/auth identifiers."""
    if not isinstance(result, dict):
        raise QuotaError("Codex did not return quota data.")
    buckets = result.get("rateLimitsByLimitId")
    shared = buckets.get("codex") if isinstance(buckets, dict) else None
    if not isinstance(shared, dict) or shared.get("limitId") not in (None, "codex"):
        shared = None
        candidate = result.get("rateLimits")
        if isinstance(candidate, dict) and candidate.get("limitId") in (None, "codex"):
            shared = candidate
    if not isinstance(shared, dict):
        raise QuotaError("Shared Codex quota unavailable for this account.")
    windows = []
    for key in ("primary", "secondary"):
        w = shared.get(key)
        if not isinstance(w, dict):
            continue
        used = _num(w.get("usedPercent"), 0, 100)
        duration = _num(w.get("windowDurationMins"), 1, 525600)
        reset = _num(w.get("resetsAt"), 0, 4102444800)
        if used is None or type(duration) is not int:
            continue
        windows.append({"durationMinutes": int(duration), "remainingPercent": round(100-used, 3),
                        "resetsAt": int(reset) if reset is not None else None})
    if not windows:
        raise QuotaError("Codex did not provide rolling quota windows.")
    windows.sort(key=lambda w:w["durationMinutes"])
    plan = shared.get("planType")
    plan = plan.lower() if isinstance(plan,str) else "unknown"
    if plan not in ALLOWED_PLANS:
        plan = "unknown"
    return {"schema":1,"source":"codex-app-server","checkedAt":int(time.time()),"plan":plan,"windows":windows}

def find_codex():
    explicit = os.environ.get("CODEX_QUOTA_CODEX_BIN")
    if explicit:
        if not os.path.isabs(explicit):
            raise QuotaError("CODEX_QUOTA_CODEX_BIN must be an absolute path to the trusted Codex CLI.")
        return explicit
    # Never resolve an executable implicitly from the caller's working directory.
    # Absolute candidate paths also avoid Windows prepending the current directory.
    names = ("codex.exe", "codex.cmd", "codex.bat") if os.name == "nt" else ("codex",)
    for folder in os.get_exec_path():
        if not os.path.isabs(folder) or os.path.realpath(folder) == os.path.realpath(os.getcwd()):
            continue
        for name in names:
            p = shutil.which(os.path.join(folder, name))
            if p: return p
    raise QuotaError("Codex CLI not found. Install/sign in to Codex CLI, or set CODEX_QUOTA_CODEX_BIN.")

def read_quota(command=None, timeout=TIMEOUT):
    # No credential read, no external HTTP client, no login, no model turn.
    # Choose the first-party OpenAI provider; never configure third-party gateways.
    if command is None:
        command = [find_codex(), "app-server", "-c", 'model_provider="openai"']
    try:
        p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                             errors="replace", cwd=str(pathlib.Path.home()), bufsize=1)
    except OSError:
        raise QuotaError("Could not start local Codex CLI.") from None
    q = queue.Queue(maxsize=8)
    def pump():
        try:
            while True:
                line = p.stdout.readline(MAX_LINE+1)
                if not line:
                    break
                if len(line) > MAX_LINE:
                    break
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict) and type(obj.get("id")) in (str,int):
                        q.put(obj, timeout=1)
                except (ValueError, RecursionError, queue.Full): continue
        finally:
            try: q.put(None, timeout=1)
            except queue.Full: pass
    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout
    def send(message):
        try:
            p.stdin.write(json.dumps(message,separators=(",",":"))+"\n")
            p.stdin.flush()
        except (BrokenPipeError, OSError):
            raise QuotaError("Local Codex closed its connection.") from None
    def response(rid):
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise QuotaError("Codex quota check timed out.")
            try: item = q.get(timeout=left)
            except queue.Empty: raise QuotaError("Codex quota check timed out.") from None
            if item is None: raise QuotaError("Local Codex closed before returning quota.")
            if not isinstance(item,dict): continue
            if "method" in item and "id" in item:
                # Reject server requests, particularly external token refresh.
                send({"id":item["id"],"error":{"code":-32601,"message":"Unsupported by read-only quota monitor"}})
                continue
            if type(item.get("id")) is not int or item["id"] != rid: continue
            if "error" in item:
                raise QuotaError("Codex could not read quota. Check your existing ChatGPT login and CLI version.")
            if "result" not in item:
                raise QuotaError("Invalid response from local Codex.")
            return item["result"]
    try:
        send({"id":1,"method":"initialize","params":{"clientInfo":{"name":"codex_quota_monitor","title":"Codex Quota Monitor","version":VERSION}}})
        response(1)
        send({"method":"initialized"})
        send({"id":2,"method":"account/rateLimits/read"})
        return sanitize(response(2))
    finally:
        if p.stdin:
            try:p.stdin.close()
            except OSError:pass
        try:p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=2)
        thread.join(timeout=1.2)
        if not thread.is_alive(): p.stdout.close()

def dashboard_url(snapshot):
    # Fragment is not sent in HTTP requests. It contains only allowlisted numbers.
    return DASHBOARD + "#snapshot=" + urllib.parse.quote(json.dumps(snapshot,ensure_ascii=True,separators=(",",":")),safe="")

def summary(snapshot):
    lines=[]
    for w in snapshot["windows"]:
        mins=w["durationMinutes"]
        title="5 ч" if mins==300 else "7 дней" if mins==10080 else f"{mins} мин"
        when=dt.datetime.fromtimestamp(w["resetsAt"],dt.timezone.utc).isoformat() if w["resetsAt"] is not None else "неизвестно"
        lines.append(f"{title}: осталось {w['remainingPercent']:g}%, сброс {when}")
    return "; ".join(lines)

TOOL = {"name":"get_codex_quota","description":"Read remaining shared Codex quota using the signed-in local Codex CLI. No model turn or login. Set includeDashboard only when the user explicitly requests a snapshot link.","inputSchema":{"type":"object","properties":{"includeDashboard":{"type":"boolean","default":False,"description":"Return a shareable snapshot URL containing these quota figures. Only if the user explicitly asks for a link."}},"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":True}}

def mcp(reader=read_quota):
    def emit(obj):
        print(json.dumps(obj,ensure_ascii=True,separators=(",",":")),flush=True)
    while True:
        line=sys.stdin.readline(MAX_LINE+1)
        if not line: break
        if len(line)>MAX_LINE:
            while line and not line.endswith("\n"):
                line=sys.stdin.readline(MAX_LINE+1)
            continue
        try: req=json.loads(line)
        except (ValueError,RecursionError): continue
        if not isinstance(req,dict):continue
        rid=req.get("id"); method=req.get("method")
        if type(rid) not in (int,str):continue
        base={"jsonrpc":"2.0","id":rid}
        params=req.get("params",{})
        if req.get("jsonrpc") != "2.0" or not isinstance(method,str):
            emit({**base,"error":{"code":-32600,"message":"Invalid request"}})
            continue
        if not isinstance(params,dict):
            emit({**base,"error":{"code":-32602,"message":"Invalid parameters"}})
            continue
        if method=="initialize":
            offered=params.get("protocolVersion","2024-11-05")
            version=offered if offered in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-11-25"
            emit({**base,"result":{"protocolVersion":version,"capabilities":{"tools":{"listChanged":False}},"serverInfo":{"name":"codex-quota","version":VERSION}}})
        elif method=="ping":
            emit({**base,"result":{}})
        elif method=="tools/list":
            emit({**base,"result":{"tools":[TOOL]}})
        elif method=="tools/call":
            args=params.get("arguments",{})
            if params.get("name") != TOOL["name"] or not isinstance(args,dict) or set(args)-{"includeDashboard"} or type(args.get("includeDashboard",False)) is not bool:
                emit({**base,"error":{"code":-32602,"message":"Unknown tool or invalid arguments"}})
                continue
            try:
                snap=reader()
                if not isinstance(snap,dict):raise QuotaError("No current data.")
                # Return the exact fresh data; no fake or stale values.
                out=summary(snap)+"\n"+json.dumps(snap,ensure_ascii=False)
                if args.get("includeDashboard"): out+="\nSnapshot dashboard (anyone with this link can see these figures): "+dashboard_url(snap)
                emit({**base,"result":{"content":[{"type":"text","text":out}]}})
            except QuotaError as e:
                emit({**base,"result":{"isError":True,"content":[{"type":"text","text":str(e)}]}})
            except Exception:
                emit({**base,"result":{"isError":True,"content":[{"type":"text","text":"Local quota check failed; no data was published."}]}})
        else:
            emit({**base,"error":{"code":-32601,"message":"Method not found"}})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",nargs="?",choices=("quota","json","dashboard","mcp"),default="quota")
    args=parser.parse_args()
    if args.mode=="mcp": return mcp()
    try:
        data=read_quota()
        if args.mode=="json": print(json.dumps(data,ensure_ascii=True))
        elif args.mode=="dashboard":
            url=dashboard_url(data)
            if not webbrowser.open(url): print(url)
        else: print(summary(data))
    except QuotaError as e:
        print(str(e),file=sys.stderr); return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
