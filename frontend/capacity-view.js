import { api, escapeHtml } from './shared.js?v=english1';

const WORKSTATIONS = ['cutting','assembly','puttying','sanding','painting','packing'];
const TITLES = {cutting:'Cutting',assembly:'Assembly',puttying:'Puttying',sanding:'Sanding',painting:'Painting',packing:'Packing'};
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const dayFormat=new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
export const capacityDate=value=>value?dayFormat.format(new Date(String(value).slice(0,10)+'T00:00:00Z')):'—';

/** Unknown means unknown: never turn missing counts into one machine or zero slots. */
export function nullableCount(value){
  if(value===null||value===undefined||!['number','string'].includes(typeof value)||String(value).trim()==='')return null;
  const number=Number(value);return Number.isFinite(number)?number:null;
}
const validCount=value=>Number.isInteger(nullableCount(value))&&nullableCount(value)>0;
/** This published reference is a research configuration, never a manager inventory. */
export function isReferenceCapacity(configuration){
  return Boolean(configuration?.profile_id==='wooden-chair-reference-v1'&&
    configuration.status==='reference_profile'&&configuration.basis_kind==='published_reference_composite'&&
    configuration.source==='composite_published_reference'&&configuration.confirmed_by_manager===false&&
    configuration.not_actual_factory===true&&configuration.requires_validation===false&&
    configuration.drying_mode==='batch_tunnel'&&configuration.drying_racks===1&&
    configuration.units_per_rack===50&&configuration.drying_cycle_minutes===25&&configuration.packing_min_hours===24&&
    WORKSTATIONS.every(stage=>configuration.stations?.[stage]?.workers===(stage==='packing'?1:2))&&
    Object.entries({cutting:4,assembly:2,painting:3,puttying:null,sanding:null,packing:null}).every(([stage,count])=>configuration.stations?.[stage]?.machines===count)&&
    Array.isArray(configuration.sources)&&configuration.sources.length>0);
}
export function verifiedCapacity(configuration){
  if(configuration?.profile_id||configuration?.basis_kind==='published_reference_composite')return isReferenceCapacity(configuration);
  return Boolean(configuration&&configuration.status!=='missing_verified_capacity'&&
    configuration.confirmed_by_manager===true&&configuration.requires_validation!==true&&
    typeof configuration.evidence_note==='string'&&configuration.evidence_note.trim()&&
    WORKSTATIONS.every(stage=>validCount(configuration.stations?.[stage]?.machines)&&validCount(configuration.stations?.[stage]?.workers))&&
    validCount(configuration.drying_racks)&&validCount(configuration.units_per_rack));
}
const evidenceText=configuration=>typeof configuration?.evidence_note==='string'?configuration.evidence_note.trim():'';
const visibleCount=(configuration,value)=>evidenceText(configuration)&&validCount(value)?String(nullableCount(value)):'';
const describeMissing=value=>typeof value==='string'?value:value?.message||value?.problem||value?.field||JSON.stringify(value);
const sourceLink=source=>{
  const title=typeof source?.title==='string'?source.title:'Original source';
  const url=typeof source?.url==='string'&&/^https?:\/\//i.test(source.url)?source.url:null;
  return url?`<a href="${escapeHtml(url)}" target="_blank" rel="noopener">${escapeHtml(title)} ↗</a>`:escapeHtml(title);
};

