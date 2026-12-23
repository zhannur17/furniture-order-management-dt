import * as THREE from './vendor/three/three.module.js';
import { OrbitControls } from './vendor/three/OrbitControls.js';
import { createKit, buildHall } from './workshop-hall.js?v=hall1';
import { buildTool } from './workshop-tools.js?v=hall1';
import { buildFinishing } from './workshop-finishing.js?v=hall1';
import { el, inspector, stamp } from './workshop-inspector.js?v=hall1';
import { ROUTE, TITLES, STATES } from './workshop-state.js?v=hall1';

const palette={active:0xffb318,completed:0x198367,waiting:0x467689,paused:0xb17534,pending:0x456171,unknown:0x737880,unreported:0x737880,skipped:0x929b9c,unused:0x808d91};
const axis=new THREE.Vector3(0,1,0);
function machine(kit,parent,cell){
  const {group,cyl,box,m,contact,basic,material}=kit;
  const [x,z]=cell.position;
  const root=group(parent,[x,0,z]);
  root.userData.cell=cell.id;
  const parts=[],motions=[],updates=[],loads=[];
  const helpers={...kit,root,
    part(piece){piece.userData.dynamic=true;parts.push(piece);return piece;},
    animate(fn){motions.push(fn);},state(fn){updates.push(fn);},load(fn){loads.push(fn);}
  };
  if(['cutting','assembly'].includes(cell.stage))buildTool(cell.model,helpers);
  else buildFinishing(cell.model,helpers);
  contact(root,0,0,4.3,3.1,.023);
  const pad=box(root,[3.72,.014,3.12],material(0xb9beba),[0,.008,0]);
  pad.castShadow=false;
  const stripe=basic(palette.pending);
  for(const d of [-1,1]){
    box(root,[3.72,.014,.055],stripe,[0,.021,d*1.54]);
    box(root,[.055,.014,3.12],stripe,[d*1.83,.021,0]);
  }
  // Tower light at the aisle corner. Its colour encodes only the selected data source.
  const lamp=basic(palette.pending);
  cyl(root,.13,.16,m.dark,[1.52,.08,1.18]);
  cyl(root,.035,1.41,m.steel,[1.52,.85,1.18]);
  for(let i=0;i<3;i++)cyl(root,.078,.112,i===2?lamp:i===1?m.dark:m.teal,[1.52,1.56+i*.127,1.18]);
  cyl(root,.082,.042,m.black,[1.52,1.902,1.18]);
  let last;
  function set(status,selected,hover,illustrated){
    const illuminated=selected||hover||status==='active';
    stripe.color.setHex(illuminated?0xffb11c:status==='completed'?palette.completed:0xe0e4da);
    pad.material.color.setHex(illuminated?0xf5dc99:status==='completed'?0xb0cfc0:0xb9beba);
    const cycle=illustrated?status:'unknown';
    lamp.color.setHex(palette[cycle]);
    if(cycle===last)return;
    last=cycle;
    parts.forEach(obj=>obj.visible=['active','paused'].includes(cycle)||(cycle==='completed'&&cell.model==='packing'));
    updates.forEach(fn=>fn(cycle));
  }
  return {root,set,motions,loads};
}

