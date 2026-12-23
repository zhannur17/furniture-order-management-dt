/** One saved schedule and one set of employee reports. Never infer device telemetry from a stage. */
export const TITLES = { cutting: 'Cutting', assembly: 'Assembly', puttying: 'Puttying', sanding: 'Sanding', painting: 'Painting', drying: 'Drying', packing: 'Packing' };
export const ROUTE = Object.keys(TITLES);
export const STATES = {pending:'Pending', active:'Active', paused:'Shift break', waiting:'Between units', completed:'Completed', unknown:'No history', unreported:'Unreported', skipped:'Not required', unused:'Unassigned'};
const names = {
  band_saw:'Band saw', table_saw:'Table saw', miter_saw:'Mitre saw', planer:'Planer',
  nail_gun_1:'Nail gun 1', nail_gun_2:'Nail gun 2', spray_gun_1:'Spray gun 1',
  spray_gun_2:'Spray gun 2', spray_gun_3:'Spray gun 3', 'drying-tunnel-1':'Drying tunnel',
  rack:'Curing rack', packing:'Packing bench', puttying:'Putty bench', sanding:'Sanding bench'
};
const positions = {
  cutting:[[-10,-5.4],[-6,-5.4],[-2,-5.4],[2,-5.4]], assembly:[[6,-5.4],[10,-5.4]],
  puttying:[[10,0],[6,0]], sanding:[[2,0],[-2,0]], painting:[[-10,5.4],[-6,5.4],[-2,5.4]],
  drying:[[2,5.4],[6,5.4]], packing:[[10,5.4]]
};
const fallback = {cutting:'table_saw',assembly:'nail_gun_1',painting:'spray_gun',drying:'rack'};
const period = r => ({ ...r, begin:Date.parse(r.start), end:Date.parse(r.finish) });
export function scheduleEvents(rows) {
  return rows.map(row => ({
    ...period(row), segments:(row.work_segments || []).map(period)
  })).filter(e=>e.end>e.begin).sort((a,b)=>a.begin-b.begin);
}
function resource(e) {
  if(e.stage==='drying' && (e.passive || ['ambient','post_cure'].includes(e.phase)))return 'rack';
  return e.device_id || e.worker_id || e.stage;
}

export function createCells(events, config={}) {
  return ROUTE.flatMap(stage=>{
    const entries=events.filter(e=>e.stage===stage);
    const ids=new Set((config.machine_groups?.[stage]||[]).map(d=>d.id));
    const station=config.stations?.[stage];
    if(station?.kind==='manual_worker_pool'){
      for(let i=1;i<=station.workers;i++)ids.add(stage+'-worker-position-'+i);
    }
    if(stage==='drying' && config.drying_mode==='batch_tunnel'){
      ids.add('drying-tunnel-1');
      ids.add('rack');
    }
    entries.forEach(e=>ids.add(resource(e)));
    // Older estimates can describe different machinery or only a station total.
    // Keep every event accessible without inventing individual devices.
    const slots=positions[stage];
    const aggregate=!ids.size || ids.size>slots.length;
    return (aggregate?[stage]:Array.from(ids)).map((id,index)=>{
      const assigned=aggregate?entries:entries.filter(e=>resource(e)===id);
      const manual=id.includes('-worker-position-');
      const model=id.startsWith('spray_gun_')?'spray_gun':id==='drying-tunnel-1'?'tunnel':
        names[id]?id:fallback[stage]||stage;
      const name=manual ? names[stage]+' '+id.split('-').pop() :
        names[id] || assigned[0]?.device_label || TITLES[stage]+' area';
      return {id, name, model, stage, events:assigned, position:slots[index], manual};
    });
  });
}

export function stateAt(event,at) {
  if(at<event.begin)return 'pending';
  if(at>=event.end)return 'completed';
  if(event.passive || event.phase==='tunnel' || !event.segments.length)return 'active';
  return event.segments.some(s=>s.begin<=at && at<s.end)?'active':'paused';
}

export function planState(events,at) {
  let done=0,active=0,paused=0;
  for(const event of events){
    const state=stateAt(event,at);
    if(state==='active')active++;
    if(state==='completed')done++;
    if(state==='paused')paused++;
  }
  const total=events.length;
  const status=!total?'unused':active?'active':paused?'paused':done===total?'completed':done?'waiting':'pending';
  return {status,total,active,done,paused};
}

export function remainingDuration(finish,at) {
  const mins=Math.max(0,Math.ceil((finish-at)/60000));
  return [Math.floor(mins/1440)+'d',Math.floor(mins%1440/60)+'h',mins%60+'m'].join(' ');
}

export function reportedStage(entry,legacy=false) {
  const status=legacy&&!entry.started_at?'unknown':
    entry.status==='active'&&entry.paused_until?'paused':entry.status||'pending';
  return {stage:entry.stage,status,active:Number(status==='active'),done:Number(status==='completed'),total:1,
    resourceIds:entry.resource_ids||[],history:entry.resource_history||[]};
}

export function cellStates(cells,stages,mode,at) {
  return cells.map(cell=>{
    const stage=stages.find(s=>s.stage===cell.stage);
    if(stage.status==='skipped')return {...cell,...stage};
    if(mode==='plan')return {...cell,...planState(cell.events,at)};
    const assigned=stage.resourceIds?.includes(cell.id);
    const previouslyAssigned=stage.history?.some(h=>h.resource_ids.includes(cell.id));
    const tracked=assigned||stage.status==='completed'&&previouslyAssigned;
    const status=tracked||stage.status==='unknown'?stage.status:
      stage.status==='pending'?'pending':stage.resourceIds?.length||previouslyAssigned?'unused':'unreported';
    return {...cell,stageStatus:stage.status,tracked:Boolean(tracked),status,
      active:Number(status==='active'),done:Number(status==='completed'),total:Number(Boolean(tracked))};
  });
}

// Keep the camera on the same physical unit, including both drying phases.
export function tourStops(events) {
  const items=new Map();
  for(const e of events){
    const key=[e.item_index??0,e.unit??1].join('/');
    if(!items.has(key))items.set(key,[]);
    items.get(key).push(e);
  }
  let route=[];
  for(const item of items.values())if(item.length>route.length)route=item;
  return route;
}
