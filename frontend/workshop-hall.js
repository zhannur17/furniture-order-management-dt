import * as THREE from './vendor/three/three.module.js';

// All surfaces are generated locally. Fixed grain keeps the floor stable between views.
function surface(width,height,paint,repeat=1) {
  const canvas=document.createElement('canvas');
  canvas.width=width; canvas.height=height;
  const c=canvas.getContext('2d');
  let seed=271;
  paint(c,()=>((seed=seed*16807%2147483647)/2147483647));
  const texture=new THREE.CanvasTexture(canvas);
  texture.colorSpace=THREE.SRGBColorSpace;
  texture.wrapS=texture.wrapT=THREE.RepeatWrapping;
  texture.repeat.set(repeat,repeat);
  texture.anisotropy=4;
  return texture;
}

export function createKit(scene) {
  const resources=new Set();
  function keep(value){resources.add(value);return value;}
  const material=(color,properties={})=>keep(new THREE.MeshStandardMaterial({color,roughness:.64,...properties}));
  const basic=(color,properties={})=>keep(new THREE.MeshBasicMaterial({color,...properties}));
  const grain=keep(surface(256,128,(c,random)=>{
    c.fillStyle='#dfac75'; c.fillRect(0,0,256,128);
    for(let i=0;i<240;i++){
      c.fillStyle=i%3?'#75411822':'#fff5d335';
      c.fillRect(random()*288-90,random()*128,random()*180,random()*1.3);
    }
  }));
  const m={
    ivory:material(0xe2e7e5), steel:material(0x98a9b2,{metalness:.46,roughness:.32}),
    dark:material(0x344656,{metalness:.24}), rubber:material(0x263138), black:material(0x121d22),
    wood:material(0xffffff,{map:grain}), woodEdge:material(0xf6ce91),
    yellow:material(0xffb51e), teal:material(0x187574), red:material(0xc94128),
    light:basic(0xfaffff),screen:basic(0x5de2db),blue:material(0x31739b),
    cardboard:material(0xbb895c), tape:material(0xf6d594), glass:material(0x7cb4bd,{transparent:true,opacity:.38,depthWrite:false})
  };
  const unitBox=keep(new THREE.BoxGeometry()),cylinders=new Map();
  function group(parent,p=[0,0,0]){
    const value=new THREE.Group(); value.position.set(...p);parent.add(value);return value;
  }
  function mesh(parent,geo,mat,p=[0,0,0],rot=[0,0,0]){
    const value=new THREE.Mesh(geo,mat);value.position.set(...p);value.rotation.set(...rot);
    value.castShadow=!mat.transparent; value.receiveShadow=true;parent.add(value);return value;
  }
  function box(parent,size,mat,p,rot){
    const value=mesh(parent,unitBox,mat,p,rot);value.scale.set(...size);return value;
  }
  function cyl(parent,r,h,mat,p,rot,segments=16){
    if(!cylinders.has(segments))cylinders.set(segments,keep(new THREE.CylinderGeometry(1,1,1,segments)));
    const value=mesh(parent,cylinders.get(segments),mat,p,rot);value.scale.set(r,h,r);return value;
  }
  function rod(parent,a,b,r,mat) {
    const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b);
    const value=cyl(parent,r,start.distanceTo(end),mat,start.clone().lerp(end,.5).toArray());
    value.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),end.sub(start).normalize());return value;
  }
  function pipe(parent,points,r,mat){
    const curve=new THREE.CatmullRomCurve3(points.map(a=>new THREE.Vector3(...a)));
    return mesh(parent,keep(new THREE.TubeGeometry(curve,points.length*4,r,8,false)),mat);
  }

  // Batch repeated bolts, rollers, framing and sheet metal while retaining a
  // device identity per instance. Moving parts and switchable subtrees stay separate.
  function batch(root,device=null) {
    root.updateWorldMatrix(true,true);
    const batches=new Map();
    function collect(obj,cell){
      if(obj.userData.dynamic || !obj.visible)return;
      if(obj.isMesh && !obj.children.length && !obj.material.transparent){
        const key=obj.geometry.id+'-'+obj.material.id;
        if(!batches.has(key))batches.set(key,[]);
        batches.get(key).push({obj,cell});
      }
      for(const child of obj.children)collect(child,child.userData.cell||cell);
    }
    collect(root,device);
    const inverse=root.matrixWorld.clone().invert();
    for(const list of batches.values()){
      if(list.length<2)continue;
      const {geometry,material}=list[0].obj;
      const instances=keep(new THREE.InstancedMesh(geometry,material,list.length));
      instances.castShadow=list[0].obj.castShadow;instances.receiveShadow=true;
      instances.userData.cells=list.map(entry=>entry.cell);
      list.forEach(({obj},i)=>{
        instances.setMatrixAt(i,obj.matrixWorld.clone().premultiply(inverse));
        obj.removeFromParent();
      });
      root.add(instances);
    }
  }
  const shade=keep(surface(128,128,c=>{
    const g=c.createRadialGradient(64,64,1,64,64,63);
    g.addColorStop(0,'#17222ac9');g.addColorStop(.6,'#14202a66');g.addColorStop(1,'#14202a00');
    c.fillStyle=g;c.fillRect(0,0,128,128);
  }));
  const shadeMat=basic(0xffffff,{map:shade,transparent:true,depthWrite:false});
  const flat=keep(new THREE.PlaneGeometry());
  function contact(parent,x,z,w,d,y=.009){
    const o=mesh(parent,flat,shadeMat,[x,y,z],[-Math.PI/2,0,0]);o.scale.set(w,d,1);
    o.castShadow=false;return o;
  }
  function dispose(){for(const resource of resources)resource.dispose();resources.clear();}
  return {scene,m,group,box,cyl,rod,pipe,material,basic,batch,contact,keep,dispose};
}

