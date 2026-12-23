// All dimensions are in local workshop units. Motion illustrates an active operation.
// The holding rack is passive, including overnight and between shifts.
const halfPi = Math.PI / 2;
const alongX = [0, 0, halfPi];
const alongZ = [halfPi, 0, 0];

function fan(kit, position, radius, overhead = false) {
  const { root, m, group, cyl, box, animate } = kit;
  const housing = group(root, position);
  if (overhead) housing.rotation.x = -halfPi;
  cyl(housing, radius, .065, m.steel, [0, 0, 0], alongZ, 32);
  cyl(housing, radius * .91, .075, m.black, [0, 0, .012], alongZ, 32);
  const rotor = group(housing, [0, 0, .065]);
  rotor.userData.dynamic = true;
  for (let i = 0; i < 6; i++) {
    const blade = group(rotor, [0, 0, 0]);
    blade.rotation.z = i * Math.PI / 3;
    box(blade, [radius * .32, radius * .71, .026], m.steel, [0, radius * .51, 0], [.3, 0, -.38]);
  }
  cyl(housing, radius * .2, .12, m.yellow, [0, 0, .063], alongZ);
  for (let i = -2; i <= 2; i++) {
    const y = i * radius * .33;
    box(housing, [2 * Math.sqrt(radius ** 2 - y ** 2), .012, .015], m.dark, [0, y, .13]);
  }
  animate((t, dt) => { rotor.rotation.z -= dt * 6; });
}

function controls(kit, x, y, z) {
  const { root, m, group, box, cyl } = kit;
  const panel = group(root, [x, y, z]);
  box(panel, [.37, .51, .12], m.dark, [0, 0, 0]);
  box(panel, [.284, .19, .016], m.screen, [0, .082, .065]);
  for (const dx of [-.094, 0, .094]) {
    cyl(panel, .037, .04, dx < 0 ? m.teal : dx > 0 ? m.red : m.yellow, [dx, -.11, .078], alongZ);
  }
}

function bench(kit, x, width, surface) {
  const { root, m, group, box, cyl } = kit;
  const base = group(root, [x, 0, 0]);
  const end = width / 2 - .14;
  for (const dx of [-end, end]) {
    for (const z of [-.59, .59]) {
      cyl(base, .085, .08, m.rubber, [dx, .04, z]);
      box(base, [.095, .84, .095], m.dark, [dx, .49, z]);
    }
  }
  box(base, [width - .18, .08, 1.34], m.dark, [0, .25, 0]);
  box(base, [width - .38, .58, 1.16], m.teal, [0, .57, 0]);
  for (const side of [-1, 1]) {
    const center = side * (width - .38) / 4;
    box(base, [width / 2 - .21, .54, .05], m.ivory, [center, .57, .605]);
    box(base, [.32, .044, .058], m.dark, [center, .74, .653]);
    for (let i = 0; i < 3; i++) box(base, [.43, .018, .024], m.dark, [center, .38 + .047 * i, .625]);
  }
  box(base, [width - .04, .08, 1.5], m.teal, [0, .87, 0]);
  box(base, [width, .09, 1.56], surface, [0, .955, 0]);
}

// A stock piece represents one unit. The design options select its silhouette.
// Dimensions here are illustrative and never enter the capacity calculation.
function worktop(kit,parent,width,thickness,depth,y,z=0,slot=0){
  const {m,box,cyl,load}=kit;
  const slab=box(parent,[width,thickness,depth],m.wood,[0,y,z]);
  const round=cyl(parent,1,thickness,m.wood,[0,y,z],undefined,40);
  round.visible=false;
  load(items=>{
    const item=items[slot],shape=item?.product_type==='dining_table'&&item.product_parameters?.top_shape;
    const curved=shape==='oval'||shape==='round';
    slab.visible=!!item&&!curved;
    round.visible=curved;
    round.scale.x=shape==='round'?depth/2:width/2;
    round.scale.z=depth/2;
  });
}

