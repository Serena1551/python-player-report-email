import os
from pathlib import Path

from report_service import LiveEvent, ModerationItem, PlayerAsset, PlayerReportRequest, client_from_environment, deliver_report


request = PlayerReportRequest(
    player_id=os.environ.get("PLAYER_ID", "player-42"),
    recipient=os.environ.get("REPORT_TO", "player@example.com"),
    assets=(PlayerAsset("asset-7", "Sky temple", "published"),),
    events=(LiveEvent("event-3", "Weekend arena", 1200),),
    moderation_queue=(ModerationItem("item-9", "player report", "high"),),
)
result = deliver_report(request, Path(os.environ.get("REPORT_DIR", "reports")), client_from_environment())
print(f"created {result.pdf_path}; email sent={result.sent}; message_id={result.message_id}")
