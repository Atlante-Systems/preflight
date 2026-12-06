"""Turn check results into shareable reports.

Every format is built from the same versioned snapshot, so Markdown, text,
JSON, CSV, and HTML always contain the same findings and metadata.
"""

from __future__ import annotations

import csv
import html
import io
from typing import Any

from .formatting import SEVERITY_ROWS, clean_cell
from .i18n import get_language, severity_label, t
from .models import CheckResult
from .snapshot import build_snapshot, dump_snapshot


def clean_text(text: object) -> str:
    """Keep text safe for Markdown tables and single report lines."""
    return clean_cell(text)


def _display_time(value: object) -> str:
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + " UTC"
    return text.replace("T", " ", 1)


def _safe_url(value: object) -> str | None:
    text = str(value or "")
    if text.startswith(("https://", "http://")):
        return text
    return None


def _html_text(value: object) -> str:
    return html.escape(str(value)).replace("\n", "<br>")


def _total_findings(snapshot: dict[str, Any]) -> int:
    return sum(int(snapshot.get("summary", {}).get(severity, 0)) for severity in SEVERITY_ROWS)


def _overall_class(snapshot: dict[str, Any]) -> str:
    """Stable CSS class for the overall state, independent of translation."""
    if str(snapshot.get("overall")) in {"WARNING", "CRITICAL"}:
        return "needs-attention"
    return "looks-good"


def render_markdown(results: list[CheckResult], *, redact: bool = False) -> str:
    """Render a Markdown report suitable for a ticket, chat, or Git repo."""
    return _render_markdown_snapshot(build_snapshot(results, redact=redact))


def _render_markdown_snapshot(snapshot: dict[str, Any]) -> str:
    generator = snapshot["generator"]
    link = f"[Preflight {generator['version']}]({generator['url']})"
    lines = [
        f"# {t('report.title')}",
        "",
        t("report.generated_by_md", link=link, maintainer=generator["maintainer"]),
        "",
        f"- **{t('report.host')}:** {clean_text(snapshot['host'])}",
        f"- **{t('report.platform')}:** {clean_text(snapshot['platform'])}",
        f"- **{t('report.generated')}:** {_display_time(snapshot['generated_at'])}",
        f"- **{t('report.overall')}:** {snapshot['overall_text']}",
        "",
        f"## {t('report.summary')}",
        "",
        f"| {t('report.severity')} | {t('report.count')} |",
        "|---|---:|",
    ]
    for severity in SEVERITY_ROWS:
        lines.append(f"| {severity_label(severity)} | {snapshot['summary'].get(severity, 0)} |")

    lines.extend(["", f"## {t('report.checks')}", ""])
    for check in snapshot["checks"]:
        lines.append(
            f"### {clean_text(check['title'])} - {severity_label(check['severity'])}"
        )
        lines.append("")
        if check.get("error"):
            lines.append(f"- **{t('report.check_failed', error=clean_text(check['error']))}**")
            lines.append("")
            continue
        if not check["findings"]:
            lines.append(f"- {t('report.no_findings')}")
            lines.append("")
            continue
        for finding in check["findings"]:
            lines.append(
                f"- **{severity_label(finding['severity'])} - "
                f"{clean_text(finding['title'])}**"
            )
            lines.append(f"  - {t('report.detail')}: {clean_text(finding['detail'])}")
            if finding.get("fix"):
                lines.append(f"  - {t('report.fix')}: {clean_text(finding['fix'])}")
            if finding.get("fix_url"):
                lines.append(f"  - {t('report.guide')}: <{clean_text(finding['fix_url'])}>")
        lines.append("")

    guides = sorted(
        {
            finding["fix_url"]
            for check in snapshot["checks"]
            for finding in check["findings"]
            if finding.get("fix_url")
        }
    )
    if guides:
        lines.extend([f"## {t('report.guides')}", ""])
        lines.extend(f"- <{clean_text(url)}>" for url in guides)
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            t("report.read_only", url=generator["url"]),
            "",
        ]
    )
    return "\n".join(lines)


def render_text(results: list[CheckResult], *, redact: bool = False) -> str:
    """Render a plain-text report for terminals and email."""
    return _render_text_snapshot(build_snapshot(results, redact=redact))