function preparation(kit) {
  const { root, m, box, cyl, pipe, group, part, animate } = kit;
  bench(kit, 0, 2.86, m.woodEdge);
  // Extraction hood, recessed task light and backsplash.
  box(root, [2.8, 1.05, .12], m.ivory, [0, 1.52, -.72]);
  for (const x of [-1.35, 1.35]) box(root, [.09, 1.15, .18], m.teal, [x, 1.56, -.68]);
  for (let i = 0; i < 7; i++) box(root, [2.36, .036, .034], m.dark, [0, 1.2 + .09 * i, -.646]);
  box(root, [2.87, .24, .73], m.ivory, [0, 2.06, -.47]);
  box(root, [2.88, .075, .05], m.teal, [0, 2.04, -.1]);
  box(root, [2.52, .038, .165], m.light, [0, 1.93, -.24]);
  pipe(root, [[-.8, 2.15, -.57], [-.8, 2.43, -.57], [-.53, 2.48, -.57], [.66, 2.48, -.57], [.91, 2.4, -.67], [.91, 2.16, -.68]], .11, m.steel);
  for (const x of [-.8, .91]) cyl(root, .15, .055, m.dark, [x, 2.2, -.6]);
  for (const [x, z, r, color] of [[1.12, .36, .201, m.teal], [1.15, -.17, .168, m.yellow], [-1.2, -.27, .123, m.blue]]) {
    const tin = group(root, [x, 1, z]);
    cyl(tin, r, 2 * r, m.steel, [0, r, 0], undefined, 24);
    cyl(tin, r + .003, 1.23 * r, color, [0, r * .95, 0], undefined, 24);
    cyl(tin, r * .86, .01, m.ivory, [0, r * 2, 0], undefined, 24);
    box(tin, [r, r * .59, .01], m.ivory, [0, r, r + .004]);
  }
  const panel = group(root, [-.14, 1, .1]);
  part(panel);
  worktop(kit,panel,1.8,.075,1.03,.0375);
  const spatula = group(root, [-.14, 1, .389]);
  spatula.userData.dynamic = true;
  box(spatula, [.22, .025, .36], m.steel, [0, .083, 0], [0, 0, .69]);
  cyl(spatula, .048, .33, m.yellow, [.19, .225, 0], [0, 0, -.88]);
  kit.state(status => {
    if (status !== 'active') spatula.position.set(-.14, status === 'paused' ? 1.077 : 1, .389);
  });
  animate(t => {
    const phase = t * 2.5;
    spatula.position.x = -.14 + Math.sin(phase) * .5;
    spatula.position.z = .17 + Math.sin(.5 * phase) * .23;
    spatula.position.y = 1.077 + .08 * Math.max(0, Math.cos(phase));
  });
}

function sanding(kit) {
  const { root, m, box, cyl, pipe, group, part, animate } = kit;
  bench(kit, -.5, 2.08, m.dark);
  for (let i = 0; i < 15; i++) box(root, [.083, .034, 1.38], m.steel, [-1.41 + i * .13, 1.01, 0]);
  // Separate dust extractor with lower drum, bag, retaining bands and blower.
  const extractor = group(root, [1.075, 0, -.15]);
  cyl(extractor, .47, .115, m.rubber, [0, .058, 0], undefined, 28);
  cyl(extractor, .392, .91, m.teal, [0, .55, 0], undefined, 28);
  cyl(extractor, .365, 1, m.ivory, [0, 1.68, 0], undefined, 28);
  cyl(extractor, .41, .21, m.dark, [0, 1.085, 0], undefined, 28);
  for (const y of [.16, .85, 1.21, 1.7, 2.175]) cyl(extractor, .41, .048, m.steel, [0, y, 0], undefined, 28);
  cyl(extractor, .28, .12, m.teal, [0, 2.25, 0]);
  controls(kit, 1.075, .56, .27);
  pipe(root, [[1.08, 1.05, -.47], [.98, 1.47, -.75], [.77, 2.08, -.73], [-.37, 2.08, -.73], [-.5, 1.81, -.64]], .097, m.dark);
  cyl(root, .125, .11, m.yellow, [-.5, 1.81, -.64]);
  const panel = group(root, [-.5, 1.03, 0]);
  part(panel);
  worktop(kit,panel,1.83,.085,1.2,.0425,.04);
  // The hose swivels around its coupling, keeping both ends attached.
  const swivel = group(root, [-.5, 1.03, -.64]);
  swivel.userData.dynamic = true;
  const hose = pipe(swivel, [[0, .78, 0], [0, .78, .42], [0, .41, .54], [0, .27, .71]], .05, m.rubber);
  const tool = group(swivel, [0, .085, .827]);
  const pad = group(tool, [0, .028, 0]);
  pad.userData.dynamic = true;
  cyl(pad, .172, .057, m.rubber, [0, 0, 0], undefined, 24);
  box(pad, [.025, .03, .35], m.yellow, [0, 0, 0]);
  cyl(tool, .158, .065, m.yellow, [0, .087, 0]);
  cyl(tool, .13, .145, m.dark, [0, .186, 0]);
  cyl(tool, .151, .064, m.teal, [0, .285, 0]);
  kit.state(status => {
    const onPanel = ['active', 'paused'].includes(status);
    tool.position.y = onPanel ? .085 : 0;
    hose.position.y = onPanel ? 0 : -.085;
    hose.scale.y = onPanel ? 1 : (.78 + .085) / .78;
    if (status !== 'active') swivel.rotation.y = .56;
  });
  animate((t, dt) => {
    swivel.rotation.y = .87 * Math.sin(1.7 * t);
    pad.rotation.y += dt * 14;
  });
}

