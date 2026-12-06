"""Render the authored submission report to a four-page PDF."""

import json
from importlib import import_module
from pathlib import Path
from textwrap import wrap

BASE = Path(__file__).resolve().parents[1] / "docs"


def architecture(figure) -> None:
    axis = figure.add_axes((0.08, 0.11, 0.84, 0.32))
    axis.set_xlim(0, 12)
    axis.set_ylim(0, 4)
    axis.axis("off")
    rows = [
        (3.15, ["Student browser", "M1 Gateway", "M2 Postgres / Redis"]),
        (1.95, ["M3 Workflow worker", "M7–M10 Agents / model", "M11 Verdict   M12 Critic"]),
        (0.75, ["M4–M6 Public evidence", "M13 Trace and replay", "M14 Actions / Jenkins"]),
    ]
    for y, labels in rows:
        for x, label in zip((2, 6, 10), labels, strict=True):
            axis.text(x, y, label, color="#153c33", fontsize=9, ha="center", va="center",
                      bbox={"boxstyle": "round,pad=0.5", "fc": "#e8f2ed", "ec": "#7c9d91"})
    for y in (3.15, 1.95):
        for start, stop in ((3.4, 4.6), (7.45, 8.55)):
            axis.annotate("", (stop, y), (start, y), arrowprops={"arrowstyle": "->", "color": "#497666"})
    axis.annotate("", (2.9, 2.36), (5.6, 2.81), arrowprops={"arrowstyle": "->", "color": "#497666"})
    axis.annotate("", (2, 1.13), (2, 1.58), arrowprops={"arrowstyle": "->", "color": "#497666"})
    axis.annotate("", (6, 1.13), (6, 1.58), arrowprops={"arrowstyle": "->", "color": "#497666"})


def main() -> None:
    import_module("matplotlib").use("pdf")
    plt = import_module("matplotlib.pyplot")
    pdf_pages = import_module("matplotlib.backends.backend_pdf").PdfPages
    plt.rcParams["pdf.fonttype"] = 42
    pages = (BASE / "report.md").read_text(encoding="utf-8").split("<!-- page -->")
    output = BASE / "VerdictAI_Report.pdf"
    with pdf_pages(output, metadata={"Title": "VerdictAI — CS4032 report draft and evidence"}) as document:
        for number, page in enumerate(pages, start=1):
            figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
            position = 0.91
            for section in page.strip().split("\n\n"):
                section = section.strip()
                if section == "<!-- architecture -->":
                    architecture(figure)
                    continue
                if section.startswith("# "):
                    figure.text(0.085, position, section[2:], color="#12382e", fontsize=27,
                                fontweight="bold", va="top")
                    position -= 0.075
                elif section.startswith("## "):
                    figure.text(0.085, position, section[3:], color="#245c4d", fontsize=13,
                                fontweight="bold", va="top")
                    position -= 0.036
                else:
                    lines = wrap(" ".join(section.split()), width=89)
                    figure.text(0.085, position, "\n".join(lines), color="#20302b", fontsize=11,
                                va="top", linespacing=1.45)
                    position -= len(lines) * 0.020 + 0.025
            if position < 0.085:
                raise ValueError(f"Report content overflow on page {number}")
            figure.text(0.085, 0.057, "VERDICTAI  /  CS4032", fontsize=9, color="#497666")
            figure.text(0.915, 0.057, f"{number:02d} / {len(pages):02d}", ha="right", fontsize=9, color="#497666")
            document.savefig(figure)
            plt.close(figure)

        evidence_path = BASE / "evidence" / "ui-local-20261205.json"
        if evidence_path.exists():
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            for item in evidence["screenshots"]:
                image_path = (evidence_path.parent / item["file"]).resolve()
                figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
                figure.text(0.085, 0.95, "VERDICTAI  /  DEPLOYED UI EVIDENCE", color="#12382e",
                            fontsize=13, fontweight="bold", va="top")
                axis = figure.add_axes((0.10, 0.20, 0.80, 0.70))
                axis.imshow(plt.imread(image_path))
                axis.axis("off")
                caption = f"SHA {evidence['deployed_sha']} · {item['caption']}"
                figure.text(0.085, 0.15, "\n".join(wrap(caption, width=112)), color="#20302b",
                            fontsize=8.5, va="top", linespacing=1.3)
                figure.text(0.085, 0.055, "Screenshot appendix — excluded from the report body page count.",
                            fontsize=8, color="#497666")
                document.savefig(figure)
                plt.close(figure)


if __name__ == "__main__":
    main()