def _render_text_snapshot(snapshot: dict[str, Any]) -> str:
    generator = snapshot["generator"]
    lines = [
        t("report.title").upper(),
        t(
            "report.generated_by_text",
            version=generator["version"],
            maintainer=generator["maintainer"],
        ),
        f"{t('report.host')}:     {snapshot['host']}",
        f"{t('report.platform')}: {snapshot['platform']}",
        f"{t('report.time')}:     {_display_time(snapshot['generated_at'])}",
        f"{t('report.overall')}:  {snapshot['overall_text']}",
        "",
        t("report.summary").upper(),
    ]
    for severity in SEVERITY_ROWS:
        label = severity_label(severity)
        lines.append(f"  {label:<8} {snapshot['summary'].get(severity, 0)}")

    lines.extend(["", t("report.checks").upper()])
    for check in snapshot["checks"]:
        lines.append("")
        lines.append(f"[{severity_label(check['severity'])}] {check['title']}")
        if check.get("error"):
            lines.append(f"  {t('report.check_failed', error=check['error'])}")
        elif not check["findings"]:
            lines.append(f"  {t('report.no_findings')}")
        else:
            for finding in check["findings"]:
                lines.append(
                    f"  {severity_label(finding['severity'])}: {finding['title']}"
                )
                lines.append(f"    {t('report.detail')}: {finding['detail']}")
                if finding.get("fix"):
                    lines.append(f"    {t('report.fix')}: {finding['fix']}")
                if finding.get("fix_url"):
                    lines.append(f"    {t('report.guide')}: {finding['fix_url']}")

    lines.extend(["", t("report.read_only", url=generator["url"]), ""])
    return "\n".join(lines)


def render_json(results: list[CheckResult], *, redact: bool = False) -> str:
    """Export the versioned JSON snapshot used by diff and fleet mode."""
    return dump_snapshot(build_snapshot(results, redact=redact))


def _csv_cell(value: object) -> str:
    """Stop spreadsheet software from treating report data as a formula."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _csv_row(writer: Any, values: list[object]) -> None:
    writer.writerow([_csv_cell(value) for value in values])


def render_csv(results: list[CheckResult], *, redact: bool = False) -> str:
    """Export one row per finding for spreadsheets and scripts."""
    snapshot = build_snapshot(results, redact=redact)
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    _csv_row(
        writer,
        [
            t("csv.check_id"),
            t("csv.check_title"),
            t("csv.check_severity"),
            t("csv.finding_severity"),
            t("csv.finding_title"),
            t("csv.finding_detail"),
            t("csv.fix"),
            t("csv.fix_url"),
            t("csv.error"),
        ],
    )
    for check in snapshot["checks"]:
        base = [check["id"], check["title"], check["severity"]]
        if check.get("error"):
            _csv_row(writer, base + ["", "", "", "", "", check["error"]])
        elif not check["findings"]:
            _csv_row(writer, base + ["", "", "", "", "", ""])
        else:
            for finding in check["findings"]:
                _csv_row(
                    writer,
                    base
                    + [
                        finding["severity"],
                        finding["title"],
                        finding["detail"],
                        finding.get("fix") or "",
                        finding.get("fix_url") or "",
                        "",
                    ],
                )
    return output.getvalue()


def render_html(results: list[CheckResult], *, redact: bool = False) -> str:
    """Render a self-contained, print-friendly HTML report."""
    return _render_html_snapshot(build_snapshot(results, redact=redact))


def _render_html_snapshot(snapshot: dict[str, Any]) -> str:
    generator = snapshot["generator"]
    total = _total_findings(snapshot)
    summary_cards = "\n".join(
        f"<div class=\"card card-{severity.lower()}\"><span>{severity_label(severity)}</span>"
        f"<strong>{snapshot['summary'].get(severity, 0)}</strong></div>"
        for severity in SEVERITY_ROWS
    )

    check_blocks: list[str] = []
    for check in snapshot["checks"]:
        severity = str(check["severity"]).lower()
        block = [
            f"<article class=\"check check-{severity}\">",
            f"<h2><span class=\"badge badge-{severity}\">"
            f"{html.escape(severity_label(check['severity']))}</span>"
            f"{html.escape(str(check['title']))}</h2>",
        ]
        if check.get("error"):
            block.append(
                f"<p class=\"error\">{html.escape(t('report.check_failed', error=''))}"
                f"{_html_text(check['error'])}</p>"
            )
        elif not check["findings"]:
            block.append(f"<p class=\"muted\">{t('report.no_findings')}</p>")
        else:
            block.append("<ul class=\"findings\">")
            for finding in check["findings"]:
                finding_severity = str(finding["severity"]).lower()
                block.append(f"<li class=\"finding finding-{finding_severity}\">")
                block.append(
                    f"<h3><span class=\"badge badge-{finding_severity}\">"
                    f"{html.escape(severity_label(finding['severity']))}</span>"
                    f"{html.escape(str(finding['title']))}</h3>"
                )
                block.append(f"<p>{_html_text(finding['detail'])}</p>")
                if finding.get("fix"):
                    block.append(
                        f"<p><strong>{t('report.fix')}:</strong> "
                        f"{_html_text(finding['fix'])}</p>"
                    )
                url = _safe_url(finding.get("fix_url"))
                if url:
                    block.append(
                        f"<p><a href=\"{html.escape(url, quote=True)}\">"
                        f"{t('report.html.read_guide')}</a></p>"
                    )
                block.append("</li>")
            block.append("</ul>")
        block.append("</article>")
        check_blocks.append("\n".join(block))

    return f"""<!doctype html>