function spraying(kit) {
  const { root, m, box, cyl, rod, pipe, group, part, animate } = kit;
  // Recessed filter wall and overspray grate surrounded by a folded steel enclosure.
  box(root, [3.1, .16, 2.06], m.dark, [0, .08, 0]);
  for (let i = 0; i < 12; i++) box(root, [2.66, .04, .088], m.steel, [0, .17, -.73 + .149 * i]);
  box(root, [3.08, 2.4, .16], m.ivory, [0, 1.32, -.96]);
  box(root, [2.46, 1.06, .035], m.dark, [0, .914, -.87]);
  for (let i = 0; i < 10; i++) box(root, [2.4, .072, .055], m.steel, [0, .45 + .104 * i, -.834], [.36, 0, 0]);
  for (const x of [-1.47, 1.47]) {
    box(root, [.142, 2.32, 1.59], m.ivory, [x, 1.32, -.07]);
    box(root, [.156, 2.32, .059], m.teal, [x, 1.32, .74]);
    box(root, [.078, 1.68, .06], m.light, [x * .942, 1.33, .544]);
    box(root, [.172, .356, .228], m.dark, [x * .905, .357, .842]);
  }
  box(root, [3.1, .195, .52], m.teal, [0, 2.45, .536]);
  box(root, [2.59, .04, .19], m.light, [0, 2.35, .516]);
  fan(kit, [0, 1.955, -.835], .444);
  controls(kit, 1.377, 1.71, .828);
  // Suspended workpiece in front of the filter wall.
  rod(root, [-1.4, 2.211, -.153], [1.4, 2.211, -.153], .029, m.steel);
  const front = group(root, [0, 1.048, -.153]);
  part(front);
  const slab=group(front,[0,0,0]);
  slab.rotation.x=halfPi;
  worktop(kit,slab,1.72,.066,.93,0);
  for (const x of [-.345,.345]){
    rod(front,[x,.284,0],[x,1.167,0],.014,m.dark);
    box(front,[.089,.079,.109],m.yellow,[x,.313,0]);
  }
  // Vertical slides on a horizontal carriage. The air hose follows the nozzle.
  for (const y of [.295, .445]) cyl(root, .034, 2.67, m.steel, [0, y, .842], alongX);
  const dolly = group(root, [-.98, .37, .84]);
  dolly.userData.dynamic = true;
  box(dolly, [.34, .26, .257], m.teal, [0, 0, 0]);
  for (const x of [-.067, .067]) cyl(dolly, .024, 1.36, m.steel, [x, .667, 0]);
  box(dolly, [.232, .067, .159], m.yellow, [0, 1.36, 0]);
  const gun = group(dolly, [0, .55, 0]);
  box(gun, [.233, .18, .242], m.dark, [0, 0, 0]);
  cyl(gun, .066, .324, m.yellow, [0, .013, -.263], alongZ);
  cyl(gun, .043, .133, m.steel, [0, .013, -.472], alongZ);
  cyl(gun, .09, .197, m.ivory, [0, .167, -.26]);
  cyl(gun, .097, .031, m.dark, [0, .265, -.26]);
  const hose = pipe(dolly, [[.101, 0, 0], [.28, 0, .03], [.295, .448, .045], [.109, .55, 0]], .021, m.rubber);
  const mist=group(gun,[0,.013,-.529]);
  const spray=kit.basic(0xf7f5eb,{transparent:true,opacity:.46,depthWrite:false});
  const dots=Array.from({length:28},()=>cyl(mist,.009,.015,spray,[0,0,0],alongZ,5));
  kit.state(status => {
    mist.visible=status==='active';
    if (status === 'active') return;
    dolly.position.x = -.98;
    gun.position.y = .55;
    hose.scale.y = 1;
  });
  animate(t => {
    dots.forEach((dot,i)=>{
      const f=(i*.133+t*2.9)%1,theta=i*2.4;
      dot.position.set(.118*f*Math.cos(theta),.128*f*Math.sin(theta),-.423*f);
    });
    dolly.position.x = .655 * Math.sin(t * 1.75);
    gun.position.y = .68 + .272 * Math.cos(t * .4375);
    hose.scale.y = gun.position.y / .55;
  });
}

