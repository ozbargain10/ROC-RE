"""Decode the guest ETW capture of the SBP2 port driver (live25/sbp2*.etl).

Needs etl-parser (construct + construct-typing):
    python3 -m venv /tmp/etlenv && /tmp/etlenv/bin/pip install etl-parser

The .etl is a sequence of 8192-byte WMI buffers (the header buffer at 0 has
saved_offset 0, which makes etl.etl.build_from_stream refuse the file), so the
buffers are walked by hand: WNODE_HEADER (48 B) + WMI buffer header (24 B),
then records at offset 72..saved_offset.  Each record comes out as a
WinTraceRecord: 16-byte ETW header followed by the WPP payload.
"""
import sys
from collections import Counter

from etl.etl import ChunkParser

BUF = 8192


def events(path):
    d = open(path, 'rb').read()
    for bi in range(1, len(d) // BUF):
        b = d[bi * BUF:(bi + 1) * BUF]
        saved = int.from_bytes(b[4:8], 'little')
        if saved <= 72:
            continue
        try:
            chunk = ChunkParser.parse(b[72:saved])
        except Exception:
            continue
        for c in chunk:
            if c.type == 'WinTraceRecord':
                v = c.value
                yield v.event_header.event_id, bytes(v.user_data)


def main():
    for path in sys.argv[1:]:
        ids = Counter()
        lens = Counter()
        longest = (0, 0, b'')
        for eid, ud in events(path):
            ids[eid] += 1
            lens[len(ud)] += 1
            if len(ud) > longest[0]:
                longest = (len(ud), eid, ud)
        print(path, 'events', sum(ids.values()))
        print('  event ids  ', dict(ids.most_common()))
        print('  payload len', dict(lens.most_common()))
        print('  longest    ', longest[0], 'bytes, id', longest[1], longest[2][:64].hex())
        # WPP payloads in this driver top out at 40 bytes; a SCSI CDB (6-16 B)
        # would be inside a longer record if the driver logged it at all.


if __name__ == '__main__':
    main()
