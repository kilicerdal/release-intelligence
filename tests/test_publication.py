import hashlib
import json

import pytest

from scripts.package_release import validate
from scripts.publication import archived_evidence, licenses


@pytest.mark.parametrize(
    "name",
    [
        "test/trace.har",
        "storageState.json",
        "record.JSONL",
        ".SSH/config",
        "backup.sqlite3",
        "docs/.Env.production",
        "cookies.txt",
        ".KUBE/config",
        "dashboard/screenshot.MOV",
        "docs/Target/out",
        "old/run.tar.gz",
    ],
)
def test_private_material_rejected_even_in_a_nested_folder(name):
    with pytest.raises(ValueError):
        validate(name, b"example")


@pytest.mark.parametrize(
    "example",
    [
        b"Bearer " + b"z" * 35,
        b"postgresql:" + b"//app:example@server",
        b"reviewer" + b"@" + b"site.invalid",
        b"C:" + b"\\Users\\tester\\project",
        b"npm_" + b"a" * 34,
    ],
)
def test_sensitive_values_are_never_echoed(example):
    with pytest.raises(ValueError) as error:
        validate("review.txt", example)
    assert example not in str(error.value).encode()


def test_interpolation_only_allowed_in_compose():
    url = b"postgresql:" + b"//reviewer:${RI_DB_PASSWORD}@db"
    validate("compose.yaml", url)
    with pytest.raises(ValueError):
        validate(
            "compose.yaml", url + b"\n" + url.replace(b"${RI_DB_PASSWORD}", b"value")
        )


def test_archived_reports_protect_their_media():
    digest = hashlib.sha256(b"frame").hexdigest()
    entries = {
        f"evaluation/v5.0/verification{version}.json": json.dumps(
            {"additional_evidence": {"sha256": {"film": digest}}}
        ).encode()
        for version in ("", "-rc2")
    }
    entries["film"] = b"frame"
    assert archived_evidence(entries) == 2
    entries["film"] = b"changed"
    with pytest.raises(ValueError, match="Changed v5.0"):
        archived_evidence(entries)


def test_attribution_must_appear_in_the_portable_notices_template():
    names = [f"module{i}/LICENSE" for i in range(11)]
    body = ("\n".join(names) + "\n").encode()
    entries = {
        "LICENSE": b"MIT License\nErdal Kilic",
        "evaluation/independent/UPSTREAM-LICENSE": b"Permission is hereby granted",
        "scripts/studio.cjs": json.dumps(names).encode(),
        "demo/interactive/index.html": b'<template id="third-party-licenses">'
        + body
        + b"</template>",
    }
    assert licenses(entries) == 11
    entries["demo/interactive/index.html"] = b"<p>" + body + b"</p>"
    with pytest.raises(ValueError, match="Incomplete third-party"):
        licenses(entries)
