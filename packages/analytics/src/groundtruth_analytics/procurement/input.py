"""Local, standard-input, and HTTP adapters for JSON procurement data."""

from __future__ import annotations

import gzip
import io
import json
import os
import sys
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from groundtruth_analytics.procurement.models import JsonValue


@dataclass(frozen=True, slots=True)
class LoadedInput:
    documents: tuple[dict[str, JsonValue], ...]
    source_url: str
    retrieved_at: datetime


class ProcurementInputAdapter:
    """Reads JSON, JSON Lines, gzip, or zip from disk, stdin, or HTTP(S)."""

    def __init__(
        self,
        location: str,
        *,
        access_token_env: str = "PY_PROCUREMENT_ACCESS_TOKEN",
        timeout_seconds: float = 60.0,
    ) -> None:
        self.location = location
        self.access_token_env = access_token_env
        self.timeout_seconds = timeout_seconds

    def load(self) -> LoadedInput:
        content, source_url = self._read_bytes()
        expanded = self._expand_archive(content, source_url)
        documents: list[dict[str, JsonValue]] = []
        for name, payload in expanded:
            documents.extend(self._parse_json(payload, name))
        if not documents:
            raise ValueError("Input dataset contains no JSON objects")
        return LoadedInput(tuple(documents), source_url, datetime.now(UTC))

    def _read_bytes(self) -> tuple[bytes, str]:
        if self.location == "-":
            return sys.stdin.buffer.read(), "stdin://procurement"

        parsed = urlparse(self.location)
        if parsed.scheme in {"http", "https"}:
            headers = {"Accept": "application/json, application/zip, application/gzip"}
            access_token = os.environ.get(self.access_token_env)
            if access_token:
                headers["Authorization"] = f"Bearer {access_token}"
            request = Request(self.location, headers=headers)
            with urlopen(request, timeout=self.timeout_seconds) as response:  # noqa: S310
                return response.read(), self.location

        path = Path(self.location).expanduser().resolve()
        return path.read_bytes(), path.as_uri()

    @staticmethod
    def _expand_archive(content: bytes, source_url: str) -> list[tuple[str, bytes]]:
        lower = source_url.lower()
        if content.startswith(b"PK\x03\x04") or lower.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                members = [
                    name
                    for name in archive.namelist()
                    if not name.endswith("/")
                    and (name.lower().endswith(".json") or name.lower().endswith(".jsonl"))
                ]
                if not members:
                    raise ValueError("Zip input contains no .json or .jsonl members")
                return [(name, archive.read(name)) for name in sorted(members)]
        if content.startswith(b"\x1f\x8b") or lower.endswith((".gz", ".gzip")):
            return [(source_url, gzip.decompress(content))]
        return [(source_url, content)]

    @staticmethod
    def _parse_json(content: bytes, name: str) -> list[dict[str, JsonValue]]:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"Input member {name!r} is not UTF-8") from error

        try:
            value = json.loads(text)
        except json.JSONDecodeError as document_error:
            documents: list[dict[str, JsonValue]] = []
            try:
                for line_number, line in enumerate(text.splitlines(), start=1):
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if not isinstance(item, dict):
                        raise ValueError(f"JSON Lines item {line_number} is not an object")
                    documents.append(cast(dict[str, JsonValue], item))
            except (json.JSONDecodeError, ValueError) as line_error:
                raise ValueError(f"Input member {name!r} is not valid JSON or JSON Lines") from (
                    line_error
                )
            if not documents:
                raise ValueError(
                    f"Input member {name!r} contains no JSON objects"
                ) from document_error
            return documents

        if isinstance(value, dict):
            return [cast(dict[str, JsonValue], value)]
        if isinstance(value, list) and all(isinstance(item, dict) for item in value):
            return cast(list[dict[str, JsonValue]], value)
        raise ValueError(f"Input member {name!r} must contain an object or a list of objects")
