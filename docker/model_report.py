"""Build a read-only model report for nginx from the packaged evaluation."""
import json
from html import escape
from pathlib import Path


def render(metrics):
    stage = metrics["stage_model"]
    rf = stage["rf_mae_minutes"]
    baseline = stage["group_mean_mae_minutes"]
    rows = []
    for name, values in stage["per_operation"].items():
        rows.append(
            f'<tr><th scope="row">{escape(name.capitalize())}</th>'
            f'<td>{int(values["test_n"])}</td>'
            f'<td>{values["rf_mae_minutes"]:.3f}</td>'
            f'<td>{values["group_mean_mae_minutes"]:.3f}</td></tr>'
        )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Model research · Sylva Twin</title>
  <link rel="stylesheet" href="/style.css">
  <style>
    main.screen {{ max-width: 960px; margin: auto }}
    header, section {{ display: grid; gap: 16px }}
    td, th {{ text-align: right; font-variant-numeric: tabular-nums }}
    th:first-child {{ text-align: left }}
    tbody th {{ font-size: inherit; color: var(--fg) }}
  </style>
</head>
<body>
<main class="screen">
  <header>
    <a href="/#new">← Sylva Twin</a>
    <h1>Model research</h1>
    <p>Random Forest estimates operation times. SimPy schedules the work around the queue,
    available workers, machines and coating holds. The last packing operation sets the order date.</p>
  </header>
  <section class="panel">
    <h2>How close were the operation estimates?</h2>
    <p class="muted">Mean absolute error on held-out measurements, in minutes. Lower is better.</p>
    <div class="metrics">
      <div class="metric">Random Forest<strong>{rf:.3f} min</strong></div>
      <div class="metric">Group mean baseline<strong>{baseline:.3f} min</strong></div>
      <div class="metric">Test observations<strong>{int(stage["test_observations"])}</strong></div>
    </div>
    <div class="table-wrap">
      <table aria-label="Operation errors in minutes">
        <thead><tr><th>Operation</th><th>Test count</th><th>Random Forest</th><th>Group mean</th></tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
    <p class="muted">The evaluation used {int(stage["training_observations"])} training observations.
    The final model used all {int(stage["expanded_observations"])} observations from
    {int(stage["source_paired_rows"])} paired measurements in the
    <a href="https://zenodo.org/records/18778397">woodworking study on Zenodo</a>.</p>
  </section>
  <section class="panel">
    <h2>What can a manager promise?</h2>
    <p>These errors measure individual operations. The reference workshop combines published
    sources. The accuracy of its completion dates still needs testing on real customer orders.
    Check the coating requirements, materials and holding space before confirming a date.</p>
    <div class="actions"><a class="primary" href="/#orders">Review orders</a>
    <a class="secondary" href="/#factory">Factory status</a></div>
  </section>
</main>
</body>
</html>
"""


if __name__ == "__main__":
    data = json.loads(Path("metrics.json").read_text(encoding="utf-8"))
    Path("index.html").write_text(render(data), encoding="utf-8")
