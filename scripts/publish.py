#!/usr/bin/env python3
"""Upload a finished video to Google Drive, let anyone with the link view it, and put the link in the topic sheet.
  publish.py login                                         one-time Google sign-in (the user does it in the browser)
  publish.py check VIDEO.mp4 --title "Video title"         shows the target cell; changes nothing
  publish.py run VIDEO.mp4 --title "Video title" [--private]
Safe to run again: a dropped upload resumes, a finished one is not repeated, and a filled cell is never overwritten.
Private files in ~/.config/faceless-uploader/ (never in the repo): client_secret.json (Google OAuth desktop client),
config.json {"sheet_id": "...", "tab": "...", "script_header": "Scripts", "title_header": "Title", "video_header": "Video",
"folder": "Faceless Videos"}, google_token.json and uploads.json (written here)."""
import argparse, base64, hashlib, http.server, json, mimetypes, os, secrets, sys, time, urllib.error, urllib.parse, urllib.request, webbrowser
from pathlib import Path
C = Path(os.environ.get("UPLOADER_HOME") or Path.home() / ".config/faceless-uploader")
# drive.file: only files this app makes. spreadsheets: needed to write in a sheet that already exists.
SCOPES = ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/spreadsheets"]
AUTH, TOKEN = "https://accounts.google.com/o/oauth2/v2/auth", os.environ.get("TEST_TOKEN_URL", "https://oauth2.googleapis.com/token")
API = os.environ.get("TEST_API", "https://www.googleapis.com"); SHEETS = os.environ.get("TEST_API", "https://sheets.googleapis.com")
CHUNK = int(os.environ.get("TEST_CHUNK", 16 * 1024 * 1024))  # must be a multiple of 256 KiB
NET = (urllib.error.URLError, ConnectionError, TimeoutError, OSError)
q = lambda s: urllib.parse.quote(s, safe="")


def load(name, default=None):
    p = C / name
    return json.loads(p.read_text()) if p.exists() else default


def save(name, obj):
    C.mkdir(parents=True, exist_ok=True); tmp = C / (name + ".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(obj, f, indent=1)
    os.replace(tmp, C / name)


def client():
    c = load("client_secret.json") or sys.exit(f"missing {C}/client_secret.json (Google Cloud > Clients > Desktop app)")
    return c["installed"]


def post_form(url, data):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, urllib.parse.urlencode(data).encode()), timeout=60).read())


def login():
    c = client(); state, ver = secrets.token_urlsafe(24), secrets.token_urlsafe(64); got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            p = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            ok = p.get("state") == state and ("code" in p or "error" in p)
            if ok: got.update(p)
            self.send_response(200 if ok else 404); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(("<h2>Login done. You can close this tab.</h2>" if ok and "code" in p else "<h2>Login not finished.</h2>").encode())
    srv = http.server.HTTPServer(("127.0.0.1", 0), H); srv.timeout = 5; back = f"http://localhost:{srv.server_port}"
    chal = base64.urlsafe_b64encode(hashlib.sha256(ver.encode()).digest()).rstrip(b"=").decode()
    url = AUTH + "?" + urllib.parse.urlencode({"client_id": c["client_id"], "redirect_uri": back, "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent select_account", "state": state, "code_challenge": chal, "code_challenge_method": "S256"})
    webbrowser.open(url); print("Google sign-in opened in the browser. Waiting up to 20 minutes.", flush=True)
    end = time.time() + 1200
    while not got and time.time() < end: srv.handle_request()
    if "code" not in got: sys.exit("login not finished: " + got.get("error", "timed out"))
    t = post_form(TOKEN, {"client_id": c["client_id"], "client_secret": c["client_secret"], "code": got["code"], "code_verifier": ver, "grant_type": "authorization_code", "redirect_uri": back})
    missing = set(SCOPES) - set(t.get("scope", "").split())
    if missing: sys.exit("login worked, but these boxes were not ticked: " + ", ".join(s.split("/")[-1] for s in missing) + ". Run login again.")
    if "refresh_token" not in t: sys.exit("Google sent no lasting login. Run login again.")
    save("google_token.json", {"refresh_token": t["refresh_token"]}); print("login saved")


