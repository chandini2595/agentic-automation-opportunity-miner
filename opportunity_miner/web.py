"""Stdlib web UI: dashboard of ranked opportunities + expandable trace.

Usage:
    python3 -m opportunity_miner.web [--port 8000]
Then open http://127.0.0.1:8000
"""

import argparse
import html
from http.server import BaseHTTPRequestHandler, HTTPServer

from .pipeline import run_pipeline

GATE_BADGE = {
    "approved_for_pilot": "#137333",
    "human_approval_required": "#b06000",
    "blocked_keep_human": "#a50e0e",
}


def render_page() -> str:
    result = run_pipeline()
    rows = []
    for o in result.opportunities:
        color = GATE_BADGE.get(o.gate, "#444")
        rows.append(
            "<tr>"
            f"<td>{o.rank}</td><td><strong>{html.escape(o.label)}</strong><br>"
            f"<small>{html.escape(o.workflow)} · {html.escape(str(o.cluster.departments))}</small></td>"
            f"<td>{o.cluster.volume}</td><td>{o.cluster.avg_minutes:.1f}</td>"
            f"<td>{o.roi.hours_saved_per_month:.2f}</td><td>{o.roi.score:.1f}</td>"
            f"<td>{html.escape(o.approach)}<br><small>{html.escape(o.rationale)}</small></td>"
            f"<td><span style='color:{color};font-weight:600'>{html.escape(o.gate)}</span><br>"
            f"<small>{html.escape(' '.join(o.gate_reasons))}</small></td>"
            f"<td><small>{html.escape('; '.join(o.cluster.examples))}</small></td>"
            "</tr>"
        )
    trace = html.escape("\n".join(result.trace))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Agentic Automation Opportunity Miner</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem;color:#1a1a1a}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{border:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}}
th{{background:#f4f4f5}} small{{color:#555}}
pre{{background:#111;color:#eee;padding:1rem;overflow:auto;font-size:12px}}
</style></head><body>
<h1>Agentic Automation Opportunity Miner</h1>
<p>{len(result.classified)} mock tickets over {result.period_days} days, mined by six
deterministic agents (intake/classifier, pattern miner, ROI scorer, solution
architect, guardrail gate, evaluator). Mock-data demo -- see README.</p>
<table><thead><tr><th>#</th><th>Workflow</th><th>Tickets</th><th>Avg min</th>
<th>Hrs saved/mo</th><th>ROI score</th><th>Recommended approach</th>
<th>Guardrail gate</th><th>Examples</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>Agent trace</h2>
<details><summary>Show full trace ({len(result.trace)} lines)</summary>
<pre>{trace}</pre></details>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 - http.server API
        if self.path not in ("/", "/index.html"):
            self.send_response(404)
            self.end_headers()
            return
        body = render_page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep console quiet
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server = HTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Serving http://127.0.0.1:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
