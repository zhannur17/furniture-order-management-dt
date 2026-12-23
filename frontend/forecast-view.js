import { escapeHtml } from './shared.js?v=english1';
import { capacityDate, isReferenceCapacity, shiftAssumptions } from './capacity-view.js?v=cycle4';

const stageNames = {
  cutting: 'Cutting', assembly: 'Assembly', puttying: 'Puttying', sanding: 'Sanding',
  painting: 'Painting', drying: 'Drying', packing: 'Packing',
};
const phases = { post_cure: 'Hold before packing', tunnel: 'Chair tunnel', ambient: 'Ambient drying' };
const dateTime = new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Almaty',
});
const time = value => dateTime.format(new Date(value));
const decimal = value => Number.isFinite(value) ? value.toFixed(2) : '—';

function dryingConditions(order, reference) {
  const {timeline = []} = order.estimate;
  const summary = order.estimate.production_summary || {};
  const info = order.estimate.model_info || {};
  const configuration = info.resource_configuration || {};
  const usesTunnel = timeline.some(event => event.phase === 'tunnel');
  const descriptions = [];
  order.items.forEach((item, index) => {
    if (!['painted', 'veneer'].includes(item.finish)) return;
    const chair = usesTunnel && item.product_type === 'chair' && item.material === 'solid_wood' && item.finish === 'painted';
    const specified = item.coating_min_drying_hours ?? info.coating_minimum_hours?.[item.finish];
    const floor = Math.max(specified || 0, chair ? configuration.packing_min_hours : 0);
    const itemLabel = order.items.length > 1 ? `Item ${index + 1} · ` : '';
    const mode = chair ? 'after the chair tunnel' : reference ? 'of ambient drying' : 'on a drying rack';
    if (floor > 0) {
      descriptions.push(`${itemLabel}${item.quantity} × ${escapeHtml(item.product_type.replaceAll('_', ' '))} · minimum ${floor} h ${mode} per unit`);
    }
  });
  if (!descriptions.length) return timeline.some(row => row.station === 'drying')
    ? '' : '<p>All items bypass coating and drying.</p>';
  const peak = summary.required_peak_holding_units ?? summary.required_peak_holding_chairs;
  return `<p>${descriptions.join('<br>')}</p>
    ${reference && peak > 0 ? `<p>Peak holding space for this schedule and its queue is <strong>${Number(peak)} units</strong>. Verify available space before committing.</p>` : ''}
    ${!reference ? `<p>Configured drying capacity · ${Number(info.station_capacities?.drying)} items at once.</p>` : ''}`;
}

function simulationDetails(estimate) {
  if (!estimate.p80) return '';
  const sim = estimate.simulation;
  const range = sim.p80_interval_days;
  const byP80 = Object.entries(sim.completion_counts || {}).reduce(
    (sum, [day, count]) => day <= estimate.p80 ? sum + count : sum, 0);
  return `<p>Across ${Number(sim.runs)} runs, ${Number(sim.disruption_runs)} included downtime. The model produced ${Number(sim.distinct_completions)} distinct completion times across ${Number(sim.distinct_dates)} calendar ${sim.distinct_dates === 1 ? 'day' : 'days'}. Calculation time was ${decimal(sim.duration_seconds)} s.</p>
    <p>Simulated completion dates · P05 ${capacityDate(estimate.earliest)} · P50 ${capacityDate(estimate.most_likely)} · P95 ${capacityDate(estimate.latest)}</p>
    ${byP80 ? `<p>${byP80} of ${Number(sim.runs)} runs finished by the P80 date. Several runs can finish on the same day.</p>` : ''}
    ${range?.length === 2 ? `<p>95% sampling interval for P80 · ${capacityDate(range[0])}${range[0] === range[1] ? ' (both bounds on the same date)' : ' to ' + capacityDate(range[1])}. This measures variation from the finite number of runs. Actual delivery accuracy requires factory records.</p>` : ''}
    <p>The route below comes from one run finishing on the P80 date. Any recorded repair time is part of the station’s occupied time.</p>`;
}

