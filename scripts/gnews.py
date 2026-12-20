#!/usr/bin/env python3
"""Google News Archive page fetcher.
  gnews.py order ID SJID PID [PID...]       -> print page order for each pid
  gnews.py get ID SJID PID OUT.png [H]      -> download the page scan (max ~2500 px tall)
Find ID/SJID/PIDs in the archive viewer's network requests (jscmd=click3)."""
import json, sys, urllib.request
B = "https://news.google.com/newspapers?id={}&sjid={}&pg={}"
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
if sys.argv[1] == "order":
    i, s = sys.argv[2:4]; out = []
    for p in sys.argv[4:]:
        d = json.loads(get(B.format(i, s, p) + "&jscmd=click3"))["page"][0]; out.append((d["order"], p))
    for o, p in sorted(out): print(o + 1, p)
else:
    i, s, p, f = sys.argv[2:6]; h = sys.argv[6] if len(sys.argv) > 6 else "2500"
    open(f, "wb").write(get(B.format(i, s, p) + f"&img=1&hl=en&h={h}")); print(f)