export function buildHall(kit){
  const {scene,m,box,rod,cyl,group,batch,material,basic,contact,keep}=kit;
  const concrete=keep(surface(512,512,(c,random)=>{
    c.fillStyle='#c1c3bd';c.fillRect(0,0,512,512);
    for(let i=0;i<18000;i++){
      c.fillStyle=i%2?'#5e645916':'#ffffee1a';
      c.fillRect(random()*512,random()*512,random()*3,random()*3);
    }
    c.fillStyle='#787e7255';c.fillRect(0,0,2,512);c.fillRect(0,0,512,2);
  },7));
  const floor=material(0xffffff,{map:concrete,roughness:.88});
  const hall=group(scene), beam=material(0x4e626a),wall=material(0xb4bbb6);
  const sky=basic(0xd8eef2),mark=material(0xffcd4e),charcoal=material(0x37494d);
  box(hall,[27,.36,18.6],floor,[0,-.18,0]);
  box(hall,[27.1,.24,18.7],charcoal,[0,-.37,0]);
  // Open cutaway with a glazed north wall, steel I columns, service drops and trusses.
  const back=group(scene);
  box(back,[27,4.6,.18],wall,[0,2.3,-9.06]);
  box(back,[27,.82,.09],beam,[0,.41,-8.93]);
  for(let i=0;i<6;i++){
    const x=(i-2.5)*4.4;
    box(back,[4.16,1.91,.08],beam,[x,3.29,-8.91]);
    box(back,[4.04,1.78,.1],sky,[x,3.29,-8.87]).castShadow=false;
    for(const dx of [-1.21,-.41,.41,1.21])box(back,[.045,1.8,.06],beam,[x+dx,3.29,-8.79]);
    box(back,[4.09,.05,.06],beam,[x,3.3,-8.79]);
    for(let j=0;j<4;j++){
      const ax=x-2.2+j*1.1;
      rod(back,[ax,4.54,-8.53],[ax+.55,5.06,-8.53],.045,beam);
      rod(back,[ax+.55,5.06,-8.53],[ax+1.1,4.54,-8.53],.045,beam);
    }
    box(back,[2.4,.11,.2],m.light,[x,4.44,-8.36]);
    box(back,[.41,.51,.18],m.ivory,[x-1.3,1.27,-8.75]);
    rod(back,[x-1.3,1.5,-8.74],[x-1.3,2.08,-8.74],.032,m.steel);
  }
  for(let i=-3;i<=3;i++){
    const x=i*4.4;
    for(const z of [-8.85,-8.53])box(back,[.21,4.6,.06],beam,[x,2.3,z]);
    box(back,[.07,4.6,.32],beam,[x,2.3,-8.69]);
    box(back,[.39,.66,.45],m.yellow,[x,.33,-8.65]);
  }
  for(const y of [4.51,5.09])box(back,[26.65,.11,.18],beam,[0,y,-8.53]);
  for(const y of [1.9,2.08])rod(back,[-13,y,-8.35],[13,y,-8.35],.046,y>2?m.teal:m.yellow);
  batch(back);
  // The middle aisle is reserved for material staging. No production capacity is added.
  for(const z of [-2.7,2.7]){
    for(const side of [-.73,.73])box(hall,[25.3,.008,.046],mark,[0,.006,z+side]);
    for(let i=-12;i<=12;i++)box(hall,[.38,.009,.032],m.ivory,[i,.006,z]);
    for(const x of [-8,0,8])for(const d of [-1,1])
      box(hall,[.35,.01,.075],mark,[x,.009,z+.14*d],[0,d*(z>0?1:-1)*.87,0]);
  }
  for(const x of [-12.5,12.5])box(hall,[.08,.008,15],mark,[x,.006,0]);
  for(const x of [-11.7,11.7]){
    for(const z of [-7.6,7.55]){
      for(let i=-2;i<=2;i++)box(hall,[.12,.015,.37],i%2?charcoal:mark,[x+i*.15,.012,z],[0,-.52,0]);
    }
  }
  // Lumber shelves and a loaded pallet truck in the receiving bay.
  const rack=group(hall,[-10,0,0]);
  contact(hall,-10,0,5.2,3.3);
  for(const x of [-1.6,0,1.6])for(const z of [-.76,.76]){
    box(rack,[.09,2.75,.09],m.blue,[x,1.38,z]);
    box(rack,[.19,.38,.19],m.yellow,[x,.2,z]);
  }
  for(let j=0;j<3;j++){
    const y=.21+j*.87;
    for(const z of [-.74,.74])box(rack,[3.3,.14,.1],m.yellow,[0,y,z]);
    for(let i=0;i<5-j;i++)box(rack,[3.03-i*.05,.077,1.4],i%2?m.wood:m.woodEdge,[0,y+.12+i*.092,0]);
  }
  const truck=group(hall,[-6,0,0]);truck.rotation.y=-.26;
  contact(hall,-6,0,4.6,3);
  for(const z of [-.49,.49]){
    box(truck,[2.3,.14,.2],m.yellow,[-.15,.16,z]);
    for(const x of [-1,1])cyl(truck,.11,.18,m.rubber,[x,.11,z],[Math.PI/2,0,0]);
  }
  for(const x of [-1,-.16,.71])box(truck,[.13,.16,1.49],m.wood,[x,.31,0]);
  for(let i=0;i<5;i++)box(truck,[2.05,.07,.26],m.woodEdge,[-.16,.42,(i-2)*.29]);
  for(let i=0;i<4;i++)box(truck,[1.87,.09,1.24],m.wood,[-.15,.51+i*.095,0]);
  for(const x of [-.81,.51])box(truck,[.052,.47,1.26],m.teal,[x,.65,0]);
  box(truck,[.34,.6,1.25],m.yellow,[1.13,.46,0]);
  rod(truck,[1.13,.59,0],[1.62,1.48,0],.06,m.dark);
  rod(truck,[1.62,1.48,-.35],[1.62,1.48,.35],.065,m.rubber);
  for(const x of [-12.8,12.8])for(const z of [-5.4,0,5.4]){
    for(const dz of [-1,1])cyl(hall,.054,.74,m.yellow,[x,.37,z+dz]);
    rod(hall,[x,.72,z-1],[x,.72,z+1],.053,m.yellow);
  }
  batch(hall);
  return back;
}