function machineEvidence(info) {
  const model = info.equipment_model;
  if (!model) return '';
  const affected = model.item_indices.map(index => index + 1).join(', ');
  const scope = affected ? `For order line(s) ${affected}` : 'For chairs in the queue only';
  const rows = Object.entries(model.stage_means_minutes).map(([stage, minutes]) =>
    `<tr><td>${escapeHtml(stageNames[stage] || stage)}</td><td>${decimal(minutes)}</td></tr>`).join('');
  return `<h4>Wooden chair operations</h4>
    <p>${scope}, ${info.forecast_version === 'chair-cycle-v4' ? 'the equipment model adjusts the full cutting, assembly and painting times by the relative speed of the assigned device.' : 'the archived model used a machine visit as the duration of cutting, assembly and painting.'} The source covers several products without identifying the item in each measurement.</p>
    <p>Both models use the same <a href="https://doi.org/10.5281/zenodo.18778397" target="_blank" rel="noopener noreferrer">furniture study</a>. The equipment model uses ${Number(model.fitted_observations)} timings across ${Object.keys(model.device_minutes).length} machines. On ${Number(model.test_observations)} held-out timings, mean absolute error was ${model.validation_mae_minutes.toFixed(3)} min versus ${model.baseline_mae_minutes.toFixed(3)} min for the machine average. These errors describe operations only.</p>
    <div class="table-wrap"><table>
      <thead><tr><th>Operation</th><th>Average across machines, min per job before adjustments</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>`;
}

