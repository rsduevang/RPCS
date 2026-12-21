"""Offline personal workspaces and explicit LAN archive exchange."""

import http.client
import ipaddress
import json
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

import band_transfer

SHARES = {}
SHARE_LOCK = threading.Lock()
SHARE_LIFETIME = 600
LAN_NETWORKS = tuple(ipaddress.ip_network(network) for network in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
    "fc00::/7", "fe80::/10", "::1/128",
))


def lan_target(value, *, sharing=False):
    message = "Enter a local RPCS link with an IP address and port."
    try:
        url = urlsplit(str(value).strip())
        address = ipaddress.ip_address(url.hostname or "")
        port = url.port or 80
    except ValueError as exc:
        raise ValueError(message) from exc
    band_transfer.require(url.scheme == "http" and not url.username and not url.password and not url.fragment
                          and any(address in network for network in LAN_NETWORKS), message)
    if sharing:
        band_transfer.require(re.fullmatch(r"/api/personal/share/[A-Za-z0-9_-]{32,64}", url.path)
                              and not url.query, "Enter a valid RPCS sharing link.")
    else:
        band_transfer.require(url.path in ("", "/", "/rehearsal", "/rehearsal/"), message)
    return address.compressed, port, url.path


def fetch_lan(value, path=None, payload=None):
    address, port, share_path = lan_target(value, sharing=path is None)
    connection = http.client.HTTPConnection(address, port, timeout=5)
    try:
        if payload is None:
            connection.request("GET", path or share_path)
        else:
            connection.request("POST", path, body=band_transfer.canonical(payload),
                               headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        raw = response.read(band_transfer.MAX_BYTES + 1)
        band_transfer.require(len(raw) <= band_transfer.MAX_BYTES, "The archive is too large.")
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise ValueError("The other device did not return RPCS data.") from exc
        band_transfer.require(isinstance(data, dict), "The other device did not return RPCS data.")
        return response.status, data
    except (OSError, http.client.HTTPException) as exc:
        raise ValueError("Could not connect to the other RPCS device.") from exc
    finally:
        connection.close()


def profile(state):
    member = next((person for person in state["band"]["members"]
                   if person["id"] == state.get("personal_profile_id")), None)
    return {"member": member, "band": state["band"]["name"]}


def select_profile(state, payload, display_choices):
    band = state["band"]
    member_id = payload.get("member_id")
    if payload.get("action") == "clear":
        state["personal_profile_id"] = None
        return
    if payload.get("action") == "select":
        band_transfer.require(any(person["id"] == member_id for person in band["members"]), "Choose a musician configured in Settings.")
        state["personal_profile_id"] = member_id
        return
    band_transfer.require(payload.get("action") == "save", "Invalid profile action.")
    def field(name, limit):
        return re.sub(r"[\x00-\x1f\x7f]", "", str(payload.get(name, ""))).strip()[:limit]
    name, instrument = field("name", 60), field("instrument", 60)
    band_transfer.require(bool(name and instrument), "Enter both a name and an instrument or role for each member.")
    display = payload.get("display", "follow")
    band_transfer.require(display in display_choices, "Choose a chord display.")
    member = next((person for person in band["members"] if person["id"] == member_id), None)
    if member is None:
        band_transfer.require(not member_id, "Choose a musician configured in Settings.")
        band_transfer.require(len(band["members"]) < 40, "Add up to 40 band members.")
        member = {"id": secrets.token_hex(8)}
        band["members"].append(member)
    existing_role = next((role for role in band["roles"] if role.get("name", "").casefold() == instrument.casefold()), None)
    if existing_role:
        instrument = existing_role["name"]
    member.update(name=name, instrument=instrument, sings=payload.get("sings") is True, display=display)
    if not existing_role:
        band["roles"].append({"name": instrument, "display": "follow", "offset": 0})
    band["name"] = field("band", 100)
    state["personal_profile_id"] = member["id"]
    for participant in state["rehearsal"]["participants"]:
        if participant.get("id") == member["id"]:
            participant.update(member)


def selected_archive(snapshot, payload, member):
    song_ids = payload.get("song_ids", [])
    setlist_ids = payload.get("setlist_ids", [])
    band_transfer.require(band_transfer.valid_ids(song_ids) and band_transfer.valid_ids(setlist_ids))
    band_transfer.require(set(song_ids) <= snapshot["songs"].keys() and set(setlist_ids) <= snapshot["setlists"].keys(),
                          "The library changed. Select the songs or setlists again.")
    sets = {key: snapshot["setlists"][key] for key in setlist_ids}
    selected = set(song_ids) | {song_id for item in sets.values() for song_id in item["song_ids"]}
    band_transfer.require(bool(selected or sets), "Choose songs or setlists to share.")
    private = payload.get("include_private") is True
    band_transfer.require(not private or member, "Choose your personal profile before sharing private notes.")
    notes = {key: note for key, note in snapshot["notes"].items() if note["song_id"] in selected and (
        note["visibility"] == "public" or (private and note["participant_id"] == member["id"]))}
    content = {"songs": {key: snapshot["songs"][key] for key in selected}, "setlists": sets, "notes": notes, "settings": {}}
    return band_transfer.make_archive("changes", band_transfer.changes_between(content))


def store_share(archive):
    data = band_transfer.canonical(archive)
    band_transfer.require(len(data) <= band_transfer.MAX_BYTES - 4096, "The archive is too large.")
    with SHARE_LOCK:
        now = time.monotonic()
        for token in list(SHARES):
            if SHARES[token][0] <= now:
                SHARES.pop(token)
        band_transfer.require(len(SHARES) < 10, "Cancel an existing share before creating another one.")
        token = secrets.token_urlsafe(32)
        SHARES[token] = (now + SHARE_LIFETIME, archive)
    return token


def read_share(token):
    with SHARE_LOCK:
        item = SHARES.get(token)
        if item and item[0] > time.monotonic():
            return item[1]
        SHARES.pop(token, None)
        return None


def cancel_share(token):
    with SHARE_LOCK:
        SHARES.pop(token, None)


def song_match(remote, songs, metadata):
    if not remote or not isinstance(remote.get("text"), str):
        return None
    incoming = metadata(remote["text"])
    identity = tuple(incoming.get(key, "").strip().casefold() for key in ("title", "artist"))
    if not identity[0]:
        return None
    candidates = []
    for key, text in songs.items():
        fields = metadata(text)
        if tuple(fields.get(field, "").strip().casefold() for field in ("title", "artist")) == identity:
            candidates.append(key)
    return candidates[0] if len(candidates) == 1 else None


def session_archive(remote, notes, snapshot, member, metadata, validate_song):
    text, fields = validate_song(remote.get("text"))
    song_id = song_match(remote, snapshot["songs"], metadata)
    if not song_id:
        song_id = remote.get("id")
        band_transfer.validate_record("songs", song_id, text, validate_song)
        if song_id in snapshot["songs"]:
            song_id = "shared-" + secrets.token_hex(12)
    content = {"songs": {song_id: text}, "setlists": {}, "notes": {}, "settings": {}}
    for note in notes:
        if not isinstance(note, dict) or note.get("song_id") != remote.get("id"):
            continue
        note = dict(note, song_id=song_id, song_title=fields["title"])
        if note.get("visibility") == "private":
            if not member:
                continue
            note["participant_id"] = member["id"]
        band_transfer.validate_record("notes", note.get("id"), note, validate_song)
        content["notes"][note["id"]] = note
    return band_transfer.make_archive("changes", band_transfer.changes_between(content))