function dryingTunnel(kit) {
  const { root, m, box, cyl, group, part } = kit;
  box(root, [2.87, .26, 1.68], m.dark, [0, .13, -.22]);
  box(root, [2.743, 1.924, .12], m.dark, [0, 1.19, -.982]);
  for (let i = 0; i < 7; i++) box(root, [1.988, .088, .075], m.steel, [0, .579 + i * .173, -.899]);
  for (const x of [-1.213, 1.213]) {
    box(root, [.395, 1.934, 1.669], m.ivory, [x, 1.187, -.204]);
    box(root, [.381, 1.771, .073], m.teal, [x, 1.155, .636]);
    box(root, [.128, 1.441, .108], m.yellow, [x * .893, 1.073, .678]);
    for (let i = 0; i < 6; i++) box(root, [.951, .038, .028], m.dark, [x * 1.166, .65 + i * .159, -.206], [0, halfPi, 0]);
  }
  box(root, [2.838, .436, 1.72], m.ivory, [0, 1.992, -.199]);
  box(root, [2.117, .128, .116], m.yellow, [0, 1.789, .661]);
  for (let i = 0; i < 9; i++) box(root, [.109, .133, .02], m.dark, [-.911 + i * .223, 1.79, .721], [0, 0, .48]);
  box(root, [1.836, .048, .06], m.light, [0, 1.746, .311]);
  for (const x of [-.683, .683]) fan(kit, [x, 2.243, -.2], .561, true);
  controls(kit, 1.26, 1.406, .762);
  for (const x of [-.998, .998]) {
    box(root, [.082, .097, 1.918], m.dark, [x, .327, .211]);
    box(root, [.091, .329, .094], m.steel, [x, .166, 1.08]);
  }
  for (let i = 0; i < 11; i++) cyl(root, .054, 1.93, m.steel, [0, .351, -.697 + .178 * i], alongX);
  const load = group(root, [0, .405, .034]);
  part(load);
  for (const x of [-.731, .731]) box(load, [.068, 1.166, .944], m.dark, [x, .585, 0]);
  for (let i = 0; i < 5; i++) {
    box(load, [1.611, .042, 1.125], m.steel, [0, .093 + i * .231, 0]);
    box(load, [1.381, .072, .971], m.woodEdge, [0, .151 + i * .231, .087]);
  }
}