<html lang="{html.escape(get_language())}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="Preflight {html.escape(str(generator['version']))}">
<title>{html.escape(t('report.html.page_title', host=str(snapshot['host'])))}</title>
<style>
:root {{
  color-scheme: light;
  --text: #1f2328;
  --muted: #656d76;
  --border: #d0d7de;
  --panel: #ffffff;
  --page: #f6f8fa;
  --ok: #1a7f37;
  --info: #0969da;
  --warning: #9a6700;
  --critical: #cf222e;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  background: var(--page);
  color: var(--text);
  font: 16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif;
}}
main {{ max-width: 980px; margin: 0 auto; padding: 32px 20px 56px; }}
.report-header, .panel, .check {{
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 12px;
  box-shadow: 0 1px 2px rgb(31 35 40 / 6%);
}}
.report-header {{ padding: 26px 28px; margin-bottom: 20px; }}
.eyebrow {{ margin: 0 0 6px; color: var(--muted); font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
h1 {{ margin: 0 0 8px; font-size: 32px; line-height: 1.15; }}
.meta {{ margin: 0; color: var(--muted); }}
.overall {{ display: inline-block; margin-top: 18px; padding: 6px 12px; border-radius: 999px; font-weight: 700; }}
.overall.looks-good {{ background: #dafbe1; color: var(--ok); }}
.overall.needs-attention {{ background: #ffebe9; color: var(--critical); }}
h2 {{ margin: 0 0 16px; font-size: 20px; }}
h3 {{ margin: 0 0 8px; font-size: 16px; }}
.summary {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 20px 0; }}
.card {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px; border: 1px solid var(--border); border-radius: 12px; background: var(--panel); }}
.card span {{ color: var(--muted); font-size: 13px; font-weight: 700; letter-spacing: .06em; }}
.card strong {{ font-size: 28px; line-height: 1; }}
.card-critical {{ border-top: 4px solid var(--critical); }}
.card-warning {{ border-top: 4px solid var(--warning); }}
.card-info {{ border-top: 4px solid var(--info); }}
.card-ok {{ border-top: 4px solid var(--ok); }}
.check {{ margin: 16px 0; padding: 22px 24px; }}
.check-critical {{ border-left: 5px solid var(--critical); }}
.check-warning {{ border-left: 5px solid var(--warning); }}
.check-info {{ border-left: 5px solid var(--info); }}
.check-ok {{ border-left: 5px solid var(--ok); }}
.badge {{ display: inline-block; margin-right: 10px; padding: 2px 8px; border-radius: 999px; color: #fff; font-size: 11px; font-weight: 800; letter-spacing: .04em; vertical-align: 2px; }}
.badge-critical {{ background: var(--critical); }}
.badge-warning {{ background: var(--warning); }}
.badge-info {{ background: var(--info); }}
.badge-ok {{ background: var(--ok); }}
.findings {{ margin: 0; padding: 0; list-style: none; }}
.finding {{ margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border); }}
.finding:first-child {{ margin-top: 0; padding-top: 0; border-top: 0; }}
.finding p {{ margin: 8px 0 0; }}
a {{ color: var(--info); }}
.muted {{ color: var(--muted); }}
.error {{ color: var(--critical); font-weight: 600; }}
footer {{ margin-top: 28px; color: var(--muted); font-size: 14px; text-align: center; }}
@media (max-width: 680px) {{
  main {{ padding: 18px 12px 40px; }}
  .report-header, .check {{ padding: 18px; }}
  .summary {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  h1 {{ font-size: 26px; }}
}}
@media print {{
  @page {{ margin: 16mm; }}
  body {{ background: #fff; }}
  main {{ max-width: none; padding: 0; }}
  .report-header, .panel, .check {{ box-shadow: none; }}
  .check, .finding {{ break-inside: avoid; }}
  a {{ color: inherit; text-decoration: none; }}
}}
</style>
</head>
<body>
<main>
<header class="report-header">
<p class="eyebrow">Preflight {html.escape(str(generator['version']))}</p>
<h1>{t('report.html.title')}</h1>
<p class="meta">{html.escape(str(snapshot['host']))} &middot; {html.escape(str(snapshot['platform']))} &middot; {_display_time(snapshot['generated_at'])}</p>
<div class="overall {_overall_class(snapshot)}">{html.escape(str(snapshot['overall_text']))}</div>
<p class="meta" style="margin-top:12px">{t('report.html.findings_count', total=total, checks=len(snapshot['checks']))}</p>
</header>
<section class="summary" aria-label="{html.escape(t('report.html.severity_summary'))}">
{summary_cards}
</section>
<section aria-label="{html.escape(t('report.html.checks'))}">
{chr(10).join(check_blocks)}
</section>
<footer>
{t('report.html.read_only')}<br>
<a href="{html.escape(str(generator['url']), quote=True)}">{html.escape(str(generator['url']))}</a>
</footer>
</main>
</body>
</html>
"""
