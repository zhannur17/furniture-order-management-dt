import { ROUTE, TITLES, STATES, stateAt, remainingDuration } from './workshop-state.js?v=hall1';

export const el=(tag,cls,text)=>{
  const node=document.createElement(tag);node.className=cls;
  if(text!=null)node.textContent=text;
  return node;
};
const dateFormat=new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Almaty'});
export const stamp=value=>value==null?'—':dateFormat.format(new Date(value));
const title=value=>String(value||'Item').replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
const operationName={cutting:'Cut stock',assembly:'Join pieces',puttying:'Fill surface',sanding:'Smooth surface',painting:'Apply coating',drying:'Dry coating',packing:'Pack for dispatch'};
export function inspector(host,{select,reset,preview}) {
  const panel=el('section','machine-inspector');
  panel.hidden=true;panel.setAttribute('aria-label','Workstation details');
  panel.innerHTML=`
    <div class="machine-bar"><span></span><button type="button" aria-label="Close station details" title="Back to overview">×</button></div>
    <h3></h3>
    <div class="machine-switch"><select aria-label="Select workstation"></select></div>
    <div class="machine-detail" aria-live="polite"></div>
    <button type="button" class="machine-preview"></button>
    <div class="machine-nav"><button type="button">‹ Previous stage</button><button type="button">Next stage ›</button></div>`;
  const find=s=>panel.querySelector(s);
  find('.machine-bar button').onclick=reset;
  const chooser=find('select'), details=find('.machine-detail'),jump=find('.machine-preview');
  const [prev,next]=panel.querySelectorAll('.machine-nav button');
  chooser.onchange=()=>select(chooser.value);
  host.append(panel);
  const field=(key,value)=>{
    const row=el('div','machine-row');
    row.append(el('span','',key),el('strong','',value));details.append(row);
  };
  const note=text=>details.append(el('p','machine-note',text));
  function render(cell,{mode,cells,at,items,requiredStages,tour}){
    panel.hidden=!cell;
    if(!cell)return;
    const plan=mode==='plan',stage=cell.stage;
    const included=requiredStages.map(s=>s.stage);
    const idx=included.indexOf(stage);
    const stages=idx===-1?ROUTE:included;
    const pos=stages.indexOf(stage);
    const move=step=>{
      const group=cells.filter(c=>c.stage===stages[pos+step]);
      select((group.find(c=>c.status==='active')||group.find(c=>c.tracked)||group.find(c=>c.events.length)||group[0]).id);
    };
    prev.disabled=pos<=0;next.disabled=pos===stages.length-1;
    prev.onclick=()=>move(-1);next.onclick=()=>move(1);
    find('.machine-bar span').textContent=(idx===-1?'Outside route':'Stage '+(idx+1)+' / '+included.length)+'   ·   '+TITLES[stage];
    find('h3').textContent=cell.name;
    chooser.replaceChildren();
    for(const s of ROUTE){
      const group=el('optgroup','');group.label=TITLES[s];
      for(const unit of cells.filter(c=>c.stage===s)){
        const option=el('option','',unit.name+' · '+STATES[unit.status]);
        option.value=unit.id;option.selected=unit.id===cell.id;group.append(option);
      }
      chooser.append(group);
    }
    details.replaceChildren();
    const chip=el('strong','machine-status',(plan?'Schedule':'Workstation')+' · '+STATES[cell.status]);
    chip.dataset.state=cell.status;details.append(chip);
    const events=cell.events;
    const active=events.find(e=>stateAt(e,at)==='active');
    const current=tour&&events.includes(tour)?tour:events.find(e=>e.begin===at)||active||events.find(e=>e.end>at)||events.at(-1);
    const nextEvent=events.find(e=>e.begin>at);
    const previewEvent=plan?(nextEvent||events[0]):events[0];
    jump.hidden=!previewEvent||idx<0;
    jump.textContent=!plan?'Preview operation  ›':nextEvent?'Show next operation  ›':'Replay first operation  ↺';
    jump.onclick=()=>preview(previewEvent);
    if(idx<0){
      note('This order skips '+TITLES[stage].toLowerCase()+'.');return;
    }
    if(!plan){
      const report=requiredStages[idx];
      field('Order stage',STATES[cell.stageStatus]);
      if(report.started_at)field('Stage started',stamp(report.started_at));
      if(report.completed_at)field('Stage finished',stamp(report.completed_at));
      if(report.paused_until)field('Resumes',stamp(report.paused_until));
      if(report.status==='active' && report.not_before)field('Earliest finish',stamp(report.not_before));
      const assignment=report.resource_history?.filter(r=>r.resource_ids.includes(cell.id)).at(-1);
      if(assignment)field('Last assigned',stamp(assignment.reported_at));
      if(events.length)field('Planned units',events.length);
      if(stage==='drying')note('Staff report the entire drying stage. Preview the route for scheduled tunnel cycles and passive holds.');
      else note('Staff identify workstations manually. Stage times cover the entire order. Motion is illustrative.');
      return;
    }
    if(!current){
      note('No work is assigned here for this order. Other orders may use this station.');return;
    }
    const action=current.phase==='post_cure'?'Post-cure hold':current.phase==='ambient'?'Air drying':current.phase==='tunnel'?'Tunnel cycle':operationName[stage];
    const item=items[current.item_index??0];
    const prefix=stateAt(current,at)==='pending'?'Next':stateAt(current,at)==='completed'?'Last':'Operation';
    field(prefix,action);
    const itemName=title(item?.product_type)+(items.length>1?' #'+(Number(current.item_index??0)+1):'');
    field(itemName,'Unit '+(current.unit??1)+(item?.quantity?' of '+item.quantity:''));
    field('Start',stamp(current.begin));field('Finish',stamp(current.end));
    if(at<current.end)field('Until finish',remainingDuration(current.end,at));
    if(cell.status==='paused'){
      const resume=current.segments.find(seg=>seg.begin>at);
      if(resume)field('Resumes',stamp(resume.begin));
    }
    if(current.passive)field('Holding time',Number(((current.end-current.begin)/3600000).toFixed(2))+' h · continuous');
    else if(current.batch_id)field('Shared load',current.batch_size+' units');
    else if(current.worker_id){
      const worker=current.segments.find(s=>s.begin<=at&&at<s.end)?.worker_id||current.worker_id;
      field('Worker position',worker.split('-').pop());
    }
    field('Units finished',cell.done+' / '+cell.total+(cell.active?' · '+cell.active+' active':''));
    const meter=el('progress','machine-progress');meter.max=cell.total;meter.value=cell.done;
    meter.setAttribute('aria-label','Units finished here');details.append(meter);
    if(cell.model==='rack')note(cell.active>7?'Up to 7 units shown. Holding space is assumed available.':'Holding space is assumed available.');
  }
  return {render,panel};
}
