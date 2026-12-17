from pathlib import Path

from src.report_service import PlayerReportRequest, ReportResult, deliver_report


class FakeClient:
    def send_email(self, payload, request_id):
        assert payload["to"] == "reader@example.com"
        assert payload["subject"] == "Player report: quiet-player"
        assert request_id == "player-report-quiet-player"
        return {"message_id": "msg-test"}


def test_empty_player_activity_creates_pdf_without_sending(tmp_path: Path):
    request = PlayerReportRequest("quiet-player", "reader@example.com", (), (), ())
    result = deliver_report(request, tmp_path, FakeClient())
    assert result == ReportResult(tmp_path / "quiet-player-report.pdf", None, False)
    assert result.pdf_path.read_bytes().startswith(b"%PDF-")
