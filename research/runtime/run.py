"""Private template. Install as run.py only on the reviewed private main."""

import json
import os
from pathlib import Path
import re
import sys

import httpx

from inv.daily.api_provider import ApiDiagnostic, DEEP, MINI, SAMPLE
from inv.ingest.canonical import digest, encode

REPO = "GordonYeh39/investment-runtime"
DRIVE = "https://www.googleapis.com/drive/v3/files/"


def claim(task):
    # POST creates a new reference only. Never delete or update either slot.
    if task not in (MINI, DEEP):
        return False
    ref = "refs/tags/used-" + task
    sha = os.environ["GITHUB_SHA"]
    response = httpx.post(
        f"https://api.github.com/repos/{REPO}/git/refs",
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
        json={"ref": ref, "sha": sha},
        timeout=15,
        trust_env=False,
    )
    return (
        response.status_code == 201
        and response.json()["ref"] == ref
        and response.json()["object"]["sha"] == sha
    )


def main():
    cfg = json.loads(Path("approval.json").read_bytes())
    if cfg.get("enabled") is not True or os.environ["GITHUB_REPOSITORY"] != REPO:
        raise ValueError
    if cfg["public_sha"] != os.environ["PUBLIC_SHA"] or not re.fullmatch(
        "[0-9a-f]{40}", cfg["public_sha"]
    ):
        raise ValueError
    task = cfg["task"]
    parent = cfg["folder"]
    if not re.fullmatch("[a-zA-Z0-9_-]+", parent):
        raise ValueError
    with httpx.Client(
        headers={"Authorization": "Bearer " + os.environ["DRIVE_ACCESS_TOKEN"]},
        timeout=30,
        trust_env=False,
    ) as drive:

        def check(key):
            if not re.fullmatch("[a-zA-Z0-9_-]+", key):
                raise ValueError
            info = (
                drive.get(DRIVE + key, params={"fields": "shared,trashed,parents,name"})
                .raise_for_status()
                .json()
            )
            if (
                info["shared"] is not False
                or info["trashed"]
                or (key != parent and info["parents"] != [parent])
            ):
                raise ValueError
            return info["name"]

        def download(key):
            check(key)
            return drive.get(DRIVE + key, params={"alt": "media"}).raise_for_status().content

        if check(parent) != cfg["session"]:
            raise ValueError
        raw = SAMPLE.encode()
        if task == DEEP:
            raw = download(cfg["projection"])
            if json.loads(raw)["session"] != cfg["session"]:
                raise ValueError

        def archive(record):
            body = dict(
                record,
                day=cfg["session"],
                runtime_sha=os.environ["GITHUB_SHA"],
                run=os.environ["GITHUB_RUN_ID"],
                public_sha=cfg["public_sha"],
            )
            data = encode(body)
            name = digest(body) + ".json"
            # Drive requires multipart/related, not an HTML form.
            content = httpx.Request(
                "POST",
                "https://www.googleapis.com",
                files={
                    "metadata": (
                        None,
                        encode({"name": name, "parents": [parent]}),
                        "application/json",
                    ),
                    "media": (None, data, "application/json"),
                },
            )
            mime = content.headers["content-type"].replace("form-data", "related")
            result = drive.post(
                "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
                headers={"Content-Type": mime},
                content=content.read(),
            ).raise_for_status()
            if download(result.json()["id"]) != data:
                raise ValueError

        ApiDiagnostic(task, cfg, archive, claim).generate(raw)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(
            "Blocked or unresolved. Inspect private slots and archive. Never retry automatically."
        )
