"""Validate and apply release metadata from a GPTChangelog JSON draft."""

import argparse
import json
import re
import sys
import tarfile
import zipfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

from gptchangelog import __version__
from gptchangelog.utils import (
    ChangelogError,
    prepend_changelog_to_file,
    validate_changelog_release,
)


def load_draft(path: Path) -> tuple[str, str] | None:
    artifact = json.loads(path.read_text(encoding="utf-8"))
    if artifact["status"] == "no_changes":
        return None
    if artifact["status"] != "generated" or artifact["validation"]["valid"] is not True:
        raise ValueError("Expected a validated release draft.")

    changelog = artifact["changelog"]
    if not isinstance(artifact["version"], str):
        raise ValueError("The release draft is missing a version.")
    version = validate_changelog_release(
        changelog, version=artifact["version"]
    ).removeprefix("v")
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version):
        raise ValueError("The package release requires a stable semantic version.")
    if tuple(map(int, version.split("."))) <= tuple(map(int, __version__.split("."))):
        raise ValueError(f"Draft version {version} must be newer than {__version__}.")
    prepend_changelog_to_file(changelog, version=version, check=True)
    return version, changelog


def apply_draft(version: str, changelog: str) -> None:
    package = Path("gptchangelog/__init__.py")
    source = package.read_text(encoding="utf-8")
    heading = changelog.lstrip("\ufeff\r\n").splitlines()[0]
    release_date = heading.rsplit(" - ", 1)[1].strip()
    for attribute, value in (("__version__", version), ("__date__", release_date)):
        assignment = re.compile(
            rf"^(?P<assignment>{attribute}[ \t]*=[ \t]*)(?P<quote>['\"])[^\r\n]*?(?P=quote)",
            re.MULTILINE,
        )
        source, count = assignment.subn(
            lambda match: f"{match['assignment']}{match['quote']}{value}{match['quote']}",
            source,
        )
        if count != 1:
            raise ValueError(
                f"Expected exactly one {attribute} assignment in {package}."
            )
    prepend_changelog_to_file(changelog, version=version)
    package.write_text(source, encoding="utf-8")


def check_distributions(directory: Path, tag: str) -> None:
    wheels = list(directory.glob("*.whl"))
    archives = list(directory.glob("*.tar.gz"))
    if len(wheels) != 1 or len(archives) != 1:
        raise ValueError("Expected exactly one wheel and one source distribution.")

    with zipfile.ZipFile(wheels[0]) as wheel:
        (metadata_path,) = (
            name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")
        )
        wheel_metadata = wheel.read(metadata_path)
    with tarfile.open(archives[0], "r:gz") as archive:
        (member,) = (
            item
            for item in archive.getmembers()
            if item.isfile()
            and item.name.count("/") == 1
            and item.name.endswith("/PKG-INFO")
        )
        stream = archive.extractfile(member)
        if stream is None:
            raise ValueError("The source distribution metadata is unreadable.")
        with stream:
            source_metadata = stream.read()

    parser = BytesParser(policy=policy.default)
    for artifact, metadata in zip(wheels + archives, (wheel_metadata, source_metadata)):
        version = parser.parsebytes(metadata).get("Version")
        if not version or f"v{version}" != tag:
            raise ValueError(
                f"{artifact.name} has version {version!r}, expected tag {tag!r}."
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preview").add_argument("draft", type=Path)
    commands.add_parser("apply").add_argument("draft", type=Path)
    check = commands.add_parser("check-dist")
    check.add_argument("directory", type=Path)
    check.add_argument("tag")
    args = parser.parse_args()

    try:
        if args.command == "check-dist":
            check_distributions(args.directory, args.tag)
        else:
            draft = load_draft(args.draft)
            if draft is not None:
                version, changelog = draft
                if args.command == "preview":
                    print(changelog, file=sys.stderr, end="")
                    print(version)
                else:
                    apply_draft(version, changelog)
    except (
        ChangelogError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        tarfile.TarError,
        zipfile.BadZipFile,
    ) as exc:
        print(f"Release validation failed. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