export function shiftAssumptions(configuration, calendar) {
  if (!isReferenceCapacity(configuration)) return '';
  const stations = configuration.stations;
  const staff = WORKSTATIONS.reduce((n, key) => n + stations[key].workers, 0);
  const tunnelCrew = nullableCount(configuration.drying_workers);
  const rows = [...WORKSTATIONS.slice(0, -1), 'drying', 'packing'].map(stage => {
    const tunnel = stage === 'drying';
    const workers = tunnel ? tunnelCrew : stations[stage].workers;
    const machines = tunnel ? configuration.drying_racks : stations[stage].machines;
    const equipment = tunnel ? '1 shared tunnel' : validCount(machines) ? machines : 'Count unknown';
    const parallel = tunnel ? '1 batch' : Math.min(workers, machines ?? workers) + ' units';
    return `<tr><td>${tunnel ? 'Chair drying' : TITLES[stage]}</td><td>${workers ?? 'Unknown'}</td>
      <td>${equipment}</td><td>${parallel}</td></tr>`;
  }).join('');
  return `<details class="hybrid-details" data-shift-assumptions>
    <summary>Shift assumptions · ${staff} production positions${tunnelCrew ? ' + ' + tunnelCrew + ' tunnel operator' : ''}</summary>
    <p>Mon–Fri, 09:00–17:00 in Almaty. Each stage has its own crew. The position counts do not establish actual headcount. The model excludes absences and staff sharing.</p>
    ${calendar === null ? '<p>Archived schedule. This forecast used weekdays without holiday, break or daily setup exclusions.</p>' :
      `<p>Each shift reserves 13:00–13:50 for a break. Daily setup takes 50 minutes at cutting, 5 at assembly, 5 at sanding and 7 at painting. The workbook reports daily allowances. Their placement within an eight-hour shift is a planning assumption.</p>
       ${calendar ? `<p>Kazakhstan holidays through ${capacityDate(calendar.coverage_end)}. ${escapeHtml(calendar.limitations)}</p>
        <p class="capacity-source-links">${calendar.sources.map(sourceLink).join(' · ')}</p>` : '<p>Forecasts apply the published Kazakhstan holiday calendar where available.</p>'}`}
    <div class="table-wrap"><table class="capacity-table">
      <thead><tr><th>Stage</th><th>Positions</th><th>Equipment</th><th>Max. in parallel</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
    <p>The Zenodo workbook lists ${staff} positions in Figure_Data, row 27. Painting has ${stations.painting.workers} operators for ${stations.painting.machines} spray guns. Stations with unknown equipment counts are limited by workers only.</p>
    <p>The source workbook lists zero drying operators. The reference workshop adds a separately staffed FPRDI tunnel for painted solid-wood chairs. It processes up to ${configuration.units_per_rack} chairs in ${configuration.drying_cycle_minutes} minutes per batch. The assumed cellulose lacquer then needs at least ${configuration.packing_min_hours} h at 20 °C before packing. Other coated items dry in ambient space.</p>
    <p>Missing material dates assume stock is ready. Check supplier dates, holding space, actual staffing, coating guidance and the factory calendar before agreeing a date. Customer delivery and unmeasured setup times are excluded.</p>
    <p class="capacity-source-links">${configuration.sources.map(sourceLink).join(' · ')}</p>
  </details>`;
}

export function referenceProfileSummary(configuration, {compact = false} = {}){
  if(!isReferenceCapacity(configuration))return '';
  const facts = `<p><strong>Research workshop</strong> · Catalog estimates use a simulated queue and an eight-hour weekday shift. Product workload and available drying space are assumptions.</p>`;
  return `<div class="reference-profile-note" data-reference-profile>${facts}
    ${compact ? '' : '<p>The workshop combines evidence from separate sources. Confirm staffing and coating requirements locally.</p>'}
    ${shiftAssumptions(configuration)}</div>`;
}

/** Retain the saved plan for older orders without assigning it a percentile. */
export function deadlinePresentation(order){
  const estimate = order.estimate || {};
  const plan = estimate.deadline_plan;
  const requested = plan?.requested_date || order.requested_date;
  const configuration = plan?.current_configuration || estimate.model_info?.resource_configuration;
  const reference = isReferenceCapacity(configuration);
  const reviewed = verifiedCapacity(configuration);
  const insufficient = estimate.method === 'capacity_data_missing' || estimate.assessment === 'insufficient_data' ||
    plan?.status === 'insufficient_data' || !reviewed;
  const missing = plan?.missing_data || configuration?.missing_data || [];
  const p80 = insufficient ? null : estimate.p80;
  const operational = insufficient ? null : p80 || estimate.scheduled_completion || estimate.most_likely;
  return {
    known: Boolean(plan), requested, insufficient, missing, reference, configuration, reviewed,
    p80, operational, commitment: p80,
    feasible: operational && requested ? operational.slice(0, 10) <= requested : null,
  };
}

