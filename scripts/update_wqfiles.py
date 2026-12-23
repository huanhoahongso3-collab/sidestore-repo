#!/usr/bin/env python3
"""Update WQ Files entry in source.json from kolbicz/WQFiles latest GitHub release."""

import json
import os
import sys
import urllib.request

SOURCE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "source.json")
BUNDLE_ID = "cz.kolbi.wqfiles"
RELEASES_API = "https://api.github.com/repos/kolbicz/WQFiles/releases/latest"
UPSTREAM_SOURCE_URL = "https://raw.githubusercontent.com/kolbicz/WQFiles/main/source.json"


def fetch_json(url: str) -> dict:
    headers = {"User-Agent": "sidestore-repo-updater"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def main() -> int:
    release = fetch_json(RELEASES_API)
    tag = (release.get("tag_name") or "").lstrip("v")
    published = (release.get("published_at") or "")[:10]
    asset = next(
        (a for a in release.get("assets", []) if a.get("name") == "WQFiles.ipa"),
        None,
    )
    if not asset:
        print("ERROR: WQFiles.ipa asset not found in latest release", file=sys.stderr)
        return 1

    download_url = asset["browser_download_url"]
    size = int(asset["size"])

    # Enrich with upstream source.json metadata (localizedDescription, buildVersion, minOSVersion)
    version_entry = {
        "version": tag,
        "date": published,
        "localizedDescription": (release.get("body") or f"WQ Files {tag}")[:1000],
        "downloadURL": download_url,
        "size": size,
        "minOSVersion": "15.0",
    }

    try:
        upstream = fetch_json(UPSTREAM_SOURCE_URL)
        upstream_app = next(
            (a for a in upstream.get("apps", []) if a.get("bundleIdentifier") == BUNDLE_ID),
            None,
        )
        if upstream_app and upstream_app.get("versions"):
            match = next(
                (v for v in upstream_app["versions"] if v.get("version") == tag),
                None,
            )
            if match:
                version_entry = dict(match)
                version_entry["downloadURL"] = download_url
                version_entry["size"] = size
    except Exception as exc:
        print(f"WARN: Could not fetch upstream source.json: {exc}", file=sys.stderr)

    with open(SOURCE_PATH, "r", encoding="utf-8") as f:
        source = json.load(f)

    app = next(
        (a for a in source.get("apps", []) if a.get("bundleIdentifier") == BUNDLE_ID),
        None,
    )
    if not app:
        print(f"ERROR: {BUNDLE_ID} not found in {SOURCE_PATH}", file=sys.stderr)
        return 1

    existing_versions = app.get("versions", [])
    latest_existing = existing_versions[0] if existing_versions else None
    if latest_existing and (
        latest_existing.get("version") == version_entry.get("version")
        and latest_existing.get("downloadURL") == version_entry.get("downloadURL")
        and latest_existing.get("size") == version_entry.get("size")
    ):
        print(f"No update needed: WQ Files is already at {tag}.")
        return 0

    # Replace or prepend latest version (keep up to 5 recent versions)
    filtered = [v for v in existing_versions if v.get("version") != version_entry.get("version")]
    app["versions"] = [version_entry] + filtered[:4]

    with open(SOURCE_PATH, "w", encoding="utf-8") as f:
        json.dump(source, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"Updated WQ Files to {tag} ({size} bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
