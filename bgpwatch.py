#!/usr/bin/env python3
"""bgpwatch — tail the internet's routing table in your terminal.

Streams live BGP UPDATE messages from RIPE NCC's RIS Live collectors
worldwide and pretty-prints them, with filters for ASN, prefix, collector,
and message type.

Usage:
    bgpwatch                          # the global firehose
    bgpwatch --asn 3356               # only updates whose AS path contains 3356
    bgpwatch --prefix 8.8.8.0/24      # only this prefix (and more-specifics)
    bgpwatch --host rrc06             # only the Tokyo collector
    bgpwatch --withdrawals            # only withdrawals (the drama feed)
    bgpwatch --raw                    # raw JSON lines (pipe into jq)

Requires: pip install websockets
Data: RIPE NCC RIS Live (https://ris-live.ripe.net) — be a good citizen.
"""
import argparse
import asyncio
import json
import signal
import sys
import time

try:
    import websockets
except ImportError:
    sys.exit("bgpwatch needs the 'websockets' package:  pip install websockets")

RIS_URL = "wss://ris-live.ripe.net/v1/ws/?client=bgpwatch-cli"

# ---- colors (disabled when not a tty) ----
TTY = sys.stdout.isatty()
def c(code, s):
    return f"\033[{code}m{s}\033[0m" if TTY else str(s)
DIM, GREEN, RED, YELLOW, CYAN, BOLD = "2", "32", "31", "33", "36", "1"


def fmt_path(path):
    if not isinstance(path, list) or not path:
        return "-"
    parts = []
    for i, hop in enumerate(path):
        text = "{" + ",".join(map(str, hop)) + "}" if isinstance(hop, list) else str(hop)
        parts.append(c(BOLD, text) if i == len(path) - 1 else text)  # highlight origin
    return " ".join(parts)


def render(data, counters):
    ts = time.strftime("%H:%M:%S", time.gmtime(data.get("timestamp", 0)))
    peer = f"AS{data.get('peer_asn', '?')}"
    host = (data.get("host") or "").replace(".ripe.net", "")
    path = fmt_path(data.get("path"))
    lines = []

    ann = [p for a in data.get("announcements", []) for p in a.get("prefixes", [])]
    if ann:
        counters["ann"] += len(ann)
        head = ann[0] + (c(DIM, f" +{len(ann)-1} more") if len(ann) > 1 else "")
        lines.append(f"{c(DIM, ts)}  {c(GREEN, 'ANN')}  {head:<44} {path}  {c(DIM, peer + ' via ' + host)}")
    wd = data.get("withdrawals", [])
    if wd:
        counters["wd"] += len(wd)
        head = wd[0] + (c(DIM, f" +{len(wd)-1} more") if len(wd) > 1 else "")
        lines.append(f"{c(DIM, ts)}  {c(RED, 'WD ')}  {head:<44} {c(DIM, '(withdrawn)'):<{len(path)}}  {c(DIM, peer + ' via ' + host)}")
    return lines


async def run(args):
    sub = {"type": "UPDATE"}
    if args.asn:
        sub["path"] = str(args.asn).lower().lstrip("as")
    if args.prefix:
        sub["prefix"] = args.prefix
        sub["moreSpecific"] = True
    if args.host:
        sub["host"] = args.host

    counters = {"ann": 0, "wd": 0, "msgs": 0, "t0": time.time()}

    def summary(*_):
        dt = max(1, time.time() - counters["t0"])
        print(f"\n{c(CYAN, 'bgpwatch')}: {counters['msgs']:,} messages "
              f"({counters['ann']:,} announcements, {counters['wd']:,} withdrawals) "
              f"in {dt:,.0f}s — {counters['msgs']/dt:,.1f} msg/s", file=sys.stderr)
        sys.exit(0)
    signal.signal(signal.SIGINT, summary)

    print(c(DIM, f"connecting to RIS Live… filters={ {k:v for k,v in sub.items() if k!='type'} or 'none (firehose)'}"),
          file=sys.stderr)
    async with websockets.connect(RIS_URL, ping_interval=20) as ws:
        await ws.send(json.dumps({"type": "ris_subscribe", "data": sub}))
        print(c(DIM, "live — Ctrl+C for summary"), file=sys.stderr)
        async for frame in ws:
            msg = json.loads(frame)
            if msg.get("type") != "ris_message":
                continue
            data = msg["data"]
            counters["msgs"] += 1
            if args.raw:
                print(json.dumps(data), flush=True)
                continue
            for line in render(data, counters):
                if args.withdrawals and " ANN" in line.replace("\033", ""):
                    continue
                if args.announcements and " WD" in line.replace("\033", ""):
                    continue
                print(line, flush=True)


def main():
    ap = argparse.ArgumentParser(prog="bgpwatch", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asn", help="only updates whose AS path contains this ASN (e.g. 3356)")
    ap.add_argument("--prefix", help="only this prefix and more-specifics (e.g. 8.8.8.0/24)")
    ap.add_argument("--host", help="single collector, e.g. rrc00 (Amsterdam), rrc06 (Tokyo)")
    ap.add_argument("--withdrawals", action="store_true", help="only withdrawals")
    ap.add_argument("--announcements", action="store_true", help="only announcements")
    ap.add_argument("--raw", action="store_true", help="raw JSON lines (pipe into jq)")
    args = ap.parse_args()
    try:
        asyncio.run(run(args))
    except (websockets.exceptions.WebSocketException, OSError) as e:
        sys.exit(f"connection failed: {e}")


if __name__ == "__main__":
    main()
