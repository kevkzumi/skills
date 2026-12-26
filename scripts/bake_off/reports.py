"""Render both local reports from the published JSON, without participant calls."""
from html import escape
import json
from pathlib import Path
import re

from . import participants


def render(result):
    html = [Path(__file__).with_name("report.html").read_text(encoding="utf-8")]
    md = []

    def heading(text, level, tag=None):
        tag = tag or f"h{level}"
        html.append(f"<{tag}>{escape(text)}</{tag}>")
        safe = re.sub(r"([^\w .:,·→/-])", r"\\\1", text)
        md.append("#" * level + " " + escape(safe, quote=False))

    def paragraph(text, style=""):
        html.append(f'<p class="{style}">{escape(text)}</p>')
        # Every line is literal, even if the model included a fence or a link.
        md.append("\n".join("    " + line for line in escape(text, quote=False).splitlines()))

    def section(anchor, title):
        html.append(f'<section id="{anchor}">')
        heading(title, 2)

    winners = result["winners"]
    entries = result["entries"]
    heading("Bake-off", 1)
    paragraph(result["brief"]["objective"], "objective")
    section("entries", ("Joint winners" if len(winners) > 1 else "Winner") + " · " + ", ".join(winners))
    first = result["first_choices"]
    consensus = "Unanimous first choice" if max(first.values()) == len(entries) else "Split first choices"
    paragraph(consensus + ". Each judge awards Borda points equal to the number of entries minus rank. "
              "Self-votes count equally.", "note")
    html.append('<div class="grid">')
    for key in sorted(entries, key=result["points"].get, reverse=True):
        entry = entries[key]
        html.append('<article class="winner">' if key in winners else "<article>")
        heading(f'{key} · {entry["model"]}', 3)
        points = result["points"][key]
        paragraph(f'{points} point{"s" if points != 1 else ""} · {first[key]} first choice'
                  + ("s" if first[key] != 1 else ""), "score")
        # Only the orchestrator's local filenames can become links.
        source = entry["source"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+\.(md|html\.txt)", source):
            raise ValueError("Invalid source filename.")
        if "screenshot" in entry:
            png = entry["screenshot"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+\.png", png):
                raise ValueError("Invalid screenshot filename.")
            for warning in entry["feedback"]["warnings"]:
                paragraph(warning)
            html.append(f'<a href="{png}" target="_blank" rel="noopener">'
                        f'<img src="{png}" alt="Screenshot of {escape(key)}">Full size</a> · ')
            md.append(f"[Full size]({png})")
            label = "Download mockup source"
        else:
            label = "Download original proposal"
            for title, body in participants.proposal_sections(entry["proposal"], result["brief"]["sections"]):
                heading(title, 4)
                paragraph(body)
        html.append(f'<a download href="{source}">{label}</a>')
        md.append(f"[{label}]({source})")
        html.append("</article>")
    html.append("</div></section>")

    section("criteria", "Criterion votes")
    paragraph("Nominations are counted separately and do not change Borda points.", "note")
    html.append('<div class="grid">')
    for name, values in result["criteria"].items():
        html.append("<article>")
        heading(name, 3)
        vote = "Unanimous" if values["unanimous"] else "Split vote"
        lead = "Leader" if len(values["leaders"]) == 1 else "Shared lead"
        paragraph(f"{vote} · {lead} " + ", ".join(values["leaders"]), "score")
        paragraph(" · ".join(f"{key} received {count}" for key, count in values["counts"].items()))
        html.append("</article>")
    html.append("</div></section>")

    section("ballots", "Ballots")
    paragraph("Ranked best first. Each judge saw different local labels. Self ranks are observations.", "note")
    for vote in result["ballots"]:
        html.append("<details>")
        heading("Judge " + vote["judge"] + " · " + " → ".join(vote["ranking"]) +
                f' · Self rank {vote["self_rank"] or "N/A"}', 3, "summary")
        paragraph("Local labels · " + ", ".join(f"{k} = {v}" for k, v in vote["labels"].items()), "note")
        for name, item in vote["nominations"].items():
            heading(f'{name} nominee · {item["choice"]}', 4)
            paragraph(item["reason"])
        html.append('<div class="grid">')
        for rank, key in enumerate(vote["ranking"], 1):
            review = vote["reviews"][key]
            html.append("<article>")
            heading(f"Rank {rank} · {key}", 4)
            for name, critique in review["critique"].items():
                heading(name, 5)
                paragraph(critique)
            heading("Idea to borrow", 5)
            paragraph(review["borrow"])
            html.append("</article>")
        html.append("</div></details>")
    html.append("</section>")

    section("record", "Run record")
    if result["changes"]:
        heading("Participant changes and recovery", 3)
        for change in result["changes"]:
            action = change["action"]
            if action == "replace":
                role = "Judge" if change.get("stage") == "judge" else "Contestant"
                paragraph(f'{role} {change["slot"]} · {change["before"]} → {change["after"]}')
            elif action == "drop":
                paragraph(f'Dropped {change["slot"]} · {change["model"]}')
            elif action == "retry":
                paragraph(f'Retried {change["slot"]}')
            else:
                paragraph(f'Paused at {change["stage"]}')
    html.append("<details>")
    heading("Attempts and usage", 3, "summary")
    for i, attempt in enumerate(result["attempts"], 1):
        requested = f'{attempt["tool"]}:{attempt["requested_model"]}'
        heading(f'{i} · {attempt["stage"]} · {attempt["slot"]} · Requested {requested}', 4)
        seconds = attempt["seconds"]
        elapsed = "unknown" if seconds is None else f"{seconds} s"
        resolved = ", ".join(attempt["resolved_models"]) or "unknown"
        usage = attempt["usage"]
        usage = "unavailable" if usage in (None, {}, []) else json.dumps(usage, ensure_ascii=False)
        paragraph(f'Resolved {resolved} · Duration {elapsed} · {attempt.get("error", "Completed")}\nUsage {usage}')
        if attempt.get("model_usage"):
            paragraph("By model " + json.dumps(attempt["model_usage"], ensure_ascii=False))
    html.append("</details><details>")
    heading("Approved brief", 3, "summary")
    paragraph(json.dumps(result["brief"], ensure_ascii=False, indent=2))
    html.append("</details></section></main></body></html>")
    # JSON may contain unpaired surrogates that cannot be written to UTF-8 files.
    return tuple(text.encode("utf-8", "backslashreplace").decode("utf-8")
                 for text in ("\n".join(html), "\n\n".join(md) + "\n"))
