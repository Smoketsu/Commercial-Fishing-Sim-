"""Local UDP load check for lag.py. No Unity, NGO headers or live audio required."""
import argparse
import collections
import pathlib
import selectors
import socket
import statistics
import struct
import subprocess
import sys
import time

HOST = "127.0.0.1"
HEADER = struct.Struct("!cBId")
# Send a separate datagram for each raw frame. P is an echo probe.
LENGTH = {b"C": 72, b"S": 1216, b"V": 320, b"P": 32}


def trial(guests, seconds):
    relay = pathlib.Path(__file__).resolve().parents[1] / "lag.py"
    processes, sockets, addresses = [], [], {}
    sent, got = collections.Counter(), collections.Counter()
    samples = []
    seen = set()
    poll = selectors.DefaultSelector()

    def endpoint():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((HOST, 0))
        sock.setblocking(False)
        sockets.append(sock)
        return sock

    def send(sock, dest, kind, seat, seq):
        data = HEADER.pack(kind, seat, seq, time.monotonic()).ljust(LENGTH[kind], b".")
        sock.sendto(data, dest)
        sent[kind] += 1

    try:
        server = endpoint()
        poll.register(server, selectors.EVENT_READ, -1)
        clients = []
        for i in range(guests):
            client = endpoint()
            poll.register(client, selectors.EVENT_READ, i)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as temp:
                temp.bind((HOST, 0))
                port = temp.getsockname()[1]
            proc = subprocess.Popen([sys.executable, str(relay), "--listen", str(port),
                                     "--dest", str(server.getsockname()[1]), "--seed", str(1601+i)],
                                    stdout=subprocess.PIPE, text=True)
            processes.append(proc)
            if not proc.stdout.readline().startswith("Join "):
                raise RuntimeError("Relay startup failed")
            clients.append((client, (HOST, port)))

        start = time.monotonic()
        tick = 0
        while time.monotonic() < start+seconds+1:
            if tick < seconds*50 and time.monotonic() >= start+tick*.02:
                for i, (sock, dest) in enumerate(clients):
                    send(sock, dest, b"C", i, tick)
                    send(sock, dest, b"V", i, tick)
                    if tick % 10 == 0:
                        send(sock, dest, b"P", i, tick)
                    if i in addresses:
                        if tick % 2 == 0:
                            send(server, addresses[i], b"S", i, tick)
                        # Host and all other guests speaking at once.
                        for speaker in range(guests+1):
                            if speaker != i:
                                send(server, addresses[i], b"V", speaker, tick)
                tick += 1
            delay = max(0, start+tick*.02-time.monotonic()) if tick < seconds*50 else .02
            for key, _ in poll.select(delay):
                data, addr = key.fileobj.recvfrom(2048)
                kind, seat, seq, stamp = HEADER.unpack_from(data)
                target = key.data
                ident = (target, kind, seat, seq)
                if len(data) != LENGTH[kind] or ident in seen:
                    raise RuntimeError("Bad length or duplicate")
                seen.add(ident)
                if target < 0:
                    addresses[seat] = addr
                    if kind == b"P":
                        server.sendto(data, addr)
                        continue
                elif kind == b"P":
                    samples.append(1000*(time.monotonic()-stamp))
                elif kind == b"V" and seat == target:
                    raise RuntimeError("Voice loopback")
                if target >= 0 and kind != b"V" and target != seat:
                    raise RuntimeError("Crossed clients")
                got[kind] += 1
        if tick != seconds*50 or len(addresses) != guests or not samples:
            raise RuntimeError("Incomplete schedule")
        for i in range(guests):
            if not any(t == i and k == b"S" and n > tick-50 for t, k, _, n in seen):
                raise RuntimeError("Guest lost snapshots")
        print(f"{guests+1} crew  {seconds}s  RTT median {statistics.median(samples):.2f} ms  "
              f"p95 {sorted(samples)[int(.95*len(samples))]:.2f} ms  " +
              "  ".join(f"{k.decode()} {got[k]}/{sent[k]}" for k in LENGTH), flush=True)
        if any(got[k] < .9*sent[k] for k in LENGTH):
            raise RuntimeError("Excessive loss")
    finally:
        for proc in processes:
            proc.terminate()
            proc.wait()
            proc.stdout.close()
        poll.close()
        for sock in sockets:
            sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if args.seconds < 10:
        parser.error("Use at least ten seconds")
    for count in (1, 3, 5):
        trial(count, args.seconds)
