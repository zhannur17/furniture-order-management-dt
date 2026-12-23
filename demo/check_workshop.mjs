// Run offline with Node 22.7+ via node demo/check_workshop.mjs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import {
  ROUTE, cellStates, createCells, planState, scheduleEvents, stateAt, tourStops
} from '../frontend/workshop-state.js';

const profile = JSON.parse(readFileSync(
  new URL('../data/reference/active-reference-profile.json', import.meta.url), 'utf8'
));

// Synthetic event fragments for UI boundaries, in minutes from shift start.
// No database, production reports, or saved forecast is required.
const at = minutes => Date.parse('2026-12-23T09:00:00+05:00') + minutes * 60000;
const span = (from, to) => ({
  start: new Date(at(from)).toISOString(), finish: new Date(at(to)).toISOString()
});
const event = (stage, from, to, fields) => ({
  stage, item_index: 0, unit: 1, ...span(from, to), ...fields
});
const find = (cells, id) => cells.find(cell => cell.id === id);
const reports = statuses => ROUTE.map(stage => ({stage, status: statuses[stage] || 'pending'}));

test('the reference profile has 16 distinct selectable locations', () => {
  const cells = createCells([], profile);
  assert.equal(cells.length, 16);
  assert.equal(new Set(cells.map(cell => cell.id)).size, 16);
  assert.equal(new Set(cells.map(cell => cell.position.join(','))).size, 16);
  for (const [stage, machines] of Object.entries(profile.machine_groups)) {
    for (const device of machines) assert.equal(find(cells, device.id).stage, stage);
  }
  assert.equal(cells.filter(cell => cell.manual).length, 5);
  assert.equal(find(cells, 'drying-tunnel-1').model, 'tunnel');
  assert.equal(find(cells, 'rack').model, 'rack');
});

test('seven painted tables use the ambient area and retain individual assignments', () => {
  const events = scheduleEvents(Array.from({length: 7}, (_, i) => {
    const unit = i + 1;
    const t = i * 10;
    return [
      event('sanding', t, t + 10, {unit, worker_id: 'sanding-worker-position-1'}),
      event('painting', t + 10, t + 20, {unit, device_id: i % 2 ? 'spray_gun_2' : 'spray_gun_1'}),
      event('drying', t + 20, t + 1460, {unit, passive: true, phase: 'ambient'})
    ];
  }).flat());
  const cells = createCells(events, profile);
  const preview = cellStates(cells, reports({}), 'plan', at(35));
  assert.deepEqual(find(preview, 'spray_gun_1').events.map(e => e.unit), [1, 3, 5, 7]);
  assert.equal(find(preview, 'spray_gun_1').status, 'active');
  assert.equal(find(preview, 'spray_gun_2').status, 'waiting');
  assert.equal(find(preview, 'spray_gun_3').status, 'unused');
  assert.equal(find(preview, 'sanding-worker-position-1').done, 3);
  assert.equal(find(preview, 'sanding-worker-position-2').status, 'unused');
  assert.equal(find(preview, 'drying-tunnel-1').status, 'unused');
  const rack = find(preview, 'rack');
  assert.equal(rack.active, 2);
  assert.equal(planState(rack.events, at(900)).active, 7);
  assert.equal(planState(rack.events, at(1520)).done, 7);
});

test('a reserved machine pauses between shifts and resumes at the segment boundary', () => {
  const [cut] = scheduleEvents([event('cutting', 450, 1470, {
    device_id: 'band_saw', work_segments: [span(450, 480), span(1440, 1470)]
  })]);
  assert.deepEqual([449, 450, 480, 1439, 1440, 1470].map(t => stateAt(cut, at(t))),
    ['pending', 'active', 'paused', 'paused', 'active', 'completed']);
  assert.equal(planState([cut], at(800)).status, 'paused');
});

test('production follows employee reports, and excluded stages stay skipped', () => {
  const cells = createCells(scheduleEvents([
    event('cutting', 0, 45, {device_id: 'band_saw'})
  ]), profile);
  const stages = reports({cutting: 'completed', assembly: 'active', painting: 'skipped'});
  // A stage report alone is not a device report. Staff explicitly identify
  // which saw was used and which nail gun is assigned to this order.
  const unnamed = cellStates(cells, stages, 'actual', at(5));
  assert.equal(find(unnamed, 'band_saw').status, 'unreported');
  assert.equal(find(unnamed, 'nail_gun_1').status, 'unreported');
  stages.find(s=>s.stage==='cutting').resourceIds=['band_saw'];
  stages.find(s=>s.stage==='assembly').resourceIds=['nail_gun_1'];
  const plan = cellStates(cells, stages, 'plan', at(5));
  const actual = cellStates(cells, stages, 'actual', at(5));
  assert.equal(find(plan, 'band_saw').status, 'active');
  assert.equal(find(actual, 'band_saw').status, 'completed');
  assert.equal(find(actual, 'nail_gun_1').status, 'active');
  assert.equal(find(actual, 'nail_gun_2').status, 'unused');
  for (const cellsAtTime of [plan, actual]) {
    assert.equal(find(cellsAtTime, 'spray_gun_1').status, 'skipped');
  }
});

test('the tour stays with one line and unit through the tunnel and post-cure hold', () => {
  const events = scheduleEvents([
    event('drying', 55, 1495, {passive: true, phase: 'post_cure'}),
    event('packing', 100, 110, {unit: 2}),
    event('cutting', 0, 10, {item_index: 1}),
    event('drying', 30, 55, {device_id: 'drying-tunnel-1', phase: 'tunnel',
      batch_id: 'shared', work_segments: []}),
    event('painting', 10, 30, {device_id: 'spray_gun_2'})
  ]);
  const cells = createCells(events, profile);
  const tunnel = find(cells, 'drying-tunnel-1');
  const rack = find(cells, 'rack');
  assert.equal(planState(tunnel.events, at(30)).status, 'active');
  assert.equal(planState(tunnel.events, at(55)).status, 'completed');
  assert.equal(planState(rack.events, at(55)).status, 'active');
  assert.deepEqual(tourStops(events).map(e => e.phase || e.stage), ['painting', 'tunnel', 'post_cure']);
  assert.deepEqual(tourStops([]), []);
});
