# bgpwatch

Tail the internet's routing table in your terminal.

`bgpwatch` streams live BGP UPDATE messages from [RIPE NCC RIS Live](https://ris-live.ripe.net)
— route collectors on every continent — and pretty-prints them with filters.
Green announcements, red withdrawals, origin ASN highlighted.

```
17:42:03  ANN  203.0.113.0/24 +1 more    6939 2914 {3356,3357}   AS6939 via rrc06
17:42:03  WD   192.0.2.0/24              (withdrawn)             AS6939 via rrc06
```

## Install & run

```bash
pip install websockets
python3 bgpwatch.py                    # the global firehose (brace yourself)
python3 bgpwatch.py --asn 3356         # only paths containing AS3356
python3 bgpwatch.py --prefix 8.8.8.0/24
python3 bgpwatch.py --host rrc06      # only the Tokyo collector
python3 bgpwatch.py --withdrawals      # the drama feed
python3 bgpwatch.py --raw | jq .       # JSON lines for your own tooling
```

Ctrl+C prints a session summary (messages, announcements/withdrawals, rate).

## Notes

- One file, stdlib + `websockets`. No API key.
- Data courtesy of RIPE NCC RIS Live — identify your client and be gentle
  with the firehose (this tool sets a client tag and uses their filters).
- Unfiltered, expect hundreds of messages/second at busy times.

MIT License.
