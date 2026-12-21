"""Versioned, offline band snapshots and changes. Archives contain data only."""

import hashlib
import hmac
import json
import re
from datetime import datetime, timezone


FORMAT = "rpcs-band"
MAX_BYTES = 48 * 1024 * 1024
COLLECTIONS = ("songs", "setlists", "notes", "settings")
KEY = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def make_archive(kind, content, member_id=""):
    payload = {
        "format": FORMAT,
        "version": 1,
        "kind": kind,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "member_id": member_id,
        "content": content,
    }
    return {**payload, "sha256": digest(payload)}


def require(condition, message="This archive contains invalid band data."):
    if not condition:
        raise ValueError(message)


def valid_key(value):
    return isinstance(value, str) and KEY.fullmatch(value) is not None


def valid_text(value, limit, required=False):
    return isinstance(value, str) and len(value) <= limit and "\x00" not in value and (not required or bool(value.strip()))


def valid_ids(values):
    return isinstance(values, list) and all(valid_key(value) for value in values)


def validate_record(group, key, value, validate_song):
    require(valid_key(key))
    if group == "songs":
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", key) is not None)
        validate_song(value)
    elif group == "setlists":
        require(isinstance(value, dict) and value.get("id") == key and
                valid_text(value.get("name"), 100, True) and valid_ids(value.get("song_ids")))
    elif group == "notes":
        require(isinstance(value, dict) and value.get("id") == key and valid_key(value.get("song_id")) and
                value.get("visibility") in ("public", "private") and valid_key(value.get("participant_id")) and
                (value["participant_id"] == "all") == (value["visibility"] == "public") and
                value.get("created_by") in ("band-leader", "member") and valid_text(value.get("note"), 2000, True) and
                all(valid_text(value.get(field), 256) for field in ("name", "instrument", "song_title", "location")) and
                all(type(value.get(field, 0)) is int for field in ("created_at", "updated_at", "kept_at")))
    elif key == "band":
        require(isinstance(value, dict) and valid_text(value.get("name"), 100) and
                value.get("language") in ("en", "da") and isinstance(value.get("members"), list) and
                isinstance(value.get("roles"), list) and len(value["members"]) <= 40 and len(value["roles"]) <= 100 and
                value.get("master_display", "chords") in ("chords", "bass", "nashville", "chords-nashville", "bass-nashville") and
                value.get("musician_display", "chords") in ("chords", "bass", "nashville", "chords-nashville", "bass-nashville") and
                type(value.get("scroll_speed", 0.2)) in (int, float) and 0.01 <= value.get("scroll_speed", 0.2) <= 5 and
                type(value.get("bpm_pulse", True)) is bool and value.get("count_direction", "ascending") in ("ascending", "descending") and
                type(value.get("count_delay", 0)) is int and 0 <= value.get("count_delay", 0) <= 60)
        for member in value["members"]:
            require(isinstance(member, dict) and valid_key(member.get("id")) and len(member["id"]) >= 8 and
                    valid_text(member.get("name"), 60, True) and valid_text(member.get("instrument"), 60, True) and
                    type(member.get("sings")) is bool and
                    member.get("display", "follow") in ("follow", "chords", "bass", "nashville", "chords-nashville", "bass-nashville"))
        for role in value["roles"]:
            require(isinstance(role, dict) and valid_text(role.get("name"), 60, True) and
                    role.get("display") in ("follow", "chords", "bass", "nashville", "chords-nashville", "bass-nashville") and type(role.get("offset")) is int and abs(role["offset"]) <= 12)
        require(len({member["id"] for member in value["members"]}) == len(value["members"]))
        require(len({role["name"].casefold() for role in value["roles"]}) == len(value["roles"]))
    elif key == "lighting":
        require(value in ("auto", "stage-dark", "bright-room"))
    elif key == "rehearsal":
        require(valid_ids(value))
    elif key in ("active_setlist", "current_song", "rehearsal_song"):
        require(value is None or valid_key(value))
    else:
        require(False)


def open_archive(archive, validate_song):
    require(isinstance(archive, dict), "Choose an RPCS archive.")
    header = {key: value for key, value in archive.items() if key != "sha256"}
    require(header.get("format") == FORMAT and type(header.get("version")) is int and header["version"] == 1,
            "This archive version is unsupported.")
    checksum = archive.get("sha256")
    require(isinstance(checksum, str) and hmac.compare_digest(checksum, digest(header)),
            "Archive integrity check failed.")
    kind, created = header.get("kind"), header.get("created")
    require(kind in ("backup", "changes", "home") and valid_text(created, 48, True))
    member = header.get("member_id")
    require(member == "" or valid_key(member))
    require(kind != "home" or bool(member))
    content = header.get("content")
    require(isinstance(content, dict) and set(content) == set(COLLECTIONS))
    for group in COLLECTIONS:
        require(isinstance(content[group], dict))
        for key, value in content[group].items():
            require(valid_key(key))
            if kind == "changes":
                require(isinstance(value, dict) and set(value) == {"before", "after"})
                before, after = value["before"], value["after"]
                require(before is None or isinstance(before, str) and HASH.fullmatch(before) is not None)
                require(after is not None or before is not None)
                value = after
                if value is None:
                    continue
            validate_record(group, key, value, validate_song)
            if group == "notes" and member:
                require(value["visibility"] == "public" or value["participant_id"] == member)
    if kind == "home":
        require([entry["id"] for entry in content["settings"].get("band", {}).get("members", [])] == [member])
    return header


def changes_between(current, base=None):
    result = {group: {} for group in COLLECTIONS}
    for group in COLLECTIONS:
        previous = base[group] if base else {}
        for key in sorted(current[group].keys() | previous.keys()):
            before, after = previous.get(key), current[group].get(key)
            if before != after:
                result[group][key] = {"before": digest(before) if before is not None else None, "after": after}
    return result


def planned_changes(current, archive):
    """Keep local edits unless their author explicitly picks the incoming record."""
    incoming = archive["content"]
    if archive["kind"] != "changes":
        incoming = changes_between(incoming, current)
    rows = []
    for group in COLLECTIONS:
        for key, entry in incoming[group].items():
            existing, after = current[group].get(key), entry["after"]
            if existing == after:
                continue
            before = digest(existing) if existing is not None else None
            rows.append({
                "group": group,
                "key": key,
                "status": "conflict" if before != entry["before"] else "delete" if after is None else "update" if existing is not None else "add",
                "local": existing,
                "incoming": after,
            })
    return rows
