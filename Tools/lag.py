"""One localhost UDP forwarder per guest. Both directions are delayed and lossy."""
import argparse
import heapq
import random
import selectors
import socket
import time

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    parser.add_argument("--listen", type=int, default=7778)
    parser.add_argument("--dest", type=int, default=7777)
    parser.add_argument("--ms", type=float, default=50, help="one-way added latency")
    parser.add_argument("--loss", type=float, default=.02, help="per-datagram probability")
    parser.add_argument("--seed", type=int, default=1601)
    args = parser.parse_args()
    if not 0 <= args.loss <= 1 or args.ms < 0:
        parser.error("Invalid latency or loss")
    rng = random.Random(args.seed)
    client = None
    incoming = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    incoming.bind(("127.0.0.1", args.listen))
    upstream = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    upstream.connect((args.host, args.dest))
    queue = []
    total = dropped = 0
    poll = selectors.DefaultSelector()
    for s in (incoming, upstream):
        s.setblocking(False)
        poll.register(s, selectors.EVENT_READ)
    print(f"Join 127.0.0.1:{args.listen} -> {args.host}:{args.dest}   +{args.ms*2} ms RTT   loss {args.loss:.1%}",flush=True)
    try:
        while True:
            now = time.monotonic()
            while queue and queue[0][0] <= now:
                _, _, data, target = heapq.heappop(queue)
                if target is None:
                    upstream.send(data)
                else:
                    incoming.sendto(data, target)
            timeout = max(0,queue[0][0]-now) if queue else .25
            for key,_ in poll.select(min(.25,timeout)):
                try:
                    data, addr = key.fileobj.recvfrom(65535)
                except (BlockingIOError,ConnectionResetError,ConnectionRefusedError):
                    continue
                if key.fileobj is incoming:
                    client = addr
                    target = None
                else:
                    if client is None:
                        continue
                    target = client
                total += 1
                if rng.random() < args.loss:
                    dropped += 1
                else:
                    heapq.heappush(queue,(time.monotonic()+args.ms/1000,total,data,target))
                if total%1000 == 0:
                    print(f"Seen {total}, dropped {dropped}",flush=True)
    except KeyboardInterrupt:
        print(f"Seen {total}, dropped {dropped}")

if __name__ == "__main__":
    main()
