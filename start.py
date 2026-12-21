
import requests
import threading
import sys
import argparse
import random
import string
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

parser = argparse.ArgumentParser("HTTP Load Testing Script")

parser.add_argument("url", help="Target URL", type=str)
parser.add_argument(
    "threads",
    help="Number of concurrent threads",
    type=int,
    nargs="?",
    default=2
)
parser.add_argument(
    "--requests",
    help="Total number of requests",
    type=int,
    default=100
)

args = parser.parse_args()

if args.threads < 1:
    print("Threads must be greater than 0.")
    sys.exit(1)

if args.requests < 1:
    print("Request count must be greater than 0.")
    sys.exit(1)

try:
    response = requests.get(args.url, timeout=10)
    print(f"Target reachable: HTTP {response.status_code}")
except requests.RequestException:
    print("Invalid URL or target unavailable.")
    sys.exit(1)


def generate_url():
    random_value = ''.join(
        random.choices(
            string.ascii_letters + string.digits,
            k=12
        )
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


counter = 0
counter_lock = threading.Lock()


def send_req():
    global counter

    while True:
        with counter_lock:
            if counter >= args.requests:
                break

            counter += 1

        url = generate_url()

        try:
            response = requests.get(url, timeout=10)
            print(f"[{counter}] HTTP {response.status_code}")

        except requests.RequestException as e:
            print(f"[{counter}] Error: {e}")


print(
    f"Testing {args.url} "
    f"with {args.threads} threads "
    f"and {args.requests} requests."
)

threads = []

for _ in range(args.threads):
    thread = threading.Thread(target=send_req)
    thread.start()
    threads.append(thread)

for thread in threads:
    thread.join()

print("Testing completed.")
