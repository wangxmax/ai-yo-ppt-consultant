"""Check one explicitly provided profile against the current project. Never stores data."""
import argparse
import json
from datetime import date
from pathlib import Path


def validate(profile, client, scope, template, version):
    if not isinstance(profile, dict) or profile.get("schema") != "ppt-consultant.profile.v1":
        raise ValueError("Invalid profile format")
    ref, grant = profile.get("template"), profile.get("confirmation")
    if not isinstance(ref, dict) or not isinstance(grant, dict):
        raise ValueError("Missing template or confirmation record")
    for key, expected, actual in (
        ("client", client, profile.get("client_key")),
        ("scope", scope, profile.get("allowed_scope")),
        ("confirmation scope", scope, grant.get("scope")),
        ("reference", template, ref.get("reference")),
        ("version", version, ref.get("version")),
        ("confirmation", "confirmed", grant.get("state")),
    ):
        if not isinstance(expected, str) or not expected.strip() or expected != actual:
            raise ValueError(f"Missing or mismatched {key}")
    if not all(isinstance(grant.get(k), str) and grant[k].strip() for k in ("confirmed_by", "confirmed_at")):
        raise ValueError("Missing confirmation metadata")
    date.fromisoformat(grant["confirmed_at"][:10])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    for option in ("client", "scope", "template", "version"):
        ap.add_argument("--" + option, required=True)
    a = ap.parse_args()
    try:
        validate(json.loads(a.file.read_text(encoding="utf-8-sig")), a.client, a.scope, a.template, a.version)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    print("Metadata matches. Verify current permission and actual template separately.")


if __name__ == "__main__":
    main()
