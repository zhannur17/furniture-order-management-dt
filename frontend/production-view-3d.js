import { api, escapeHtml } from './shared.js?v=english1';

import { ROUTE,TITLES,STATES,scheduleEvents,createCells,cellStates,planState,tourStops,reportedStage,remainingDuration } from './workshop-state.js?v=hall1';
const ORDER_STATES={draft:'Draft',estimated:'Forecast calculated',confirmed:'Confirmed',in_production:'In production',completed:'Completed'};
const LEGACY={panel_cutting:'cutting',staging:'packing',edge_banding:'assembly',drilling:'assembly',cnc:'cutting'};
const savedViews=new Map();
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const clock=value=>value?new Intl.DateTimeFormat('en-GB',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Almaty'}).format(new Date(value)):'—';
const signature=s=>JSON.stringify([s.order_status,s.can_start,s.can_complete,s.blocked_reason,s.legacy_untracked,s.updated_at,(s.stages||[]).map(r=>[r.stage,r.status,r.started_at,r.completed_at,r.status==='active'?r.not_before:null,r.resource_ids,r.paused_until])]);

function emptySnapshot(order){
  const coated=order.items.some(i=>['painted','veneer'].includes(i.finish));
  return {order_status:order.status,tracking_source:'not_recorded',stages:ROUTE.filter(k=>coated||['cutting','assembly','packing'].includes(k)).map(stage=>({stage,title:TITLES[stage],status:'pending'}))};
}

/** One persistent WebGL factory; backend stage reports and forecast are separate modes. */
export async function renderProductionTwin(container,order,{onUpdate,isCurrent=()=>true}={}){
  if(!container)return;
  const path=`/orders/${encodeURIComponent(order.order_id)}/production`;
  let snapshot=order.production||emptySnapshot(order),loadError='';
  try{snapshot=await api(path);}catch(e){loadError=e.message;}
  if(!container.isConnected||!isCurrent())return;
  const previous=savedViews.get(order.order_id);
  let mode=previous?.mode||'actual',position=previous?.position||0,wireframe=previous?.wireframe||false;
  let selected=null,scene=null,busy=false,polling=false,disposed=false,generation=0,states=[];
  const rows=scheduleEvents((order.estimate?.timeline||[]).map(row=>({...row,stage:LEGACY[row.station]||row.station||row.stage})).filter(r=>ROUTE.includes(r.stage)&&Number.isFinite(Date.parse(r.start))&&Number.isFinite(Date.parse(r.finish))));
  const cells=createCells(rows,order.estimate?.model_info?.resource_configuration||{});
  const stops=tourStops(rows);
  let tour=null,tourTimer=null,exactTime=previous?.exactTime;
  function stopTour(){
    if(tourTimer===null&&tour===null)return;
    clearTimeout(tourTimer);tourTimer=null;tour=null;
    draw();
  }
  function preview(event){
    if(!event)return;
    mode='plan';
    exactTime=event.segments[0]?.begin??event.begin;
    position=1000*(exactTime-start)/(finish-start);
    draw();
    const cell=cells.find(c=>c.events.includes(event));
    if(cell)scene?.select?.(cell.id,true);
    remember();
  }
  function playTour(){
    if(tourTimer!==null){stopTour();return;}
    let index=0;
    function step(){
      if(!live())return;
      if(document.hidden){tourTimer=setTimeout(step,500);return;}
      if(index===stops.length){stopTour();return;}
      tour=stops[index++];
      tourTimer=setTimeout(step,4200);
      preview(tour);
    }
    step();
  }
  const start=rows[0]?.begin??0;
  const finish=rows.reduce((max,e)=>Math.max(max,e.end),0);
  if(previous && (previous.start!==start||previous.finish!==finish)){position=0;exactTime=null;}
  if(!rows.length)mode='actual';
  container.innerHTML=`<div class="production-head"><div><span class="eyebrow">3D TWIN / ${escapeHtml(order.order_id)}</span><h2>3D workshop digital twin</h2></div><span class="badge" data-order-badge></span></div>
    <p class="production-caption">Select a machine for details.${rows.length?' Follow one unit to see '+(order.estimate?.p80?'a simulation that finishes on the P80 date.':'the saved schedule.'):''}</p>
    <div class="production-mode" role="group" aria-label="Digital twin mode"><button type="button" data-mode="actual">Production updates</button><button type="button" data-mode="plan" ${rows.length?'':'disabled'}>Calculated route</button></div>
    <div class="production-context" data-context></div>
    <div class="production-3d-tools"><button type="button" class="secondary" data-reset>Overview</button><button type="button" class="secondary" data-orbit>Rotate workshop</button><button type="button" class="secondary" data-zoom>Zoom in</button><button type="button" class="secondary" data-focus>Current stage</button><button type="button" class="secondary" data-wire aria-pressed="false">Machine wireframes</button><span>Drag to rotate · scroll to zoom</span></div>
    <div class="workshop-3d-host" data-workshop-3d role="group" aria-label="Interactive 3D workshop for this order"><p class="production-empty">Loading 3D scene…</p></div>
    <div class="production-selection" data-selection aria-live="polite"></div>
    <ol class="production-steps" aria-label="Order stages" data-steps></ol>
    <div class="production-scrubber" data-scrubber><label><span>Schedule preview · not actual progress</span><input type="range" min="0" max="1000" value="0" step="1" data-plan-time></label><strong data-plan-clock></strong></div>
    <div class="production-action" data-action></div><p class="message error" data-stage-error role="alert" hidden></p>
    <div class="production-legend"><span><i data-state="pending"></i>Pending</span><span><i data-state="active"></i>Active</span><span><i data-state="completed"></i>Completed</span><span data-plan-legend><i data-state="paused"></i>Shift break</span></div>
    <p class="production-footnote">Machine geometry and motion are illustrative. Times are shown in Almaty time. <span data-calendar></span></p>`;
  const host=container.querySelector('[data-workshop-3d]');
  const errors=container.querySelector('[data-stage-error]');
  const live=()=>!disposed&&container.isConnected&&isCurrent();
  const remember=()=>{savedViews.set(order.order_id,{view:scene?.getView?.(),mode,position,wireframe,exactTime,start,finish});if(savedViews.size>20)savedViews.delete(savedViews.keys().next().value);};
  const required=()=>snapshot.stages?.length?snapshot.stages:emptySnapshot(order).stages;
  function setError(text){errors.textContent=text;errors.hidden=!text;}

  function selectStage(stage,focus=true){selected=stage;if(focus)scene?.focus(stage);drawSelection();}
  function drawSelection(){
    const panel=container.querySelector('[data-selection]');panel.replaceChildren();
    const stage=selected||states.find(s=>s.status==='active')?.stage||(mode==='actual'&&snapshot.current_stage);
    if(!stage){panel.textContent='Select a machine in 3D or a stage in the list.';return;}
    const state=states.find(s=>s.stage===stage),entry=required().find(r=>r.stage===stage);
    panel.append(node('strong',`${TITLES[stage]} · ${STATES[state?.status]||'Pending'}`));
    if(mode==='plan')panel.append(node('span',`Scheduled steps completed · ${state?.done||0} of ${state?.total||0}. Active now · ${state?.active||0}.`));
    else if(entry?.started_at)panel.append(node('span',`Started: ${clock(entry.started_at)}${entry.completed_at?' · finished: '+clock(entry.completed_at):''}${entry.status==='active'&&entry.not_before?' · not before '+clock(entry.not_before):''}`));
    else panel.append(node('span',snapshot.legacy_untracked?'No history was recorded for this stage.':'An employee has not yet recorded the stage start.'));
  }
  function showTiming(previewAt){
    const line=container.querySelector('[data-time-left]');
    if(!line)return;
    if(mode==='actual'&&snapshot.order_status==='completed'){
      line.textContent='Order complete';
      return;
    }
    if(!finish||loadError&&mode==='actual'||snapshot.legacy_untracked&&mode==='actual'){
      line.textContent='Remaining time unavailable for this order.';
      return;
    }
    const from=mode==='plan'?previewAt:Date.now();
    const gap=finish-from;
    if(gap<=0){
      line.textContent=mode==='plan'?'End of the planned route.':'Planned finish passed. Check production progress before promising a date.';
      return;
    }
    const duration=remainingDuration(finish,from);
    line.textContent=(mode==='plan'?'Remaining from the slider position · ':'Time to the saved planned finish · ')+duration+' · Includes breaks and drying.';
  }
  function draw(){
    if(!live())return;
    const at=exactTime??(start+(finish-start)*position/1000);
    const status=snapshot.order_status||order.status;
    container.dataset.productionMode=mode;
    container.querySelector('[data-order-badge]').textContent = status === 'estimated' && !order.estimate?.p80
      ? 'Recalculate for P80' : ORDER_STATES[status] || status;
    for(const b of container.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
    container.querySelector('[data-scrubber]').hidden=mode!=='plan';
    container.querySelector('[data-calendar]').textContent=snapshot.shift||'';
    container.querySelector('[data-plan-legend]').hidden=mode!=='plan'&&!snapshot.stages?.some(s=>s.paused_until);
    container.querySelector('[data-plan-clock]').textContent=rows.length?clock(at):'';
    container.querySelector('[data-plan-time]').value=position;
    const context=container.querySelector('[data-context]');context.replaceChildren();
    if(mode==='plan')context.append(node('strong',order.estimate?.p80 ? 'P80 route · one simulated schedule' : 'Previous route · schedule preview'),node('p','Inspect a workstation or follow one unit through its scheduled operations.'));
    else if(snapshot.legacy_untracked)context.append(node('strong','Order completed without stage history'),node('p','Historical updates are unavailable; actual progress is not reconstructed from the forecast.'));
    else {
      context.append(node('strong',status==='in_production'?'State recorded by employees':status==='completed'?'Production completed':'Production has not started'),node('p','Stage labels show reported progress. Machine lights follow the workstations selected by staff.'));
      if(snapshot.total_stage_count)context.append(node('p',snapshot.completed_stage_count+' of '+snapshot.total_stage_count+' stages completed · '+snapshot.percent_complete+'% of stages'));
    }
    const timing=node('p');
    timing.dataset.timeLeft='';
    context.append(timing);
    showTiming(at);
    const req=required();
    states=ROUTE.map(stage=>{
      const entry=req.find(s=>s.stage===stage);
      if(!entry)return {stage,status:'skipped',active:0,done:0,total:0};
      if(mode==='actual')return reportedStage(entry,snapshot.legacy_untracked);
      const events=rows.filter(r=>r.stage===stage);
      return {stage,...planState(events,at)};
    });
    host.dataset.activeStage=states.filter(s=>s.status==='active').map(s=>s.stage).join(',');
    host.dataset.mode=mode;host.dataset.states=states.map(s=>`${s.stage}:${s.status}`).join('|');
    const strip=container.querySelector('[data-steps]');strip.replaceChildren();
    for(const entry of req){
      const s=states.find(s=>s.stage===entry.stage),li=node('li',undefined,'production-step');li.dataset.state=s.status;
      const button=node('button',entry.title||TITLES[entry.stage],'production-step-focus');button.type='button';button.setAttribute('aria-label','Show stage: '+(entry.title||TITLES[entry.stage]));button.onclick=()=>selectStage(entry.stage);
      li.append(node('span',s.status==='completed'?'✓':String(strip.children.length+1),'production-step-index'),button,node('small',STATES[s.status]));strip.append(li);
    }
    scene?.update({states,mode,at,orderId:order.order_id,requiredStages:req,items:order.items,
      cells:cellStates(cells,states,mode,at),playing:tourTimer!==null,tour});
    drawSelection();drawAction();remember();
  }
  function drawAction(){
    const box=container.querySelector('[data-action]');box.replaceChildren();
    const status=snapshot.order_status||order.status;
    if(mode!=='actual'||!['confirmed','in_production'].includes(status)||loadError||snapshot.legacy_untracked)return;
    const current=required().find(r=>r.status==='active')||required().find(r=>r.status==='pending');
    if(!current)return;
    const action=snapshot.next_action?.action||(current.status==='active'?'complete':'start');
    const b=node('button',`${action==='complete'?'Complete':'Start'}: ${current.title||TITLES[current.stage]}`,'primary');b.type='button';
    const blocked=action==='start'?!snapshot.can_start:!snapshot.can_complete;
    b.disabled=busy||blocked;
    const ids=snapshot.next_action?.workstations||[];
    const checks=[];
    const selection=()=>checks.filter(input=>input.checked).map(input=>input.value);
    const save=node('button','Update workstations','secondary');
    save.type='button';save.disabled=true;
    if(ids.length){
      const fieldset=node('fieldset',undefined,'reported-workstations');
      const limit=snapshot.next_action.worker_limit;
      const initial=current.resource_ids||[];
      fieldset.append(node('legend','Workstations for '+TITLES[current.stage].toLowerCase()+' · optional'));
      const hint=node('p','Select up to '+limit+' staffed positions. Leave blank if the assignment is unknown.','muted');
      function syncChecks(){
        const picked=selection();
        const dirty=picked.length!==initial.length||picked.some(id=>!initial.includes(id));
        for(const input of checks)input.disabled=busy||(!input.checked&&(picked.length>=limit||!!current.paused_until));
        save.disabled=busy||!dirty||!!current.paused_until&&picked.length>0;
        b.disabled=busy||blocked||action==='complete'&&dirty;
      }
      for(const id of ids){
        const label=node('label');
        const input=node('input');input.type='checkbox';input.value=id;input.checked=initial.includes(id);
        input.onchange=syncChecks;checks.push(input);
        label.append(input,document.createTextNode(cells.find(cell=>cell.id===id)?.name||id));
        fieldset.append(label);
      }
      fieldset.append(hint);
      box.append(fieldset);syncChecks();
      if(action==='complete')box.append(save);
    }
    box.append(b);if(snapshot.blocked_reason)box.append(node('p',snapshot.blocked_reason,'muted'));
    async function record(command){
      if(busy)return;
      const body={action:command,stage:current.stage};
      if(ids.length&&command!=='complete')body.resource_ids=selection();
      busy=true;generation++;drawAction();setError('');
      try{
        const next=await api(path,{method:'POST',body});
        if(!live())return;snapshot=next;draw();remember();
        if(command==='assign')return;
        const updated=await api(`/orders/${encodeURIComponent(order.order_id)}`);
        if(live()&&onUpdate)onUpdate(updated);
      }catch(e){if(live())setError(e.message);}
      finally{busy=false;if(live())drawAction();}
    }
    b.onclick=()=>{if(!b.disabled)record(action);};
    save.onclick=()=>{if(!save.disabled)record('assign');};
  }
  async function refresh(){
    if(!live()){dispose();return;}if(document.hidden||busy||polling)return;
    if(mode==='actual')showTiming();
    polling=true;const ticket=generation;
    try{const next=await api(path);if(!live()||ticket!==generation)return;const changed=signature(next)!==signature(snapshot)||Boolean(loadError);snapshot=next;loadError='';if(changed)draw();if(errors.textContent.startsWith('Stage updates')||errors.textContent.startsWith('Stage history'))setError('');}
    catch(e){if(live())setError('Stage updates unavailable: '+e.message);}
    finally{polling=false;}
  }
  function dispose(){if(disposed)return;remember();disposed=true;clearInterval(timer);clearTimeout(tourTimer);observer.disconnect();scene?.dispose();document.removeEventListener('visibilitychange',onVisibility);}
  const timer=setInterval(refresh,4000);
  const observer=new MutationObserver(()=>{if(!container.isConnected)dispose();});observer.observe(document.body,{childList:true,subtree:true});
  const onVisibility=()=>{if(!document.hidden)refresh();};document.addEventListener('visibilitychange',onVisibility);
  for(const b of container.querySelectorAll('[data-mode]'))b.onclick=()=>{stopTour();mode=b.dataset.mode;draw();};
  container.querySelector('[data-plan-time]').oninput=e=>{stopTour();exactTime=null;position=Number(e.target.value);draw();};
  container.querySelector('[data-reset]').onclick=()=>scene?.resetCamera();
  container.querySelector('[data-orbit]').onclick=()=>scene?.orbit?.(Math.PI/6);
  container.querySelector('[data-zoom]').onclick=()=>scene?.zoom?.(.8);
  container.querySelector('[data-focus]').onclick=()=>{const active=states.find(s=>s.status==='active')||(mode==='actual'&&states.find(s=>s.stage===snapshot.current_stage))||states.find(s=>s.status==='paused'||s.status==='waiting'||s.status==='pending');if(active)selectStage(active.stage);};
  container.querySelector('[data-wire]').onclick=e=>{wireframe=!wireframe;scene?.setWireframe(wireframe);e.currentTarget.setAttribute('aria-pressed',String(wireframe));remember();};
  if(loadError)setError('Stage history could not be loaded: '+loadError);
  draw();
  try{
    const {createWorkshop3D}=await import('./workshop-3d.js?v=hall1');
    if(!live())return dispose();
    scene=createWorkshop3D(host,{cells,canTour:stops.length>0,onSelectStage:stage=>selectStage(stage,false),
      onPreview:event=>{stopTour();preview(event);},onTour:playTour,onStopTour:stopTour});
    draw();
    if(previous?.view)scene.setView?.(previous.view);
    scene.setWireframe(wireframe);container.querySelector('[data-wire]').setAttribute('aria-pressed',String(wireframe));draw();
  }catch(e){if(live()){host.replaceChildren(node('p','3D could not be loaded: '+e.message,'workshop-3d-error'));host.dataset.engine='unavailable';}}
  return dispose;
}
