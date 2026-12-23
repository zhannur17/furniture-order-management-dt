"""Build a read-only model report for nginx from the packaged evaluation."""
import json
from html import escape
from pathlib import Path


def render(metrics, equipment, cycle, screening):
    stage = metrics["stage_model"]
    rf = stage["rf_mae_minutes"]
    baseline = stage["group_mean_mae_minutes"]
    files = screening["production_timing"].values()
    screened = sum(f["events"] for f in files)
    chair_paths = [path for f in files for path in f["chair_posting_paths"]]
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
    available workers, machines and coating holds. The manager sees the P80 date of final packing across 200 runs.</p>
  </header>
  <section class="panel">
    <h2>Which data support the forecast?</h2>
    <p>One primary <a href="https://doi.org/10.5281/zenodo.18778397">furniture manufacturing workbook</a>
    supplies full per-unit times, equipment measurements and operator positions.
    The queue, product rules and work calendar turn those times into a packing date.
    Drying parameters come from <a href="https://pidswebs.pids.gov.ph/CDN/PUBLICATIONS/pidsrp0207.pdf#page=67">PIDS/FPRDI</a>
    and <a href="https://downloads.unido.org/ot/48/20/4820340/15001-20000_17525.pdf#page=211">UNIDO</a>.</p>
    <details><summary>Why other order records were excluded from training</summary>
      <p>We checked {screened:,} raw records across two
      <a href="https://www.kaggle.com/datasets/engamohammed/production-timing">production posting files</a>.
      {len(chair_paths)} chair lines passed the identifier and sequence checks. Quantities ranged from
      {min(r["source_quantity"] for r in chair_paths):g} to {max(r["source_quantity"] for r in chair_paths):g}.
      Posting dates do not establish the release and completion of an entire customer order.</p>
      <p>A <a href="https://doi.org/10.5281/zenodo.24267310">second manufacturer</a> reported three products on one planning horizon.
      The 100-unit product has no chair identifier. Training excludes those figures, quoted supplier lead times and synthetic orders.</p>
    </details>
  </section>
  <section class="panel">
    <h2>Full stage times in the research workshop</h2>
    <p>Each of seven stages has 33 recorded minutes-per-unit values from the baseline state of
    the same furniture study. The forest uses the operation name. The twin accounts for quantity,
    product parameters, the existing queue and concurrent work. The selected coating sets the drying rule.</p>
    <div class="metrics">
      <div class="metric">Random Forest MAE<strong>{cycle["test_mae_minutes"]:.3f} min</strong></div>
      <div class="metric">Stage mean MAE<strong>{cycle["mean_mae_minutes"]:.3f} min</strong></div>
      <div class="metric">Test observations<strong>{cycle["test_observations"]}</strong></div>
    </div>
    <p>Training used {cycle["training_observations"]} observations before the holdout check and {cycle["refit_observations"]} in the final fit.
    The sample indices do not identify orders. Neither forest demonstrated an advantage over its simple mean baseline.</p>
    <div class="table-wrap"><table><thead><tr><th>Stage</th><th>Observed mean (min)</th><th>RF (min)</th><th>Test MAE (min)</th></tr></thead>
    <tbody>{''.join(f'<tr><th>{escape(s.capitalize())}</th><td>{v["mean_minutes"]:.2f}</td><td>{v["prediction_minutes"]:.2f}</td><td>{v["test_mae_minutes"]:.3f}</td></tr>' for s,v in cycle["per_operation"].items())}</tbody></table></div>
    <p><a href="/#factory">Check saved dates against recorded packing</a></p>
  </section>
  <section class="panel">
    <h2>Machine times for wooden chairs</h2>
    <p>For eligible wooden chairs in the research workshop, a second Random Forest predicts
    cutting, assembly and painting time by assigned machine. The source is the same
    <a href="https://doi.org/10.5281/zenodo.18778397">Zenodo workbook</a>,
    sheet Simulation_Input_Data. It contains {equipment["observations"]} timings for
    {len(equipment["refit_device_minutes"])} devices across several products. Only the relative speed of each machine adjusts the full stage time.</p>
    <div class="metrics">
      <div class="metric">Random Forest MAE<strong>{equipment["test_mae_minutes"]:.3f} min</strong></div>
      <div class="metric">Machine mean MAE<strong>{equipment["mean_mae_minutes"]:.3f} min</strong></div>
      <div class="metric">Test observations<strong>{equipment["test_observations"]}</strong></div>
    </div>
    <p>We held out the last eight measurement columns for all devices before refitting.
    The forest and the machine average produced nearly equal errors. There are no completed order dates in this test.</p>
  </section>
  <section class="panel">
    <h2>Separate model for custom inventories</h2>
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
    equipment = json.loads(Path("equipment_metrics.json").read_text(encoding="utf-8"))
    cycle = json.loads(Path("unit_cycle_metrics.json").read_text(encoding="utf-8"))
    screening = json.loads(Path("source_audit.json").read_text(encoding="utf-8"))
    Path("index.html").write_text(render(data, equipment, cycle, screening), encoding="utf-8")
