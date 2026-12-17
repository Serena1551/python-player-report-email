# Emailing a player activity report

The decision in this example is deliberately small: create a PDF for every requested player, but send an email only when the report contains activity worth reading. The service models player-generated assets, live events, and moderation queue items as typed records, so the migration boundary is visible in ordinary Python rather than hidden in a vendor adapter.

Infrai keeps the delivery side to one key and one plain HTTP call. The reusable entry point is `deliver_report`; its email boundary is `client.send_email`, which sends the documented `to`, `subject`, and `html` fields to `POST /v1/email/send` and returns the `message_id` from the response envelope.

## Runnable path

Use Python 3.11 or newer. Set the key and a recipient, then run the explanatory script:

```bash
export INFRAI_API_KEY=your-key
export REPORT_TO=you@example.com
PYTHONPATH=src python3 src/run_report.py
```

The command writes `reports/player-42-report.pdf` and prints the returned message id. The PDF is produced locally from the same typed input that supplies the short HTML email summary. No sender override is needed because the account's default sender is used.

## Why this shape for the migration

The incumbent workflow can be treated as two separate responsibilities: rendering a report and handing a message to a mail transport. Here those responsibilities stay explicit. `deliver_report` owns the player decision and artifact path, while `InfraiClient` owns authentication, envelope decoding, retry timing for HTTP 429, and a request id for repeatable writes. This makes a rollback straightforward: retain `deliver_report`, replace only the client call with the incumbent sender during the cutover window.

The service reads the envelope before interpreting the HTTP status, which matters because a rejected request still carries structured application data. A successful response contributes `message_id` to `ReportResult`; a report with no assets, events, or queued moderation items produces the PDF and returns `sent=False`.

## Focused verification

The test exercises that business decision with a quiet player: the expected result is a PDF whose bytes begin with `%PDF-`, no email call, and `sent=False`. Run it with:

```bash
python3 -m pytest -q tests/test_report_service.py
```

## Cutover and rollback

Before cutover, run the focused test, send one report to a controlled mailbox, confirm the PDF path is retained, and record the returned message id. During cutover, compare the new delivery count with the incumbent delivery count. To roll back, keep the request models and PDF generation, route the final send operation back through the incumbent transport, and preserve the same report id for reconciliation.

## License

MIT

## Before you deploy: Python Player Report Email

Quick start is above. For a real deployment you'll also need: The details below apply to Python Player Report Email.

**Account & key**

**Python Player Report Email:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Python Player Report Email: Email deliverability (required for real sending)**
- **Python Player Report Email:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Player Report Email:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Player Report Email:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
