
import requests
import threading
import sys
import argparse
import random
import string
import time
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

parser = argparse.ArgumentParser("HTTP Load Testing Script")

parser.add_argument("url", type=str, help="Target URL")
parser.add_argument("threads", type=int, nargs="?", default=2)
parser.add_argument("--requests", type=int, default=100)
parser.add_argument("--infinite", action="store_true")
parser.add_argument("--rate", type=float, default=2)

args = parser.parse_args()

if args.threads < 1 or args.rate <= 0:
    print("Threads and rate must be positive.")
    sys.exit(1)

if not args.infinite and args.requests < 1:
    print("Request count must be positive.")
    sys.exit(1)

try:
    response = requests.get(args.url, timeout=10)
    print(f"Target reachable: HTTP {response.status_code}")
except requests.RequestException as e:
    print(f"Target unavailable: {e}")
    sys.exit(1)

counter = 0
counter_lock = threading.Lock()
rate_lock = threading.Lock()
next_request_time = 0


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
    global counter, next_request_time

    session = requests.Session()

    while True:
        with counter_lock:
            if not args.infinite and counter >= args.requests:
                break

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
            response = session.get(generate_url(), timeout=10)
            print(f"[{current}] HTTP {response.status_code}")

        except requests.RequestException as e:
            print(f"[{current}] Error: {e}")

    session.close()


mode = "Continuous" if args.infinite else f"{args.requests} requests"

print(f"Testing: {args.url}")
print(f"Threads: {args.threads}")
print(f"Mode: {mode}")
print(f"Rate limit: {args.rate} requests/second")
print("Press Ctrl+C to stop.")

threads = []

try:
    for _ in range(args.threads):
        t = threading.Thread(target=send_req)
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

except KeyboardInterrupt:
    print("\nStopping test...")

print(f"Completed requests: {counter}")
