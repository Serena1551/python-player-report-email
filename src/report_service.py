"""Generate a player report and deliver its HTML summary through Infrai."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str, opener=urlopen) -> None:
        self.api_key = api_key
        self.opener = opener

    def send_email(self, payload: dict[str, str], request_id: str) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            "https://api.infrai.cc/v1/email/send",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Idempotency-Key": request_id,
            },
        )
        for attempt in range(3):
            try:
                response = self.opener(request, timeout=20)
                status = response.status
                raw = response.read()
                headers = response.headers
            except HTTPError as error:
                status = error.code
                raw = error.read()
                headers = error.headers
            except URLError as error:
                if attempt == 2:
                    raise RuntimeError(f"email transport failed: {error}") from error
                time.sleep(2**attempt)
                continue

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = detail.get("code", "REQUEST_REJECTED")
                if status == 429 and attempt < 2:
                    retry_after = headers.get("Retry-After")
                    delay = int(retry_after) if retry_after and retry_after.isdigit() else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(code, detail, status)
            if status >= 500 and attempt < 2:
                time.sleep(2**attempt)
                continue
            return envelope["data"]
        raise RuntimeError("email request did not complete")


@dataclass(frozen=True)
class PlayerAsset:
    asset_id: str
    title: str
    status: str


@dataclass(frozen=True)
class LiveEvent:
    event_id: str
    name: str
    score: int


@dataclass(frozen=True)
class ModerationItem:
    item_id: str
    reason: str
    priority: str


@dataclass(frozen=True)
class PlayerReportRequest:
    player_id: str
    recipient: str
    assets: tuple[PlayerAsset, ...]
    events: tuple[LiveEvent, ...]
    moderation_queue: tuple[ModerationItem, ...]


@dataclass(frozen=True)
class ReportResult:
    pdf_path: Path
    message_id: str | None
    sent: bool


def _pdf_bytes(title: str, lines: list[str]) -> bytes:
    text = "\\n".join([title, *lines]).replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 48 760 Td ({text}) Tj ET".encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(pdf)
    pdf += b"xref\n0 6\n0000000000 65535 f \n"
    pdf += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    return pdf + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()


def deliver_report(request: PlayerReportRequest, output_dir: Path, client: InfraiClient) -> ReportResult:
    lines = [
        f"Player: {request.player_id}",
        f"Assets: {len(request.assets)}",
        f"Live events: {len(request.events)}",
        f"Moderation queue: {len(request.moderation_queue)}",
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"{request.player_id}-report.pdf"
    pdf_path.write_bytes(_pdf_bytes("Player activity report", lines))
    if not request.assets and not request.events and not request.moderation_queue:
        return ReportResult(pdf_path, None, False)
    html = "<h1>Player activity report</h1>" + "".join(f"<p>{line}</p>" for line in lines)
    data = client.send_email(
        {"to": request.recipient, "subject": f"Player report: {request.player_id}", "html": html},
        request_id=f"player-report-{request.player_id}",
    )
    return ReportResult(pdf_path, data.get("message_id"), True)


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key)