/** Only explicit business inputs and their evidence are sent back. */
export function resourcePayload(configuration={},confirmed){
  configuration=configuration||{};
  const stations=Object.fromEntries(WORKSTATIONS.map(stage=>[stage,{
    machines:nullableCount(configuration.stations?.[stage]?.machines),
    workers:nullableCount(configuration.stations?.[stage]?.workers),
  }]));
  return {stations,drying_racks:nullableCount(configuration.drying_racks),units_per_rack:nullableCount(configuration.units_per_rack),
    evidence_note:evidenceText(configuration),confirmed_by_manager:Boolean(confirmed),
    ...(Number.isInteger(configuration.revision)?{revision:configuration.revision}:{})};
}

export function deadlineSummary(order) {
  const p = deadlinePresentation(order);
  const estimate = order.estimate || {};
  if (p.insufficient) {
    const archived = p.reference && estimate.deadline_plan?.status === 'profile_scope_unsupported';
    return `<div class="deadline-summary deadline-insufficient" data-deadline-summary>
      <h3>${archived ? 'This saved order needs a new forecast' : 'Workshop capacity required'}</h3>
      <p>${archived
        ? 'Recalculate to include these items in the catalog simulation using their saved dimensions, finishes and quantities.'
        : 'Supply documented machine, worker and drying capacity to calculate the completion date.'}</p>
      ${!archived && p.missing.length ? `<ul class="capacity-missing-data">${p.missing.map(value =>
        `<li>${escapeHtml(describeMissing(value))}</li>`).join('')}</ul>` : ''}
    </div>`;
  }
  if (!p.p80) {
    return `<div class="deadline-summary" data-deadline-summary>
      <span class="eyebrow">Previous forecast · single schedule</span>
      ${p.operational ? `<strong class="deadline-date" data-calculated-completion>${capacityDate(p.operational)}</strong>` : ''}
      ${order.status === 'estimated' ? '<p>Recalculate to obtain a P80 date before confirmation.</p>' : ''}
    </div>`;
  }
  const runs = Number(estimate.simulation?.runs);
  const probability = estimate.probability_on_requested_date;
  const hasProbability = Number.isFinite(probability) && probability >= 0 && probability <= 1;
  const chance = hasProbability
    ? new Intl.NumberFormat('en-GB', {style: 'percent', maximumFractionDigits: 1}).format(probability)
    : '';
  const archivedPlan = p.reference && !estimate.model_info?.forecast_version;
  const caption = archivedPlan ? 'Saved forecast' : estimate.model_info?.catalog_planning ? 'Catalog simulation'
    : p.reference ? 'Research workshop' : 'Workshop forecast';
  return `<div class="deadline-summary ${p.feasible ? 'deadline-feasible' : 'deadline-unconfirmed'}" data-deadline-summary>
    <div class="deadline-result">
      <div>
        <span class="eyebrow">${caption} · ${archivedPlan ? 'Previous P80 date' : 'Full order ready by'}</span>
        <strong class="deadline-date" data-calculated-completion>${capacityDate(p.p80)}</strong>
        <span class="deadline-basis">P80 · Random Forest + ${runs} SimPy runs</span>
      </div>
      <div class="deadline-request">
        <span class="eyebrow">Requested by ${capacityDate(p.requested)}</span>
        ${hasProbability ? `<p><strong>${chance}</strong> of runs finished by this date</p>
          <div class="deadline-track" aria-hidden="true"><span style="width:${100 * probability}%"></span></div>` : ''}
        <p>${p.feasible ? 'Meets the P80 target' : 'The P80 date is later than requested'}</p>
      </div>
    </div>
    <p class="deadline-definition">P80 is the first day by which at least 80% of simulations finished packing every item.</p>
  </div>`;
}

