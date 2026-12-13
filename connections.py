"""Offline discovery, presence and device approval."""
import hashlib
import secrets
import socket
import threading
import time

_lock = threading.Lock()
_seen = {}
_pending = {}


def discover(server):
    def respond():
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                sock.bind((server.server_address[0], 39843))
            except OSError:
                return
            while True:
                try:
                    data, addr = sock.recvfrom(64)
                    if data == b"RPCS discover 1":
                        sock.sendto(f"RPCS 1 {server.server_address[1]}".encode(), addr)
                except OSError:
                    return
    threading.Thread(target=respond, daemon=True).start()


def identity(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def touch(key, label):
    with _lock:
        now = time.monotonic()
        for old in list(_seen):
            if now - _seen[old][0] > 15:
                del _seen[old]
                _pending.pop(old, None)
        if label:
            _seen[key] = (now, label)
        else:
            _seen.pop(key, None)
        return sorted(label for _, label in _seen.values())


def announce(state, secret, name):
    key = identity(secret)
    pairing = state["devices"].get(key, {})
    member = next((m for m in state["band"]["members"] if m["id"] == pairing.get("member")), None)
    label = pairing.get("name", name)
    with _lock:
        if not member:
            _pending[key] = label
    touch(key, f"{label} · {member['name']} ({member['instrument']})" if member else f"{label} · Pending")
    return member, key[:6].upper()


def devices(state):
    touch("", None)
    with _lock:
        entries = {key: {"name": name} for key, name in _pending.items()}
        entries.update(state["devices"])
        return [dict(row, id=key, online=key in _seen) for key, row in entries.items()]


def assign(state, data):
    key = data.get("id")
    if not isinstance(key, str) or not any(d["id"] == key for d in devices(state)):
        raise ValueError("Screen unavailable.")
    if data.get("action") == "revoke":
        state["devices"].pop(key, None)
    else:
        name = str(data.get("name", "")).strip()[:48]
        member = data.get("member")
        if not name or not any(m["id"] == member for m in state["band"]["members"]):
            raise ValueError("Choose a member and enter a screen name.")
        state["devices"][key] = {"name": name, "member": member}
    with _lock:
        _pending.pop(key, None)
        _seen.pop(key, None)
