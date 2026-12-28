"""Loopback demo identity or explicit, project-scoped HTTP Basic credentials."""

import hashlib
import json
import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials


@dataclass(frozen=True)
class Identity:
    user: str | None = None
    projects: tuple[str, ...] | None = None
    review: bool = True

    def permits(self, project):
        return self.projects is None or project in self.projects


def authenticate(credentials: HTTPBasicCredentials | None):
    path = os.environ.get("RI_ACCESS_FILE")
    if path is None:
        return Identity()
    records = json.loads(Path(path).read_text())
    if credentials:
        record = records.get(credentials.username)
        actual = hashlib.sha256(credentials.password.encode()).hexdigest()
        if (
            record
            and secrets.compare_digest(record["digest"], actual)
            and record["role"] in {"reader", "reviewer"}
        ):
            return Identity(
                credentials.username,
                tuple(record["projects"]),
                record["role"] == "reviewer",
            )
    raise HTTPException(
        401,
        "Sign in to access evidence",
        headers={"WWW-Authenticate": 'Basic realm="Release Intelligence"'},
    )


def provision(user, projects, role):
    if not all(re.fullmatch(r"[a-z0-9-]{2,40}", item) for item in [user, *projects]):
        raise ValueError("Use lowercase alphanumeric identifiers with hyphens")
    path = Path(os.environ.get("RI_ACCESS_FILE", ".local/access.json"))
    path.parent.mkdir(exist_ok=True)
    data = json.loads(path.read_text()) if path.exists() else {}
    if user in data:
        raise ValueError("User already exists")
    key = secrets.token_urlsafe(32)
    data[user] = {
        "digest": hashlib.sha256(key.encode()).hexdigest(),
        "projects": projects,
        "role": role,
    }
    with path.with_suffix(".tmp").open("x") as stream:
        os.chmod(stream.name, 0o600)
        json.dump(data, stream)
    path.with_suffix(".tmp").replace(path)
    return key