export function forecastExplanation(order) {
  const estimate = order.estimate;
  if (estimate.assessment === 'insufficient_data' || estimate.method !== 'ml_simpy_hybrid') return '';
  const info = estimate.model_info || {};
  const reference = isReferenceCapacity(info.resource_configuration);
  const summary = estimate.production_summary || {};
  const timeline = estimate.timeline || [];
  const profiles = info.technology_profiles || [];
  const cycle = info.forecast_version === 'chair-cycle-v4';
  const archived = reference && !cycle;
  const busyHours = {};
  for (const event of timeline) {
    if (event.passive || event.records_batch_work === false) continue;
    busyHours[event.station] = (busyHours[event.station] || 0) + event.hours;
  }
  const busiest = Object.keys(busyHours).sort((a, b) => busyHours[b] - busyHours[a])[0];
  const editable = ['draft', 'estimated', 'confirmed'].includes(order.status);
  const rows = timeline.slice(0, 140).map(row => `<tr>
    <td>${row.item_index + 1} / ${row.unit}</td>
    <td>${escapeHtml(phases[row.phase] || stageNames[row.station] || row.station)}
      ${row.repair_hours > 0 ? `<br><small>Includes ${decimal(row.repair_hours * 60)} min downtime</small>` : ''}
    </td>
    <td>${time(row.start)}</td><td>${time(row.finish)}</td>
  </tr>`);
  return `<div class="forecast-conditions">
      ${archived ? `<p role="status"><strong>Previous forecast.</strong> This saved estimate uses the earlier workload and calendar assumptions.${editable ? ' Recalculate P80 for the updated model.' : ''}</p>` : ''}
      <p><strong>${Number(summary.units)} ${summary.units === 1 ? 'unit' : 'units'}</strong> · ${Number(info.backlog_orders) || 0} open ${info.backlog_orders === 1 ? 'order' : 'orders'} ahead · Mon–Fri, 09:00–17:00 Almaty</p>
      ${estimate.simulation?.precision_target_met === false ? `<p role="status" class="precision-review"><strong>Review before confirming.</strong> The 95% sampling interval for P80 spans ${decimal(estimate.simulation.p80_interval_hours)} hours across 200 runs. The target is 12 hours or less. Check shift closures and the queue.</p>` : ''}
      ${cycle && summary.units > 6 ? '<p role="status"><strong>Large order.</strong> The paired study covers 1–6 chairs per order. Confirm actual material, shift and holding capacity for this lot. <a href="/defense/chair-replay.html" target="_blank" rel="noopener">Review the separate 100-chair check</a>.</p>' : ''}
      ${cycle && estimate.p80 > info.work_calendar?.coverage_end ? '<p role="status"><strong>Calendar review needed.</strong> This order extends beyond the published holiday schedule. Only weekends are excluded after the calendar end.</p>' : ''}
      ${dryingConditions(order, reference)}
      ${cycle && busiest ? `<p><strong>${escapeHtml(stageNames[busiest])}</strong> takes the most combined work time in this order · ${decimal(busyHours[busiest])} h · ${Number(info.backlog_units)} units in the existing queue. Stages can overlap on different units.</p>` : ''}
      ${shiftAssumptions(info.resource_configuration, info.work_calendar ?? null)}
      ${reference ? `<p>${estimate.material_ready_date ? 'Materials available by '+capacityDate(estimate.material_ready_date)+'.' : 'Materials assumed ready.'} Holding space assumed available through final packing. Accuracy on complete orders is unverified.</p>` : ''}
    </div>
    <details class="hybrid-details"><summary>Forecast details and production route</summary>
      <p>Random Forest estimates operation times. Product dimensions and options adjust the workload through engineering rules. SimPy tracks the queue, available staff and machines, shifts, coating holds and final packing.</p>
      ${simulationDetails(estimate)}
      ${machineEvidence(info)}
      <h4>${cycle ? 'Full operation times per unit' : 'General operation model'}</h4>
      <p>${cycle ? `Random Forest used ${Number(info.fitted_observations)} original baseline timings from the Lead_Time_Paired Data sheet, with ${Number(info.test_observations)} held out before refitting. Error per operation was ${info.validation_mae_minutes.toFixed(3)} min for the forest and ${info.baseline_mae_minutes.toFixed(3)} min for the stage mean. No customer completion dates were used.` : `RandomForestRegressor used ${Number(info.training_pairs) || 231} paired measurements, yielding ${Number(info.fitted_observations) || 462} observations. Held-out mean absolute error per operation was ${decimal(info.validation_mae_minutes)} min for the model and ${decimal(info.baseline_mae_minutes)} min for the group mean.`}</p>
      ${profiles.length ? `<div class="table-wrap"><table>
        <thead><tr><th>Item</th><th>Estimated part area, m²</th><th>Estimated parts</th><th>Assembly factor</th></tr></thead>
        <tbody>${profiles.map((profile, index) => `<tr><td>${index + 1}</td><td>${escapeHtml(profile.area_m2)}</td><td>${escapeHtml(profile.component_proxy)}</td><td>${decimal(profile.workload_factors?.assembly)}</td></tr>`).join('')}</tbody>
      </table></div>` : ''}
      ${info.equipment_model ? '<p>The tunnel and coating hold have their own timing rules. The model never adds two drying allowances for the same hold.</p>' : ''}
      <div class="table-wrap"><table>
        <thead><tr><th>Operation</th><th>General model estimate, min per unit</th></tr></thead>
        <tbody>${Object.entries(info.stage_predictions_minutes || {}).map(([key, value]) =>
          `<tr><td>${escapeHtml(stageNames[key] || key)}</td><td>${decimal(value)}</td></tr>`).join('')}</tbody>
      </table></div>
      <p>Coating holds run around the clock. Product-specific rules and completion dates require validation against factory records.</p>
      <div class="table-wrap"><table>
        <thead><tr><th>Item / unit</th><th>Stage</th><th>Start in Almaty</th><th>Finish in Almaty</th></tr></thead>
        <tbody>${rows.join('')}</tbody>
      </table></div>
      ${timeline.length > rows.length ? `<p class="muted">Showing the first ${rows.length} of ${timeline.length} stages. The order API contains the complete route.</p>` : ''}
      ${/^https?:\/\//i.test(info.training_source || '') ? `<p><a href="${escapeHtml(info.training_source)}" target="_blank" rel="noopener">Training data · Zenodo, CC BY 4.0 ↗</a></p>` : ''}
    </details>`;
}
