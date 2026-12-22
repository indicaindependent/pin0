#!/usr/bin/env python3
"""Tiny DNS check for Pin 0 (no dig needed): dnsq.py SERVER PORT NAME -> 'rcode=N ra=0|1 a=IP,IP'."""
import random, socket, struct, sys

def query(server, port, name, timeout=3):
    qid = random.randrange(65536)
    q = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + b"".join(bytes([len(p)]) + p.encode() for p in name.strip(".").split(".")) + b"\0" + struct.pack(">HH", 1, 1)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(timeout); s.sendto(q, (server, int(port)))
    r, _ = s.recvfrom(4096); s.close()
    rid, flags, qd, an = struct.unpack(">HHHH", r[:8])
    if rid != qid: raise SystemExit("bad reply id")
    i = 12
    for _ in range(qd):
        while r[i]: i += r[i] + 1
        i += 5
    ips = []
    for _ in range(an):
        if r[i] & 0xC0 == 0xC0: i += 2
        else:
            while r[i]: i += r[i] + 1
            i += 1
        t, _c, _ttl, ln = struct.unpack(">HHIH", r[i:i + 10]); i += 10
        if t == 1 and ln == 4: ips.append(".".join(str(b) for b in r[i:i + 4]))
        i += ln
    return flags & 0xF, (flags >> 7) & 1, ips

if __name__ == "__main__":
    rc, ra, ips = query(*sys.argv[1:4])
    print("rcode=%d ra=%d a=%s" % (rc, ra, ",".join(ips)))
