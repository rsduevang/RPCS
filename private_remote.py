"""Explicit transfer of RPCS archives through a private GitHub repository."""

import base64
import json
import re
import urllib.error
import urllib.request
from https_trust import create_context
from datetime import datetime, timezone

import band_transfer


REPOSITORY = re.compile(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}\Z")
FILENAME = re.compile(r"rpcs-\d{8}T\d{6}Z-(?:backup|changes|home)-[a-f0-9]{64}\.rpcs\Z")
REMOTE_LIMIT = 40 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def github_request(repo, token, endpoint="", body=None, raw=False):
    url = f"https://api.github.com/repos/{repo}{endpoint}"
    headers = {
        "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
        "User-Agent": "RPCS-private-transfer",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method="PUT" if body is not None else "GET")
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=create_context())).open(request, timeout=16) as response:
        limit = REMOTE_LIMIT if raw else 2 * 1024 * 1024
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("The remote file or listing is too large.")
    return data if raw else json.loads(data)


def remote_action(payload, validate_song):
    repo, token, action = payload.get("repository"), payload.get("token"), payload.get("action")
    if (not isinstance(repo, str) or not REPOSITORY.fullmatch(repo) or repo.split("/")[1] in (".", "..") or
            not isinstance(token, str) or re.fullmatch(r"[A-Za-z0-9_]{20,300}", token) is None):
        raise ValueError("Enter a GitHub repository as owner/name and a valid access token.")
    archive = None
    name = None
    if action == "upload":
        archive = payload.get("archive")
        metadata = band_transfer.open_archive(archive, validate_song)
        stamp = datetime.fromisoformat(metadata["created"]).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        name = f"rpcs-{stamp}-{metadata['kind']}-{archive['sha256']}.rpcs"
        data = band_transfer.canonical(archive)
        if len(data) > REMOTE_LIMIT:
            raise ValueError("The remote file or listing is too large.")
    elif action == "download":
        name = payload.get("name")
        if not isinstance(name, str) or FILENAME.fullmatch(name) is None:
            raise ValueError("Choose an RPCS archive from the private repository.")
    elif action != "list":
        raise ValueError("Unknown private transfer action.")

    try:
        repository = github_request(repo, token)
    except urllib.error.HTTPError as error:
        raise ValueError("GitHub could not open the repository. Check the repository name and token.") from error
    if not isinstance(repository, dict) or repository.get("private") is not True:
        raise ValueError("Choose a private GitHub repository.")

    contents = "/contents/rpcs-archives"
    if action == "list":
        try:
            files = github_request(repo, token, contents)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                files = []
            else:
                raise
        if not isinstance(files, list):
            raise ValueError("The RPCS archive folder is unavailable.")
        return {"files": sorted((item["name"] for item in files if isinstance(item, dict) and
                                item.get("type") == "file" and FILENAME.fullmatch(str(item.get("name", "")))), reverse=True)}
    if action == "download":
        archive = json.loads(github_request(repo, token, f"{contents}/{name}", raw=True))
        band_transfer.open_archive(archive, validate_song)
        if not name.endswith(f"-{archive['sha256']}.rpcs"):
            raise ValueError("Archive integrity check failed.")
        return {"archive": archive}
    github_request(repo, token, f"{contents}/{name}", body=band_transfer.canonical({
        "message": f"Add RPCS {metadata['kind']} archive",
        "content": base64.b64encode(data).decode("ascii"),
    }))
    return {"name": name}
