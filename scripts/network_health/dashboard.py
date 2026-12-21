"""Self-contained HTML report with no browser network requests."""
from html import escape

from .core import Sample, state
from .reports import number


def card(row):
    return f"""<article>
    <p class="eyebrow">{escape(row['node'])} → {escape(row['peer'])}</p>
    <h2 class="{row['latest']}">{row['latest'].title()} <small>latest probe</small></h2>
    <dl>
      <div><dt>Packet loss</dt><dd>{number(row['loss_pct'])}%</dd></div>
      <div><dt>Mean RTT</dt><dd>{number(row['mean_ms'])} ms</dd></div>
      <div><dt>P95 of means</dt><dd>{number(row['p95_ms'])} ms</dd></div>
      <div><dt>Replies</dt><dd>{row['received']} / {row['sent']}</dd></div>
    </dl>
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
article, section { margin-top: 20px; background: white; border: 1px solid #d6e0e9; border-radius: 16px; padding: 22px }
small, dt { font-size: .85rem; font-weight: 400; color: #526679 }
h2 { margin: 8px 0 }
dl { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; font-variant-numeric: tabular-nums }
dd { font-weight: 650; font-size: 1.2rem }
.healthy { color: #007357 } .degraded { color: #904600 } .down { color: #b91c34 }
"""


def html(data):
    cards = "".join(card(row) for row in data["links"])
    source = "DEMO · Synthetic data" if data["source"] == "demo" else "LAB · Recorded samples"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Network health | FRR lab</title><style>{STYLE}</style></head>
<body><main><header><p class="eyebrow">{source}</p>
<h1>Network health</h1><p>{len(data['samples'])} probes · RTT threshold {data['threshold_ms']} ms</p>
</header><div class="links">{cards}</div>
</main></body></html>"""