/** Interactive cutaway. Events and stage reports come from the caller, never from a local production timer. */
export function createWorkshop3D(host,{cells,onSelectStage,onPreview,onTour,onStopTour,canTour}){
  host.classList.add('workshop-3d');host.replaceChildren();
  let renderer;
  try{
    renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'default'});
  }catch{
    host.dataset.webgl='unavailable';
    host.append(el('p','workshop-3d-error','3D needs WebGL. Enable browser hardware acceleration to view the workshop. The order stages remain available below.'));
    return {available:false,update(){},resetCamera(){},focus(){},setWireframe(){},dispose(){}};
  }
  host.dataset.webgl='ready';
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.6));
  renderer.setClearColor(0xdbe4e6);
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;
  const canvas=renderer.domElement;
  canvas.className='workshop-3d-canvas';
  canvas.setAttribute('aria-label','3D workshop with machines. Drag to orbit or choose a workstation.');
  canvas.dataset.engine='three-webgl';canvas.tabIndex=0;
  const viewport=el('div','workshop-viewport');
  const labels=el('div','workshop-3d-labels');
  const top=el('div','workshop-hud');
  const source=el('span','workshop-source');
  const tour=el('button','workshop-tour','▶  Follow one unit');
  const full=el('button','workshop-full','⛶');
  const tip=el('div','workshop-tip');
  const bottom=el('div','workshop-bottom');
  const choose=el('select','workshop-choose');
  const help=el('span','','Click a machine to inspect');
  const home=el('button','workshop-home','↖  Overview');
  for(const button of [tour,full,home])button.type='button';
  full.hidden=!document.fullscreenEnabled;
  full.title='Full screen';full.setAttribute('aria-label','Toggle full screen');
  full.onclick=()=>document.fullscreenElement===host?document.exitFullscreen():host.requestFullscreen();
  tour.hidden=!canTour;
  choose.setAttribute('aria-label','Inspect workstation');
  choose.append(new Option('Inspect workstation…',''));
  for(const stage of ROUTE){
    const section=el('optgroup','');section.label=TITLES[stage];
    for(const cell of cells.filter(c=>c.stage===stage))section.append(new Option(cell.name,cell.id));
    choose.append(section);
  }
  choose.onchange=()=>{if(choose.value)select(choose.value);choose.value='';};
  top.append(source,tour,full);bottom.append(choose,home,help);
  tip.hidden=true;
  viewport.append(canvas,labels,top,bottom,tip);host.append(viewport);
  const inspectorUI=inspector(host,{select,reset:resetCamera,preview:e=>onPreview(e)});
  const scene=new THREE.Scene(),kit=createKit(scene);
  const camera=new THREE.PerspectiveCamera(36,1,.08,180);
  scene.add(new THREE.HemisphereLight(0xf5faff,0xc6bda9,1.83));
  const sun=new THREE.DirectionalLight(0xfff5d8,2.04);
  sun.position.set(-10,20,7);
  sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-18,right:18,top:16,bottom:-16,near:.5,far:53});
  sun.shadow.mapSize.set(2048,2048);sun.shadow.bias=-.00024;sun.shadow.normalBias=.023;
  scene.add(sun);
  const rim=new THREE.DirectionalLight(0xe1f4ff,.81);
  rim.position.set(3,6,-9);scene.add(rim);

  const back=buildHall(kit);
  const line=kit.group(scene);
  const machines=new Map(cells.map(c=>[c.id,machine(kit,line,c)]));
  kit.batch(line);
  const pickable=[];
  line.traverse(o=>{if(o.isMesh)pickable.push(o);});
  const chips=ROUTE.map(stage=>{
    const group=cells.filter(c=>c.stage===stage);
    const x=group.reduce((n,c)=>n+c.position[0],0)/group.length;
    const anchor=new THREE.Vector3(x,2.58,group[0].position[1]-.56);
    const button=el('button','workshop-3d-label');button.type='button';button.dataset.stage=stage;
    button.append(el('i',''),el('span','',TITLES[stage]));
    button.onclick=()=>focus(stage);
    labels.append(button);
    return {button,anchor,stage};
  });
  const controls=new OrbitControls(camera,canvas);
  controls.enableDamping=true;controls.dampingFactor=.12;
  controls.minDistance=3.2;controls.maxDistance=180;
  controls.minPolarAngle=.1;controls.maxPolarAngle=1.49;
  controls.panSpeed=.58;controls.screenSpacePanning=false;
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const events=new AbortController(),opts={signal:events.signal};
  let selected=null,hover=null,model=null,flight=null,frame=null;
  let visible=true,disposed=false,previousTime=0,custom=false;
  let width=0,height=0,lastShadow=0;
  const direction=new THREE.Vector3(),projection=new THREE.Vector3();
  const controlsChanged=()=>{flight=null;custom=true;};
  controls.addEventListener('start',controlsChanged);
  controls.addEventListener('change',schedule);
  function frameCamera(animate=true){
    const root=machines.get(selected)?.root;
    const target=root?root.position.clone().add(new THREE.Vector3(0,1.08,0)):new THREE.Vector3(0,.85,0);
    const aspect=camera.aspect;
    if(root)direction.set(.39,.51,1).normalize().multiplyScalar(Math.max(6.85,8.1/aspect));
    else {
      // The natural floor dimensions are 27 × 18.6. Fit them even on phones.
      direction.set(.26,.92,1.65).normalize().multiplyScalar(Math.max(27.8,47/aspect+7));
      if(aspect<1)direction.set(.28,1.27,1.34).normalize().multiplyScalar(Math.max(29,47/aspect));
    }
    const position=target.clone().add(direction);
    custom=false;
    if(animate && !reduced){
      const distance=target.distanceTo(controls.target);
      flight={from:camera.position.clone(),origin:controls.target.clone(),position,target,
        lift:Math.min(4.5,distance*.33),start:performance.now(),duration:distance>5?820:600};
    }else{
      flight=null;camera.position.copy(position);controls.target.copy(target);controls.update();
    }
    schedule();
  }
  function resize(){
    const w=viewport.clientWidth,h=viewport.clientHeight;
    if(!w||!h||disposed||w===width&&h===height)return;
    width=w;height=h;renderer.setSize(w,h,false);
    camera.aspect=w/h;camera.updateProjectionMatrix();
    if(!custom)frameCamera(false);
    schedule();
  }
  function highlight(){
    if(!model)return;
    for(const c of model.cells)machines.get(c.id).set(c.status,selected===c.id,hover===c.id,c.illustrated);
    schedule();
  }
  function showPanel(){
    const cell=model?.cells.find(c=>c.id===selected);
    host.dataset.inspect=cell?'true':'false';
    host.dataset.machine=cell?.id||'';
    host.dataset.machineState=cell?.status||'';
    home.hidden=!cell;choose.hidden=!!cell;help.hidden=!!cell;labels.hidden=!!cell;
    inspectorUI.render(cell,model);
    highlight();
  }
  function select(id,automatic=false){
    if(!machines.has(id)||!model)return;
    if(!automatic)onStopTour();
    const changed=selected!==id;
    selected=id;hover=null;tip.hidden=true;
    showPanel();onSelectStage(model.cells.find(c=>c.id===id).stage);
    if(changed||!automatic){
      inspectorUI.panel.scrollTop=0;
      custom=true;resize();frameCamera();
    }
  }
  function focus(stage){
    const list=model.cells.filter(c=>c.stage===stage);
    const match=list.find(c=>c.status==='active'&&c.illustrated)||list.find(c=>c.tracked)||list.find(c=>c.events.length)||list[0];
    if(match)select(match.id);
  }
  function resetCamera(){
    onStopTour();selected=null;hover=null;tip.hidden=true;
    onSelectStage(null);showPanel();custom=true;resize();frameCamera();
  }
  home.onclick=resetCamera;tour.onclick=onTour;
  host.addEventListener('keydown',e=>{
    if(e.key==='Escape' && selected && !document.fullscreenElement && e.target.tagName!=='SELECT'){
      resetCamera();choose.focus({preventScroll:true});
    }
  },opts);

  const ray=new THREE.Raycaster(),mouse=new THREE.Vector2();
  function pick(e){
    const rect=canvas.getBoundingClientRect();
    mouse.set((e.clientX-rect.left)*2/rect.width-1,1-(e.clientY-rect.top)*2/rect.height);
    ray.setFromCamera(mouse,camera);
    for(const hit of ray.intersectObjects(pickable,false)){
      let id=hit.object.userData.cells?.[hit.instanceId],shown=true;
      for(let obj=hit.object;obj;obj=obj.parent){
        if(!obj.visible){shown=false;break;}
        if(obj.userData.cell)id=obj.userData.cell;
      }
      if(shown&&id)return id;
    }
    return null;
  }
  let down=null,lastHover=0;
  function clearHover(){
    tip.hidden=true;canvas.style.cursor='grab';
    if(hover){hover=null;highlight();}
  }
  canvas.addEventListener('pointerdown',e=>{
    clearHover();
    down=e.isPrimary&&e.button===0?[e.clientX,e.clientY]:null;
    canvas.style.cursor='grabbing';
  },opts);
  canvas.addEventListener('pointercancel',()=>{down=null;clearHover();},opts);
  canvas.addEventListener('pointerleave',clearHover,opts);
  canvas.addEventListener('pointerup',e=>{
    canvas.style.cursor='grab';
    const point=down;down=null;
    if(!point||Math.hypot(e.clientX-point[0],e.clientY-point[1])>6)return;
    const id=pick(e);if(id)select(id);
  },opts);
  canvas.addEventListener('pointermove',e=>{
    if(down||e.pointerType==='touch'||flight||!model||e.timeStamp-lastHover<45)return;
    lastHover=e.timeStamp;
    const id=pick(e);
    if(!id){clearHover();return;}
    if(id!==hover){
      hover=id;highlight();canvas.style.cursor='pointer';
      const cell=model.cells.find(c=>c.id===id);
      tip.textContent=cell.name+' · '+STATES[cell.status];
      tip.hidden=false;
    }
    tip.style.left=Math.max(5,Math.min(width-tip.offsetWidth-5,e.offsetX+12))+'px';
    tip.style.top=Math.max(4,e.offsetY-39)+'px';
  },opts);
  function setWireframe(value){
    host.dataset.wireframe=String(!!value);
    for(const mat of [kit.m.dark,kit.m.ivory,kit.m.teal,kit.m.steel,kit.m.blue])mat.wireframe=!!value;
    schedule();
  }
  function getView(){
    return {position:(flight?.position||camera.position).toArray(),target:(flight?.target||controls.target).toArray(),selected,custom};
  }
  function setView(view){
    if(!view||disposed)return;
    if(view.selected&&machines.has(view.selected))select(view.selected,true);
    if(!view.custom){frameCamera(false);return;}
    custom=true;flight=null;
    camera.position.fromArray(view.position);controls.target.fromArray(view.target);controls.update();schedule();
  }
  function adjust(angle,scale){
    controlsChanged();
    direction.copy(camera.position).sub(controls.target).applyAxisAngle(axis,angle).multiplyScalar(scale);
    camera.position.copy(controls.target).add(direction);controls.update();schedule();
  }
  function update(data){
    if(disposed)return;
    model=data;
    const {states,mode,at,orderId}=model;
    host.dataset.mode=mode;host.dataset.orderId=orderId;
    source.textContent=mode==='plan'?'Plan · '+stamp(at):'Staff updates';
    tour.textContent=data.playing?'■  Stop tour':'▶  Follow one unit';
    tour.setAttribute('aria-pressed',String(data.playing));
    for(const {stage,button} of chips){
      const state=states.find(s=>s.stage===stage).status;
      button.dataset.state=state;button.hidden=state==='skipped';
      button.setAttribute('aria-label',TITLES[stage]+': '+STATES[state]+'. Focus on stage');
      button.title=TITLES[stage]+' · '+STATES[state];
    }
    host.dataset.activeStages=states.filter(s=>s.status==='active').map(s=>s.stage).join(',');
    host.dataset.completedStages=states.filter(s=>s.status==='completed').map(s=>s.stage).join(',');
    // Stage chips display whole-order updates. Device lights and motion require
    // an explicit staff assignment or a scheduled event in preview mode.
    for(const cell of data.cells)cell.illustrated=mode==='plan'||cell.tracked;
    host.dataset.activeResources=data.cells.filter(c=>c.status==='active').map(c=>c.id).join(',');
    clearHover();showPanel();
    for(const cell of model.cells){
      const {loads}=machines.get(cell.id);
      if(!loads.length)continue;
      const active=cell.events.filter(e=>e.begin<=at&&at<e.end);
      const items=mode==='plan'?active.map(e=>model.items[e.item_index??0]):[];
      if(!items.length&&cell.illustrated&&cell.status==='active')items.push(model.items[cell.events[0]?.item_index??0]);
      loads.forEach(fn=>fn(items));
    }
    renderer.shadowMap.needsUpdate=true;
  }
  function draw(now){
    frame=null;
    if(disposed||!visible||document.hidden||!width||!height||!model)return;
    const dt=Math.min(.06,(now-(previousTime||now))*.001);previousTime=now;
    if(flight){
      const t=Math.min(1,Math.max(0,(now-flight.start)/flight.duration));
      const k=t*t*(3-2*t);
      controls.target.lerpVectors(flight.origin,flight.target,k);
      camera.position.lerpVectors(flight.from,flight.position,k);
      camera.position.y+=Math.sin(Math.PI*k)*flight.lift;
      if(t===1)flight=null;
    }
    const changed=controls.update();
    if(back.visible!==(camera.position.z>-8.25)){
      back.visible=!back.visible;renderer.shadowMap.needsUpdate=true;
    }
    let animating=false;
    if(!reduced)for(const cell of model.cells){
      if(cell.status!=='active')continue;
      if(!cell.illustrated)continue;
      const motions=machines.get(cell.id).motions;
      if(motions.length)animating=true;
      motions.forEach(fn=>fn(now*.001,dt));
    }
    if(animating && selected && now-lastShadow>100){
      renderer.shadowMap.needsUpdate=true;lastShadow=now;
    }
    renderer.render(scene,camera);
    if(!selected){
      const taken=[];
      for(const {button,anchor} of chips){
        if(button.hidden)continue;
        projection.copy(anchor).project(camera);
        const x=(projection.x*.5+.5)*width,y=(-projection.y*.5+.5)*height;
        const clash=taken.some(([cx,cy])=>Math.abs(x-cx)<88&&Math.abs(y-cy)<30);
        const show=!clash && Math.abs(projection.z)<1&&x>32&&x<width-32&&y>62&&y<height-35;
        button.style.visibility=show?'visible':'hidden';
        if(show){
          taken.push([x,y]);button.style.transform='translate(-50%,-100%) translate('+Math.round(x)+'px,'+Math.round(y)+'px)';
        }
      }
    }
    if(flight||changed||animating)schedule();
  }
  function schedule(){if(!disposed&&visible&&!document.hidden&&frame===null)frame=requestAnimationFrame(draw);}
  const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(viewport);
  const observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;if(visible)schedule();});
  observer.observe(host);
  document.addEventListener('visibilitychange',schedule,opts);
  canvas.addEventListener('webglcontextlost',e=>{
    e.preventDefault();host.dataset.webgl='lost';
    host.append(el('p','workshop-3d-error','3D context lost. Reopen the order to reload it.'));
  },opts);
  function dispose(){
    if(disposed)return;disposed=true;
    if(frame!==null)cancelAnimationFrame(frame);
    events.abort();resizeObserver.disconnect();observer.disconnect();controls.dispose();
    kit.dispose();sun.shadow.dispose();renderer.dispose();renderer.forceContextLoss();
    host.replaceChildren();
  }
  resize();
  return {available:true,update,select,focus,resetCamera,getView,setView,setWireframe,dispose,
    orbit:angle=>adjust(angle,1),zoom:factor=>adjust(0,factor)};
}
