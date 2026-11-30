#!/usr/bin/env python3
"""Local, bounded BSK1 peer for manual Win16 acceptance (no TLS claims)."""
import argparse
import hashlib
import json
import socket
import struct
import time
import zlib
from pathlib import Path

ROOT = Path.home() / 'Development/tools/win311'
FIXTURES = {'EMPTY.TXT': b'', 'BINARY.DAT': bytes(range(256)) * 256}
IDENTITY = bytes.fromhex('73' * 16)

def frame(sock, kind, data=b''):
    sock.sendall(struct.pack('!4sHHI', b'BSK1', kind, 0, len(data)) + data)

def exact(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise RuntimeError('Peer closed before the complete frame')
        data.extend(part)
    return bytes(data)

def read(sock):
    magic, kind, flags, size = struct.unpack('!4sHHI', exact(sock, 12))
    if magic != b'BSK1' or flags or size > 4096:
        raise RuntimeError('Invalid frame header')
    return kind, exact(sock, size)

def hello(sock):
    name, platform = b'Win311 native QA host', b'QA'
    frame(sock, 1, IDENTITY + struct.pack('!HBB', 46440, len(name), len(platform)) + name + platform)
    kind, data = read(sock)
    if kind != 1 or len(data) < 20 or len(data) != 20 + data[18] + data[19]:
        raise RuntimeError('Expected a valid HELLO')
    return data[20:20 + data[18]].decode('ascii', 'replace')

def record(result):
    result['date_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    with (ROOT / 'logs/native-transfers.jsonl').open('a') as log:
        log.write(json.dumps(result) + '\n')
    print(json.dumps(result), flush=True)

def send(name):
    data = FIXTURES[name]
    remote = 'RXZERO.TXT' if not data else 'RXBIN.DAT'
    with socket.create_connection(('127.0.0.1', 46441), timeout=10) as sock:
        sock.settimeout(180)
        peer = hello(sock)
        encoded = remote.encode('ascii')
        frame(sock, 2, struct.pack('!IIH', 0, len(data), len(encoded)) + encoded)
        print('Awaiting native approval for ' + remote, flush=True)
        kind, payload = read(sock)
        if kind != 3 or payload:
            raise RuntimeError('Offer was not accepted: ' + repr((kind, payload)))
        sock.settimeout(20)
        for at in range(0, len(data), 4096):
            frame(sock, 5, data[at:at + 4096])
        frame(sock, 6, struct.pack('!I', zlib.crc32(data)))
        kind, payload = read(sock)
        if kind != 7 or payload:
            raise RuntimeError('No legacy COMPLETE acknowledgement: ' + repr((kind, payload)))
        saved = ROOT / 'share' / remote
        # This deliberately checks the disk independently of the protocol ACK.
        if saved.read_bytes() != data:
            raise RuntimeError('Native destination bytes differ')
        record({'direction': 'host-to-win16', 'peer': peer, 'file': remote,
                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                'complete_ack': True, 'disk_bytes_match': True})

def receive():
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 46440))
        server.listen(1)
        server.settimeout(180)
        print('Send EMPTY.TXT or BINARY.DAT to 10.0.2.2:46440 in Windows.', flush=True)
        sock, _ = server.accept()
        with sock:
            sock.settimeout(20)
            peer = hello(sock)
            kind, offer = read(sock)
            if kind != 2 or len(offer) < 11:
                raise RuntimeError('Expected OFFER')
            high, total, length = struct.unpack('!IIH', offer[:10])
            name = offer[10:].decode('ascii')
            if high or length != len(offer) - 10 or name not in FIXTURES or total != len(FIXTURES[name]):
                raise RuntimeError('Unexpected test fixture')
            frame(sock, 3)
            data = bytearray()
            while True:
                kind, payload = read(sock)
                if kind == 5 and len(data) + len(payload) <= total:
                    data.extend(payload)
                elif kind == 6 and len(payload) == 4:
                    if len(data) != total or struct.unpack('!I', payload)[0] != zlib.crc32(data):
                        raise RuntimeError('Length or CRC mismatch')
                    break
                else:
                    raise RuntimeError('Unexpected transfer frame: ' + str(kind))
            if bytes(data) != FIXTURES[name]:
                raise RuntimeError('Fixture bytes differ')
            (ROOT / 'logs' / ('received-' + name)).write_bytes(data)
            frame(sock, 7)
            record({'direction': 'win16-to-host', 'peer': peer, 'file': name,
                    'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                    'crc_match': True, 'fixture_bytes_match': True})

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['send', 'receive'])
    parser.add_argument('--file', choices=FIXTURES, default='EMPTY.TXT')
    args = parser.parse_args()
    if args.mode == 'send':
        send(args.file)
    else:
        receive()
