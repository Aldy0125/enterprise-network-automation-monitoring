"""Self-contained HTML report with no browser network requests."""
from html import escape

from .core import Sample, state
from .reports import number


def latency(samples, scale):
    bars = []
    width = 300 / len(samples)
    for index, sample in enumerate(samples):
        height = 0 if sample.avg_ms is None else max(1, 80 * sample.avg_ms / scale)
        label = f"Probe {index + 1}: {number(sample.avg_ms)} ms"
        bars.append(f'<rect x="{index * width:.2f}" y="{86-height:.2f}" width="{width*.8:.2f}" '
                    f'height="{height:.2f}" fill="#126c82"><title>{label}</title></rect>')
    return (f'<p>Mean RTT · 0–{number(scale)} ms</p>'
            '<svg viewBox="0 0 300 90" role="img" aria-label="Average RTT in sample order">'
            + "".join(bars) + "</svg>")


def strip(samples, threshold):
    cells = []
    for i, sample in enumerate(samples, 1):
        status = state(sample, threshold)
        title = f"Probe {i}: {status}, {number(sample.loss)}% loss"
        cells.append(f'<span class="{status}" title="{title}"></span>')
    return '<div class="strip" aria-hidden="true">' + "".join(cells) + '</div>'


def card(row, samples, scale, threshold):
    return f"""<article>
    <p class="eyebrow">{escape(row['node'])} → {escape(row['peer'])}</p>
    <h2 class="{row['latest']}">{row['latest'].title()} <small>latest probe</small></h2>
    <dl>
      <div><dt>Packet loss</dt><dd>{number(row['loss_pct'])}%</dd></div>
      <div><dt>Mean RTT</dt><dd>{number(row['mean_ms'])} ms</dd></div>
      <div><dt>P95 of means</dt><dd>{number(row['p95_ms'])} ms</dd></div>
      <div><dt>Replies</dt><dd>{row['received']} / {row['sent']}</dd></div>
    </dl>
    {latency(samples, scale)}
    {strip(samples, threshold)}
    <small>{row['down_probes']} lost probes · Longest outage {row['longest_down']} probes</small>
    </article>"""


STYLE = """
* { box-sizing: border-box }
body { margin: 0; background: #f2f5f8; color: #14283d; font: 16px/1.5 system-ui, sans-serif }
main { margin: auto; max-width: 1120px; padding: 4vw }
header { background: #10273d; color: white; padding: 28px; border-radius: 18px }
h1, h2, p, dd { margin: 0 }
h1 { font-size: clamp(1.8rem, 4vw, 3rem); letter-spacing: -.04em }
.eyebrow { font: 600 .85rem/1.6 monospace; letter-spacing: .025em; overflow-wrap: anywhere }
header .eyebrow { color: #77e3c5 }
.links { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 365px),1fr)); gap: 18px }
.strip { display: flex; gap: 1px; margin: 8px 0 }
.strip span { flex: 1; height: 10px; background: currentColor }
.scroll { overflow-x: auto }
table { width: 100%; text-align: left; border-collapse: collapse; font-variant-numeric: tabular-nums }
th, td { padding: 10px; white-space: nowrap; border-bottom: 1px solid #dee7ee }
summary { cursor: pointer; font-weight: bold }
footer { margin-top: 20px; color: #4b5c6a; font-size: .9rem }
@media print {
    body { background: white }
    main { padding: 0 }
    header, header .eyebrow { color: #14283d; background: none; padding: 0 }
    article, tr { break-inside: avoid }
    .strip span { print-color-adjust: exact }
}
svg { display: block; width: 100% }
article, section { margin-top: 20px; background: white; border: 1px solid #d6e0e9; border-radius: 16px; padding: 22px }
small, dt { font-size: .85rem; font-weight: 400; color: #526679 }
h2 { margin: 8px 0 }
dl { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; font-variant-numeric: tabular-nums }
dd { font-weight: 650; font-size: 1.2rem }
.healthy { color: #007357 } .degraded { color: #904600 } .down { color: #b91c34 }
"""


def events(data):
    items = "".join(f"<li>#{e['sample']} · {escape(e['node'])} · {e['before']} → {e['after']}</li>"
                    for e in data["events"])
    return "<section><h2>State changes</h2><ul>" + (items or "<li>No state changes</li>") + "</ul></section>"


def table(samples, threshold):
    rows = "".join(
        f"<tr><td>{i}</td><td>{escape(s.node)}</td><td>{s.received}/{s.sent}</td>"
        f"<td>{number(s.loss)}</td><td>{number(s.avg_ms)}</td><td>{state(s, threshold)}</td></tr>"
        for i, s in enumerate(samples, 1)
    )
    return """<section><details><summary>All samples</summary><div class="scroll">
<table><caption>Readings in collection order</caption><thead><tr>
<th scope="col">#</th><th scope="col">Router</th><th scope="col">Replies</th>
<th scope="col">Loss (%)</th><th scope="col">RTT (ms)</th><th scope="col">State</th>
</tr></thead><tbody>""" + rows + "</tbody></table></div></details></section>"


def html(data):
    samples = [Sample(**s) for s in data["samples"]]
    scale = max(1, max(s.avg_ms or 0 for s in samples))
    cards = "".join(card(row, [s for s in samples if s.node == row["node"]], scale, data["threshold_ms"])
                    for row in data["links"])
    source = "DEMO · Synthetic data" if data["source"] == "demo" else "LAB · Recorded samples"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Network health | FRR lab</title><style>{STYLE}</style></head>
<body><main><header><p class="eyebrow">{source}</p>
<h1>Network health</h1><p>{len(data['samples'])} probes · RTT threshold {data['threshold_ms']} ms</p>
</header><div class="links">{cards}</div>
<p>Probe order, oldest first · <b class="healthy">Healthy</b> /
<b class="degraded">Degraded</b> / <b class="down">Down</b> / Unknown</p>
{events(data)}
{table(samples, data['threshold_ms'])}
<footer>Loss uses all packets. Mean RTT uses replies with timing. P95 uses probe averages.
Missing RTT is shown as n/a. This report is a snapshot.</footer>
</main></body></html>"""