function holdingRack(kit) {
  const { root, m, group, box, cyl, rod, part } = kit;
  for (const x of [-1.136, 1.136]) {
    box(root, [.131, .12, 1.838], m.teal, [x, .324, 0]);
    box(root, [.091, 2.036, .091], m.teal, [x, 1.371, -.743]);
    rod(root, [x, .391, -.43], [x, .814, -.72], .04, m.steel);
    for (const z of [-.714, .714]) {
      cyl(root, .109, .083, m.rubber, [x, .11, z], alongX);
      cyl(root, .05, .101, m.steel, [x, .11, z], alongX);
      box(root, [.12, .115, .155], m.steel, [x, .211, z]);
    }
    box(root, [.141, .124, .1], m.yellow, [x, .324, .9]);
    rod(root, [x, .373, -.75], [-x, 2.324, -.75], .023, m.steel);
  }
  for (const y of [.319, 2.344]) box(root, [2.369, .096, .1], m.teal, [0, y, -.744]);
  const stock = group(root, [0, 0, 0]);
  part(stock);
  for (let i = 0; i < 7; i++) {
    const y = .491 + i * .29;
    for (const x of [-1.136, 1.136]) {
      box(root, [.066, .062, 1.498], m.steel, [x, y, .023]);
      box(root, [.081, .075, .071], m.yellow, [x, y, .777]);
    }
    box(root,[2.32,.035,1.27],m.steel,[0,y,.022]);
    worktop(kit,stock,2.75,.074,1.18,y+.056,0,i);
  }
}

function packing(kit) {
  const { root, m, box, cyl, group, part, animate } = kit;
  for (const x of [-1.323, 1.323]) {
    for (const z of [-.492, .492]) {
      box(root, [.088, .702, .088], m.dark, [x, .371, z]);
      cyl(root, .085, .054, m.rubber, [x, .027, z]);
    }
    box(root, [.074, .074, 1.038], m.steel, [x, .273, 0]);
  }
  for (const z of [-.552, .552]) box(root, [3.13, .153, .079], m.teal, [0, .735, z]);
  for (let i = 0; i < 20; i++) cyl(root, .062, 1.048, m.steel, [-1.476 + i * .155, .768, 0], alongZ);
  // Strapping head with a supply reel under the conveyor.
  box(root, [1.087, .737, .961], m.ivory, [0, .384, -.017]);
  cyl(root, .287, .133, m.dark, [0, .356, .496], alongZ, 24);
  cyl(root, .218, .147, m.teal, [0, .356, .497], alongZ, 24);
  cyl(root, .083, .179, m.steel, [0, .356, .501], alongZ);
  for (const z of [-.638, .638]) {
    box(root, [.212, 1.366, .135], m.yellow, [0, 1.357, z]);
    box(root, [.086, 1.321, .076], m.dark, [0, 1.37, z * .913]);
  }
  box(root, [.217, .156, 1.42], m.yellow, [0, 2.064, 0]);
  box(root, [.247, .186, .408], m.dark, [0, 1.955, 0]);
  controls(kit, 0, 1.01, .758);
  const parcel = group(root, [.756, .83, 0]);
  part(parcel);
  box(parcel, [1.039, .781, .82], m.cardboard, [0, .39, 0]);
  box(parcel, [1.041, .015, .133], m.tape, [0, .782, 0]);
  for (const x of [-.52, .52]) box(parcel, [.012, .17, .133], m.tape, [x, .7, 0]);
  box(parcel, [.278, .194, .012], m.ivory, [.294, .526, .412]);
  for (let i = 0; i < 7; i++) box(parcel, [i % 2 ? .011 : .021, .108, .013], m.black, [.191 + i * .032, .539, .418]);
  const strap = group(parcel, [0, 0, 0]);
  box(strap, [.047, .017, .835], m.teal, [0, .794, 0]);
  for (const z of [-.412, .412]) box(strap, [.047, .796, .012], m.teal, [0, .397, z]);
  kit.state(status => {
    if (status === 'active') return;
    parcel.position.x = status === 'completed' ? .756 : 0;
    strap.visible = status === 'completed';
  });
  animate(t => {
    const cycle = (t % 4) / 4;
    // Feed, strap at the arch, then dispatch.
    parcel.position.x = 2.5 * (Math.min(0, cycle - .325) + Math.max(0, cycle - .675));
    strap.visible = cycle >= .536;
  });
}

const models = { puttying: preparation, sanding, spray_gun: spraying, tunnel: dryingTunnel, rack: holdingRack, packing };

export function buildFinishing(id, kit) {
  models[id](kit);
}