_tok = {"v": None, "until": 0}
def token():
    if time.time() > _tok["until"]:
        r = (load("google_token.json") or sys.exit("not signed in: run publish.py login"))["refresh_token"]; c = client()
        for i in range(8):
            try: t = post_form(TOKEN, {"client_id": c["client_id"], "client_secret": c["client_secret"], "refresh_token": r, "grant_type": "refresh_token"}); break
            except urllib.error.HTTPError as e:
                if e.code < 500: sys.exit("the saved Google login has expired or was removed: run publish.py login again")
            except NET: pass
            time.sleep(min(60, 2 ** i))
        else: sys.exit("no connection to Google")
        _tok.update(v=t["access_token"], until=time.time() + t.get("expires_in", 3600) - 120)
    return _tok["v"]


def api(method, url, body=None, retry=True):
    """retry=False for calls that create something, so a lost reply cannot create it twice."""
    for i in range(6):
        req = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"Authorization": "Bearer " + token(), "Content-Type": "application/json"}, method=method)
        try:
            r = urllib.request.urlopen(req, timeout=90); raw = r.read(); return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            if retry and (e.code >= 500 or e.code == 429): time.sleep(2 ** i); continue
            try: msg = json.loads(msg)["error"]["message"]
            except Exception: pass
            sys.exit(f"Google refused ({e.code}): {msg[:400]}")
        except NET as e:
            if not retry: sys.exit(f"connection lost ({e}); run the same command again")
            time.sleep(2 ** i)
    sys.exit("no connection to Google; run the same command again")


def col(n):
    s = ""
    while n >= 0: s = chr(65 + n % 26) + s; n = n // 26 - 1
    return s


def target(title):
    """Find the title's row and the column right after the script column. Returns what is there now."""
    cfg = load("config.json") or sys.exit(f"missing {C}/config.json"); tab = "'" + cfg["tab"].replace("'", "''") + "'"; norm = lambda s: " ".join(str(s).lower().split())
    base = f"{SHEETS}/v4/spreadsheets/{cfg['sheet_id']}/values/"
    rows = api("GET", base + q(tab)).get("values", []); sh, th, vh = (norm(cfg.get(k, d)) for k, d in (("script_header", "Scripts"), ("title_header", "Title"), ("video_header", "Video")))
    heads = [i for i, r in enumerate(rows) if sh in map(norm, r) and th in map(norm, r)]
    if len(heads) != 1: sys.exit(f"found {len(heads)} header rows with '{sh}' and '{th}'; expected 1")
    h = heads[0]; hr = [norm(x) for x in rows[h]]; sc, tc = hr.index(sh), hr.index(th); vc = sc + 1
    hits = [i for i in range(h + 1, len(rows)) if len(rows[i]) > tc and norm(rows[i][tc]) == norm(title)]
    if len(hits) != 1: sys.exit(f"title found {len(hits)} times in the sheet; expected 1: {title}")
    get = lambda r: str(rows[r][vc]).strip() if len(rows[r]) > vc else ""
    head = get(h)
    if head and norm(head) != vh: sys.exit(f"{col(vc)}{h + 1} already holds '{head}', so the column after the script is in use")
    return {"base": base, "tab": tab, "head_cell": f"{col(vc)}{h + 1}", "head": head, "cell": f"{col(vc)}{hits[0] + 1}", "now": get(hits[0]), "name": cfg.get("video_header", "Video"), "folder": cfg.get("folder", "Faceless Videos")}


def folder(name):
    esc = name.replace("\\", "\\\\").replace("'", "\\'")
    r = api("GET", f"{API}/drive/v3/files?fields=files(id)&q=" + q(f"name='{esc}' and mimeType='application/vnd.google-apps.folder' and trashed=false"))["files"]
    return r[0]["id"] if r else api("POST", f"{API}/drive/v3/files?fields=id", {"name": name, "mimeType": "application/vnd.google-apps.folder"}, retry=False)["id"]


