import requests
import threading
import sys
import argparse
import random
import string
import time
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from requests.adapters import HTTPAdapter

parser = argparse.ArgumentParser("HTTP Load Testing Script")

parser.add_argument("url", type=str, help="Target URL")
parser.add_argument("threads", type=int, nargs="?", default=20)
parser.add_argument("--requests", type=int, default=1000)
parser.add_argument("--infinite", action="store_true")
parser.add_argument("--rate", type=float, default=0,
                    help="Requests per second total. 0 = unlimited (default)")
parser.add_argument("--timeout", type=float, default=10)

args = parser.parse_args()

if args.threads < 1:
    print("Threads must be positive.")
    sys.exit(1)

if args.rate < 0:
    print("Rate must be non-negative.")
    sys.exit(1)

if not args.infinite and args.requests < 1:
    print("Request count must be positive.")
    sys.exit(1)

try:
    response = requests.get(args.url, timeout=args.timeout)
    print(f"Target reachable: HTTP {response.status_code}")
except requests.RequestException as e:
    print(f"Target unavailable: {e}")
    sys.exit(1)

counter = 0
success = 0
failed = 0
counter_lock = threading.Lock()
rate_lock = threading.Lock()
next_request_time = 0.0
stop_event = threading.Event()

# Shared session setup — connection pooling, way fewer TCP handshakes
session = requests.Session()
adapter = HTTPAdapter(
    pool_connections=args.threads,
    pool_maxsize=args.threads * 4,
    max_retries=0,
)
session.mount("http://", adapter)
session.mount("https://", adapter)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Mozilla/5.0 (Linux; Android 13)",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
]


def generate_url():
    random_value = ''.join(
        random.choices(string.ascii_letters + string.digits, k=12)
    )
    parts = urlsplit(args.url)
    params = parse_qsl(parts.query, keep_blank_values=True)
    params.append(("test", random_value))
    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(params),
        parts.fragment
    ))


def send_req():
    global counter, success, failed, next_request_time

    headers = {"User-Agent": random.choice(USER_AGENTS)}

    while not stop_event.is_set():
        with counter_lock:
            if not args.infinite and counter >= args.requests:
                break

        # Rate limiting (only if enabled)
        if args.rate > 0:
            with rate_lock:
                now = time.monotonic()
                wait = max(0, next_request_time - now)
                next_request_time = max(now, next_request_time) + 1 / args.rate
            if wait:
                time.sleep(wait)

        with counter_lock:
            if not args.infinite and counter >= args.requests:
                break
            counter += 1
            current = counter

        try:
            response = session.get(
                generate_url(),
                timeout=args.timeout,
                headers={"User-Agent": headers["User-Agent"] + str(current)},
            )
            success += 1
            if current % 50 == 0:
                print(f"[{current}] HTTP {response.status_code}")
        except requests.RequestException:
            failed += 1
            if current % 50 == 0:
                print(f"[{current}] Error")


mode = "Continuous" if args.infinite else f"{args.requests} requests"

print(f"Testing: {args.url}")
print(f"Threads: {args.threads}")
print(f"Mode: {mode}")
print(f"Rate limit: {'unlimited' if args.rate == 0 else f'{args.rate} req/s'}")
print("Press Ctrl+C to stop.\n")

start_time = time.monotonic()
threads = []

try:
    for _ in range(args.threads):
        t = threading.Thread(target=send_req, daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

except KeyboardInterrupt:
    print("\nStopping test...")
    stop_event.set()
    for t in threads:
        t.join(timeout=3)

elapsed = time.monotonic() - start_time
rps = counter / elapsed if elapsed > 0 else 0

print(f"Total requests:   {counter}")
print(f"Successful:       {success}")
print(f"Failed:           {failed}")
print(f"Time elapsed:     {elapsed:.2f}s")
print(f"Throughput:       {rps:.1f} requests/second")