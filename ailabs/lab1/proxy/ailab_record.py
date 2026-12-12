#!/usr/bin/env python3
"""AI Labs terminal recorder (Lab 1a).

Calls the Azure AI Gateway from your terminal and saves a recording file that the
Lab 1a page can replay (Explorer > Replay > open a recording file). No browser needed.

Uses your own `az login`; the token stays in memory and is never written to the file.

Examples:
  export AIGW_RESPONSES_URL="https://<gateway-host>/default/models/openai/v1/responses"
  python3 ailab_record.py --label "Affinity alpha" --config "llm-router, affinity on session-id" \
      --alias llm-router --repeat 3 -H "session-id: alpha"
  python3 ailab_record.py --label "Auto hard" --config "auto, objective Quality" --alias auto \
      --prompt "A policy has a 1,000 deductible and 80% coinsurance. Loss is 6,500. What does the insurer pay?"
"""
import argparse, datetime, json, os, re, subprocess, sys, time, urllib.error, urllib.request

SCOPE = "https://ai.gateway.azure.com/Data.All"
DEFAULT_PROMPT = "In one sentence, what does a home insurance deductible mean for a Waterdown Mutual customer?"


def token():
    out = subprocess.run(["az", "account", "get-access-token", "--scope", SCOPE, "-o", "json"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["accessToken"]


def extract(b):
    b = b or {}
    msg = next((o for o in (b.get("output") or []) if o.get("type") == "message"), None)
    text = None
    if msg and msg.get("content"):
        text = msg["content"][0].get("text")
    if not text:
        err = b.get("error")
        text = (err.get("message") if isinstance(err, dict) else None) or b.get("message") or "(no text)"
    u = b.get("usage") or {}
    return {"respStatus": b.get("status"), "answer": text, "tin": u.get("input_tokens"),
            "tout": u.get("output_tokens"), "treason": (u.get("output_tokens_details") or {}).get("reasoning_tokens")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alias", required=True)
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--max-tokens", type=int, default=800)
    ap.add_argument("-H", "--header", action="append", default=[], help='extra header, e.g. "session-id: alpha"')
    ap.add_argument("--label", required=True, help="shown in the replay list")
    ap.add_argument("--config", default="", help="gateway config at the time, free text")
    ap.add_argument("--out", help="output file (default: recordings/<date>-<label>.json)")
    a = ap.parse_args()

    url = os.environ.get("AIGW_RESPONSES_URL")
    if not url:
        sys.exit("Set AIGW_RESPONSES_URL first.")
    hdrs = {}
    for h in a.header:
        k, _, v = h.partition(":")
        if k.strip().lower() in ("authorization", "api-key"):
            sys.exit("Do not pass auth headers; the recorder uses az login.")
        hdrs[k.strip()] = v.strip()

    tok = token()
    now = datetime.datetime.now(datetime.timezone.utc)
    rec = {"schema": "ailabs.lab1.model-router/v1", "recordedAt": now.isoformat(timespec="seconds"),
           "mode": "live", "label": a.label, "gatewayConfig": a.config, "calls": []}
    t0 = time.time()
    for i in range(a.repeat):
        body = json.dumps({"model": a.alias, "max_output_tokens": a.max_tokens, "input": a.prompt}).encode()
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok, **hdrs})
        st = time.time()
        try:
            r = urllib.request.urlopen(req, timeout=120); code, data, rh = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            code, data, rh = e.code, e.read(), e.headers
        ms = int((time.time() - st) * 1000)
        try:
            b = json.loads(data)
        except ValueError:
            b = {"message": data[:300].decode(errors="replace")}
        c = {"alias": a.alias, "headers": hdrs, "prompt": a.prompt, "maxOutputTokens": a.max_tokens,
             "offsetMs": int((st - t0) * 1000), "status": code, "served": rh.get("x-ms-served-model"),
             "routerPick": rh.get("x-ms-model-router-model"), "ms": ms}
        c.update(extract(b))
        rec["calls"].append(c)
        print(f"{i+1}/{a.repeat}  {code}  served={c['served']}  pick={c['routerPick'] or '-'}  "
              f"in={c['tin']} out={c['tout']} reasoning={c['treason']}  {ms}ms")
        print("      " + (c["answer"] or "")[:160].replace("\n", " "))
    out = a.out or os.path.join("recordings", now.strftime("%Y-%m-%d-") +
                                re.sub(r"[^a-z0-9]+", "-", a.label.lower()).strip("-") + ".json")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as f:
        json.dump(rec, f, indent=2)
    print("Saved", out)


if __name__ == "__main__":
    main()