def upload(path, name, parent):
    size = path.stat().st_size; key = f"{path.resolve()}|{size}|{path.stat().st_mtime_ns}"; st = load("uploads.json", {}); e = st.get(key, {})
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if e.get("id"):
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request(f"{API}/drive/v3/files/{e['id']}?fields=id,trashed", headers={"Authorization": "Bearer " + token()}), timeout=60).read())
            if not r.get("trashed"): print("already in Drive"); return e["id"]
        except urllib.error.HTTPError as x:
            if x.code != 404: sys.exit(f"could not check the earlier upload ({x.code})")
        e = {}
    def remember(**k): e.clear(); e.update(k); st[key] = e; save("uploads.json", st)
    def put(data, rng):
        """-> (next byte, file id or None). Raises LookupError when the upload session is gone."""
        req = urllib.request.Request(e["session"], data, {"Content-Range": rng, "Content-Type": mime}, method="PUT")
        try: r = urllib.request.urlopen(req, timeout=300); return size, json.loads(r.read())["id"]
        except urllib.error.HTTPError as x:
            if x.code == 308: rg = x.headers.get("Range"); return (int(rg.split("-")[1]) + 1 if rg else 0), None
            if x.code in (404, 410): raise LookupError
            if x.code in (401, 429) or x.code >= 500: raise ConnectionError(x.code)
            sys.exit(f"Drive refused the upload ({x.code}): {x.read().decode(errors='replace')[:300]}")
    fails, pos, fid, ask, shown = 0, 0, None, bool(e.get("session")), -1
    with open(path, "rb") as f:
        while not fid:
            try:
                if not e.get("session"):
                    req = urllib.request.Request(f"{API}/upload/drive/v3/files?uploadType=resumable&fields=id", json.dumps({"name": name, "parents": [parent]}).encode(),
                        {"Authorization": "Bearer " + token(), "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)})
                    try: remember(session=urllib.request.urlopen(req, timeout=90).headers["Location"])
                    except urllib.error.HTTPError as x:
                        if x.code < 500 and x.code != 429: sys.exit(f"Drive refused to start ({x.code}): {x.read().decode(errors='replace')[:300]}")
                        raise ConnectionError(x.code)
                    pos, ask = 0, False
                if ask: pos, fid = put(b"", f"bytes */{size}"); ask = False; print(f"resuming at {pos * 100 // size}%", flush=True); continue
                f.seek(pos); data = f.read(CHUNK); pos, fid = put(data, f"bytes {pos}-{pos + len(data) - 1}/{size}"); fails = 0
                if pos * 20 // size != shown: shown = pos * 20 // size; print(f"{pos * 100 // size}% {time.strftime('%H:%M:%S')}", flush=True)
            except LookupError: print("the upload session expired: starting over", flush=True); remember(); pos = 0
            except NET as x:
                fails += 1; ask = bool(e.get("session"))
                if fails > 40: sys.exit("the connection kept dropping; run the same command again to carry on")
                print(f"connection dropped ({x}), retry {fails}", flush=True); time.sleep(0 if "TEST_API" in os.environ else min(60, 2 ** min(fails, 6)))
    got = api("GET", f"{API}/drive/v3/files/{fid}?fields=size")
    if int(got["size"]) != size: sys.exit("the file in Drive has the wrong size; not linking it")
    remember(id=fid); return fid


def write(t, cell, value):
    api("PUT", t["base"] + q(f"{t['tab']}!{cell}") + "?valueInputOption=RAW", {"values": [[value]]})


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["login", "check", "run"]); ap.add_argument("video", nargs="?"); ap.add_argument("--title"); ap.add_argument("--private", action="store_true"); A = ap.parse_args()
    if A.cmd == "login": return login()
    if not A.video or not A.title: sys.exit("give the video file and --title")
    v = Path(A.video)
    if not v.is_file(): sys.exit(f"no such file: {v}")
    t = target(A.title); print(f"sheet cell {t['cell']} ({'empty' if not t['now'] else 'holds ' + t['now']}), heading {t['head_cell']} ({t['head'] or 'empty'})")
    if A.cmd == "check": return
    if t["now"]: sys.exit("that cell is already filled; nothing uploaded or changed")
    fid = upload(v, A.title + v.suffix, folder(t["folder"])); link = f"https://drive.google.com/file/d/{fid}/view"
    if not A.private:
        perms = api("GET", f"{API}/drive/v3/files/{fid}?fields=permissions(type)").get("permissions", [])
        if not any(p["type"] == "anyone" for p in perms): api("POST", f"{API}/drive/v3/files/{fid}/permissions", {"type": "anyone", "role": "reader"})
    t = target(A.title)  # the sheet may have changed during a long upload
    if t["now"]: sys.exit(f"uploaded ({link}), but {t['cell']} was filled meanwhile; not overwritten")
    if not t["head"]: write(t, t["head_cell"], t["name"])
    write(t, t["cell"], link)
    if target(A.title)["now"] != link: sys.exit("the link did not land in the sheet")
    print(("private" if A.private else "anyone with the link can view") + f": {link}\nlink is in {t['cell']}")


if __name__ == "__main__": main()