export function resourceSummary(configuration){
  if(isReferenceCapacity(configuration))return `<p class="capacity-summary"><strong>${configuration.drying_racks} tunnel × up to ${configuration.units_per_rack} chairs per batch; cycle ${configuration.drying_cycle_minutes} min.</strong> Tunnel count is a scenario configuration. The hold before packing is modelled separately from tunnel occupancy.</p>`;
  const racks=nullableCount(configuration?.drying_racks),perRack=nullableCount(configuration?.units_per_rack);
  if(!validCount(racks)||!validCount(perRack)||!evidenceText(configuration))return '<p class="capacity-summary capacity-unknown"><strong>Drying capacity is unknown.</strong> The actual rack count and measured capacity for these product dimensions are required.</p>';
  return `<p class="capacity-summary"><strong>Specified: ${racks} racks × ${perRack} items = ${racks*perRack} items simultaneously.</strong> Source: ${escapeHtml(evidenceText(configuration))}. Coating hold is specified separately in the order.</p>`;
}

/** Mount a resource editor. Blank fields stay unknown; save needs source evidence. */
export async function mountCapacityEditor(host,{configuration=null,onSaved=null,onDirty=null}={}){
  let config=configuration;let dirty=false;let disposed=false;let busy=false;
  const alive=()=>!disposed&&host.isConnected;
  const setDirty=value=>{dirty=value;if(onDirty)onDirty(value);};
  host.innerHTML='<p class="muted">Loading workshop capacity data…</p>';
  const paint=()=>{
    if(!alive())return;
    if(isReferenceCapacity(config)){
      host.innerHTML=`<div class="capacity-status">A published research profile is active. No manager confirmation of an actual inventory has been assumed.</div>${referenceProfileSummary(config)}<p class="muted">This profile is read-only. Changing an actual workshop requires a separate documented inventory.</p>`;
      setDirty(false);return;
    }
    const reviewed=verifiedCapacity(config);
    host.innerHTML=`<p class="capacity-intro">Enter your actual workshop data and its source. Unknown fields are blank. Machine or workstation counts from another factory cannot replace these facts.</p>
      <p class="capacity-status ${reviewed?'':'capacity-unreviewed'}" data-capacity-status>${reviewed?'Resource data has been confirmed by the manager with a source. Completion-date model accuracy is evaluated separately.':'Capacity data is unverified. A calendar forecast is not calculated yet.'}</p>
      <div class="table-wrap"><table class="capacity-table"><thead><tr><th>Stage</th><th>Machines / workstations</th><th>Workers</th></tr></thead><tbody>${WORKSTATIONS.map(stage=>`<tr><td>${TITLES[stage]}</td><td><label class="capacity-number"><span class="sr-only">${TITLES[stage]}: machines / workstations</span><input type="number" min="1" max="20" step="1" value="${visibleCount(config,config.stations?.[stage]?.machines)}" placeholder="Unknown" data-resource-stage="${stage}" data-resource-kind="machines"></label></td><td><label class="capacity-number"><span class="sr-only">${TITLES[stage]}: workers</span><input type="number" min="1" max="20" step="1" value="${visibleCount(config,config.stations?.[stage]?.workers)}" placeholder="Unknown" data-resource-stage="${stage}" data-resource-kind="workers"></label></td></tr>`).join('')}</tbody></table></div>
      <div class="form-grid capacity-drying"><label class="field"><span>Actual number of drying racks / zones</span><input type="number" min="1" max="20" step="1" data-drying-racks value="${visibleCount(config,config.drying_racks)}" placeholder="Unknown"></label><label class="field"><span>Measured capacity per rack, items</span><input type="number" min="1" max="200" step="1" data-units-per-rack value="${visibleCount(config,config.units_per_rack)}" placeholder="Unknown"></label></div>
      <label class="field capacity-evidence"><span>Resource source and verification date</span><textarea data-capacity-evidence rows="3" maxlength="2000" placeholder="Specify the document, inventory or measurement, verification date and conditions. Do not enter guessed counts.">${escapeHtml(evidenceText(config))}</textarea><small class="muted">Describe the source of resource counts, worker availability and drying capacity for these product dimensions.</small></label>
      <div data-resource-summary>${resourceSummary(config)}</div>
      <label class="capacity-review"><input type="checkbox" data-capacity-reviewed ${reviewed?'checked':''}><span>I confirm that these values match the stated source and the current workshop.</span></label>
      <div class="actions"><button type="button" class="secondary" data-save-capacity>Save verified workshop data</button><button type="button" class="quiet" data-reload-capacity>Restore saved values</button></div>
      <p class="capacity-feedback" role="status" data-capacity-feedback></p><p class="message error" role="alert" data-capacity-error hidden></p>`;
    const read=()=>{
      const value=resourcePayload(config,host.querySelector('[data-capacity-reviewed]').checked);
      for(const input of host.querySelectorAll('[data-resource-stage]'))value.stations[input.dataset.resourceStage][input.dataset.resourceKind]=nullableCount(input.value);
      value.drying_racks=nullableCount(host.querySelector('[data-drying-racks]').value);
      value.units_per_rack=nullableCount(host.querySelector('[data-units-per-rack]').value);
      value.evidence_note=host.querySelector('[data-capacity-evidence]').value.trim();
      return value;
    };
    for(const input of host.querySelectorAll('input,textarea'))input.addEventListener('input',()=>{
      input.classList.remove('capacity-invalid');setDirty(true);
      host.querySelector('[data-capacity-feedback]').textContent='Changes are not saved. Missing facts cannot be replaced with guesses.';
      host.querySelector('[data-resource-summary]').innerHTML=resourceSummary(read());
    });
    host.querySelector('[data-reload-capacity]').onclick=()=>{setDirty(false);paint();};
    host.querySelector('[data-save-capacity]').onclick=async()=>{
      if(busy)return;
      const error=host.querySelector('[data-capacity-error]');error.hidden=true;
      const invalid=[...host.querySelectorAll('input[type=number]')].find(input=>!validCount(input.value)||!input.validity.valid);
      if(invalid){invalid.classList.add('capacity-invalid');invalid.focus();error.textContent='Saving requires all actual machine, worker and drying-space counts. Leave unknown values blank; the date forecast remains unavailable until the data is supplied.';error.hidden=false;return;}
      const payload=read();
      if(!payload.evidence_note){const evidence=host.querySelector('[data-capacity-evidence]');evidence.classList.add('capacity-invalid');evidence.focus();error.textContent='Specify the resource source and verification date. Confirmation without a source is insufficient.';error.hidden=false;return;}
      if(!payload.confirmed_by_manager){error.textContent='Confirm that these values match the stated source and workshop conditions.';error.hidden=false;return;}
      busy=true;for(const button of host.querySelectorAll('button'))button.disabled=true;
      try{config=await api('/factory/resources',{method:'PUT',body:payload});setDirty(false);paint();if(alive()){host.querySelector('[data-capacity-feedback]').textContent='Data and source saved. You can now recalculate the order.';if(onSaved)await onSaved(config);}}
      catch(err){if(alive()){host.querySelector('[data-capacity-error]').textContent=err.message;host.querySelector('[data-capacity-error]').hidden=false;}}
      finally{busy=false;if(alive())for(const button of host.querySelectorAll('button'))button.disabled=false;}
    };
  };
  try{if(!config)config=await api('/factory/resources');if(alive()){paint();setDirty(false);}}
  catch(error){if(alive()){host.replaceChildren(node('p','Workshop capacity data could not be loaded: '+error.message,'message error'));}}
  return {hasUnsavedChanges:()=>dirty,reload:async()=>{config=await api('/factory/resources');setDirty(false);paint();},getConfiguration:()=>config,dispose:()=>{disposed=true;}};
}

/** Older automatically generated capacity suggestions are deliberately not offered. */
export function mountCapacityProposal(host){
  host.replaceChildren();host.hidden=true;
}
