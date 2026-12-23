import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ROUTE, cellStates, createCells, planState, reportedStage, remainingDuration, scheduleEvents
} from '../workshop-state.js';

const stages = entry => ROUTE.map(stage=>reportedStage(stage===entry.stage?entry:{stage,status:'pending'}));
const at=Date.parse('2026-12-24T13:15:00+05:00');
const events=scheduleEvents([{
  stage:'cutting',device_id:'table_saw',start:'2026-12-24T12:30:00+05:00',finish:'2026-12-24T14:20:00+05:00',
  work_segments:[
    {start:'2026-12-24T12:30:00+05:00',finish:'2026-12-24T13:00:00+05:00'},
    {start:'2026-12-24T13:50:00+05:00',finish:'2026-12-24T14:20:00+05:00'}
  ]
}]);
const cells=createCells(events,{machine_groups:{cutting:[{id:'band_saw'},{id:'table_saw'}]}});
const current=entry=>cellStates(cells,stages(entry),'actual',at).filter(c=>c.stage==='cutting');
const ids=rows=>rows.filter(c=>c.status==='active').map(c=>c.id);

test('Schedule assignments never become operator reports',()=>{
  const stage={stage:'cutting',status:'active'};
  assert.deepEqual(current(stage).map(c=>c.status),['unreported','unreported']);
  const assigned={...stage,resource_ids:['band_saw']};
  assert.deepEqual(ids(current(assigned)),['band_saw']);
  const other={...stage,resource_ids:['table_saw']};
  assert.deepEqual(ids(current(other)),['table_saw']);
  assert.deepEqual(ids(current(JSON.parse(JSON.stringify(assigned)))),['band_saw']);
  const planned=cellStates(cells,stages(assigned),'plan',events[0].begin);
  assert.deepEqual(ids(planned),['table_saw']);
});

test('Assigned lights pause during shift breaks and follow a reassignment',()=>{
  const stage={stage:'cutting',status:'active',resource_ids:['band_saw']};
  const paused=current({...stage,paused_until:'2026-12-24T13:50:00+05:00'});
  assert.deepEqual(paused.map(c=>c.status),['paused','unused']);
  const report={...stage,resource_ids:['table_saw'],resource_history:[{resource_ids:['band_saw']}]};
  assert.deepEqual(ids(current(report)),['table_saw']);
  assert.deepEqual(current({...report,status:'completed'}).map(c=>c.status),['completed','completed']);
  assert.deepEqual(current({...stage,status:'completed'}).map(c=>c.status),['completed','unused']);
});

test('Remaining time includes closed shifts and never becomes negative',()=>{
  assert.equal(planState(events,at).status,'paused');
  assert.equal(remainingDuration(events[0].end,at),'0d 1h 5m');
  assert.equal(remainingDuration(events[0].end,events[0].end+1),'0d 0h 0m');
  assert.equal(planState(events,events[0].end).status,'completed');
});
