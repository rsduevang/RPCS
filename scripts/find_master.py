"""Find a local RPCS server before opening the kiosk browser."""
import os
import socket
import sys
import time
import urllib.request

browser, screen = sys.argv[1:]
while True:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        client.settimeout(2)
        try:
            client.sendto(b"RPCS discover 1", ("255.255.255.255", 39843))
            answer, (host, _) = client.recvfrom(64)
            if not answer.startswith(b"RPCS 1 "):
                continue
            port = int(answer[7:])
        except (ValueError, OSError):
            host, port = "10.42.0.1", 8000
    url = f"http://{host}:{port}"
    try:
        with urllib.request.urlopen(url + "/api/presence", timeout=3) as reply:
            if b'"roster"' in reply.read(4096):
                os.execl(browser, browser, "--kiosk", "--no-first-run", url + "/screen/" + screen)
    except (OSError, ValueError):
        pass
    time.sleep(3)
