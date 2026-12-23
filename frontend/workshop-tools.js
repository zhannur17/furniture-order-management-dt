// The device IDs match the workshop profile. Geometry and tool cycles are illustrative.
const HALF_PI = Math.PI / 2;
const X = [0, 0, HALF_PI];
const Z = [HALF_PI, 0, 0];
const sides = [-1, 1];

// Keep the whole moving assembly, including its children, out of static batching.
function moving(object) {
  object.userData.dynamic = true;
  return object;
}

function stock({ root, group, part }, position) {
  const piece = moving(group(root, position));
  part(piece);
  return piece;
}

function cabinet({ root, m, box, cyl }, width, height, depth) {
  for (const x of sides) for (const z of sides) {
    const foot = [x * (width / 2 - .1), .045, z * (depth / 2 - .1)];
    cyl(root, .08, .09, m.rubber, foot);
  }
  box(root, [width, .14, depth], m.dark, [0, .15, 0]);
  box(root, [width - .08, height - .22, depth - .08], m.ivory, [0, height / 2 + .11, 0]);
  const front = depth / 2 - .03;
  box(root, [width * .56, height - .35, .036], m.teal, [-width * .15, height / 2 + .11, front]);
  for (let i = 0; i < 5; i++) {
    box(root, [width * .16, .018, .04], m.dark, [width * .29, .34 + i * .051, front]);
  }
}

function panel({ root, group, box, cyl, m }, position) {
  const g = group(root, position);
  g.rotation.x = -.24;
  box(g, [.39, .36, .17], m.dark, [0, 0, 0]);
  box(g, [.33, .16, .016], m.screen, [0, .061, .09]);
  for (const x of sides) cyl(g, .032, .026, x < 0 ? m.light : m.yellow, [x * .056 - .067, -.088, .098], Z);
  cyl(g, .058, .046, m.yellow, [.107, -.083, .098], Z);
  cyl(g, .041, .072, m.red, [.107, -.083, .127], Z);
}

function wheel({ root, group, cyl, rod, m }, position) {
  const g = group(root, position);
  cyl(g, .045, .15, m.steel, [0, 0, -.045], Z);
  cyl(g, .165, .037, m.dark, [0, 0, .018], Z, 28);
  cyl(g, .132, .015, m.steel, [0, 0, .044], Z, 28);
  cyl(g, .04, .046, m.rubber, [0, 0, .054], Z);
  rod(g, [.12, 0, .05], [.12, 0, .16], .028, m.rubber);
}

// Disc, teeth, relief slots and arbor rotate together around the spindle.
function circularBlade({ cyl, box, m }, mount, radius) {
  const blade = cyl(mount, radius, .027, m.steel, [0, 0, 0], X, 40);
  for (let i = 0; i < 20; i++) {
    const angle = i * Math.PI / 10;
    const x = Math.cos(angle), z = Math.sin(angle);
    box(blade, [.045, .032, .039], m.ivory, [radius * x, 0, radius * z], [0, .38 - angle, 0]);
    if (!(i % 5)) box(blade, [.095, .028, .014], m.dark, [.73 * radius * x, 0, .73 * radius * z], [0, -angle, 0]);
  }
  cyl(blade, .072, .11, m.dark, [0, 0, 0]);
  cyl(blade, .043, .14, m.steel, [0, 0, 0], undefined, 6);
}

function bandSaw(kit) {
  const { root, m, group, box, cyl, pipe, animate } = kit;
  box(root, [1.62, .14, 1.05], m.dark, [.09, .07, -.05]);
  box(root, [1.2, .87, .65], m.teal, [.065, .57, -.08]);
  box(root, [.33, 1.83, .51], m.teal, [.48, 1.47, -.07]);
  box(root, [.085, 1.07, .29], m.dark, [.67, 1.58, -.13]);
  // Enclosed flywheels, inspection covers and quarter-turn catches.
  for (const y of [.57, 2.12]) {
    cyl(root, .47, .57, m.teal, [-.094, y, -.055], Z, 36);
    cyl(root, .446, .067, m.ivory, [-.094, y, .258], Z, 36);
    cyl(root, .126, .031, m.dark, [-.094, y, .304], Z);
    cyl(root, .076, .035, m.steel, [-.094, y, .325], Z);
    box(root, [.068, .18, .073], m.rubber, [.244, y, .31]);
    for (let i = -1; i <= 1; i++) box(root, [.139, .018, .01], m.dark, [-.352, y + i * .057, .293]);
  }
  cyl(root, .233, .47, m.dark, [.861, .46, -.128], X);
  for (let i = 0; i < 5; i++) cyl(root, .248, .028, m.steel, [.759 + i * .06, .46, -.128], X);
  pipe(root, [[.3, .37, -.34], [.6, .4, -.8], [1.21, .75, -.86], [1.26, 1.45, -.86]], .091, m.dark);
  cyl(root, .113, .09, m.steel, [1.26, 1.45, -.86]);
  box(root, [1.76, .097, 1.33], m.steel, [-.61, 1.09, 0]);
  box(root, [1.76, .07, .049], m.yellow, [-.61, 1.073, .685]);
  box(root, [.072, .153, 1.35], m.dark, [-1.113, 1.21, 0]);
  box(root, [.178, .118, .12], m.teal, [-1.113, 1.087, .747]);
  box(root, [.016, .78, .039], m.steel, [-.511, 1.395, 0]);
  box(root, [.14, .421, .168], m.yellow, [-.511, 1.646, 0]);
  cyl(root, .061, .191, m.dark, [-.511, 1.431, .014], Z);
  panel(kit, [.63, 1.51, .295]);

  const board = stock(kit, [-.692, 1.188, 0]);
  box(board, [.76, .099, 1.23], m.wood, [0, 0, 0]);
  box(board, [.006, .003, 1.23], m.woodEdge, [.181, .05, 0]);
  const guide = moving(group(root, [-.511, 1.431, .122]));
  box(guide, [.085, .019, .01], m.steel, [0, 0, 0]);
  animate((t, dt) => {
    board.position.z = .5 * Math.cos(t * 1.1);
    guide.rotation.z -= dt * 7;
  });
}

function tableSaw(kit) {
  const { root, m, group, box, cyl, pipe, animate } = kit;
  cabinet(kit, 1.91, .985, 1.29);
  wheel(kit, [-.28, .611, .747]);
  box(root, [2.71, .132, 1.64], m.steel, [0, 1.051, 0]);
  box(root, [2.77, .065, .05], m.dark, [0, 1.044, .836]);
  box(root, [.166, .012, .899], m.black, [-.107, 1.118, 0]);
  box(root, [.117, .148, 1.77], m.teal, [.594, 1.192, 0]);
  box(root, [.268, .137, .143], m.yellow, [.594, 1.076, .925]);
  for (const x of [-1.248, -.902, .931, 1.16]) box(root, [.027, .009, 1.62], m.dark, [x, 1.116, 0]);
  const spindle = moving(group(root, [-.107, .988, 0]));
  circularBlade(kit, spindle, .36);
  // Riving knife, extraction hood and articulated dust pipe.
  box(root, [.022, .266, .046], m.steel, [-.107, 1.231, -.411]);
  box(root, [.191, .121, .844], m.yellow, [-.107, 1.4, -.028]);
  pipe(root, [[-.107, 1.439, -.206], [-.107, 1.791, -.307], [.15, 1.94, -.54],
    [1.1, 1.94, -.716], [1.343, 1.644, -.721], [1.343, .528, -.721], [.92, .342, -.467]], .081, m.dark);
  for (const x of [.369, .901]) cyl(root, .09, .061, m.steel, [x, 1.94, -.54 - (x - .15) * .185], X);
  cyl(root, .047, .632, m.steel, [1.233, 1.109, .794]);
  panel(kit, [1.233, 1.44, .794]);
  const panelStock = stock(kit, [-.212, 1.17, 0]);
  box(panelStock, [1.438, .084, 1.172], m.wood, [0, 0, 0]);
  box(panelStock, [.008, .004, 1.172], m.woodEdge, [.105, .043, 0]);
  animate((t, dt) => {
    spindle.rotation.x -= 8 * dt;
    panelStock.position.z = .489 * Math.cos(t * 1.27);
  });
}

function miterSaw(kit) {
  const { root, m, group, box, cyl, rod, pipe, animate } = kit;
  for (const sign of sides) {
    const x = .65 * sign;
    for (const z of [-.28, .28]) {
      rod(root, [x, .813, z], [1.03 * sign, .057, z * 1.67], .062, m.dark);
      cyl(root, .085, .082, m.rubber, [1.03 * sign, .041, z * 1.67]);
    }
    box(root, [.8, .097, .092], m.steel, [1.16 * sign, .735, 0]);
    box(root, [.096, .21, .5], m.yellow, [1.404 * sign, .838, 0]);
    cyl(root, .056, .664, m.steel, [1.404 * sign, .967, 0], Z);
    box(root, [.672, .174, .068], m.steel, [sign * .56 - .13, 1.095, -.21]);
  }
  box(root, [1.859, .125, .835], m.dark, [0, .79, 0]);
  box(root, [1.651, .147, .848], m.teal, [0, .924, 0]);
  cyl(root, .493, .081, m.steel, [-.13, .982, .012], undefined, 40);
  box(root, [.113, .098, .625], m.yellow, [-.13, .957, .513]);
  cyl(root, .06, .206, m.rubber, [-.13, .956, .921], Z);
  cyl(root, .135, .47, m.teal, [-.13, 1.212, -.409]);
  cyl(root, .138, .432, m.dark, [-.13, 1.43, -.409], X);

  const arm = moving(group(root, [-.13, 1.43, -.409]));
  box(arm, [.176, .19, .624], m.teal, [0, .051, .25]);
  const spindle = group(arm, [0, .077, .55]);
  circularBlade(kit, spindle, .378);
  // A segmented safety shroud follows the upper arc of the blade.
  for (let i = -3; i <= 3; i++) {
    const a = i * .432;
    box(arm, [.165, .139, .196], m.yellow, [0, .077 + Math.cos(a) * .378, .55 + Math.sin(a) * .378], [a, 0, 0]);
  }
  cyl(arm, .137, .409, m.teal, [.283, .077, .55], X);
  for (let i = 0; i < 4; i++) cyl(arm, .144, .017, m.dark, [.341 + i * .036, .077, .55], X);
  pipe(arm, [[0, .38, .423], [0, .558, .547], [0, .528, .919], [0, .282, .87]], .044, m.dark);
  box(arm, [.085, .045, .127], m.red, [0, .494, .784]);
  cyl(arm, .085, .26, m.steel, [0, .148, .017], [1.89, 0, 0]);
  cyl(arm, .133, .42, m.rubber, [0, .25, -.285], [1.89, 0, 0]);
  const timber = stock(kit, [0, 1.082, .014]);
  box(timber, [3.024, .118, .364], m.wood, [0, 0, 0]);
  animate((t, dt) => {
    arm.rotation.x = -.21 + .46 * (.5 + .5 * Math.cos(t * 1.74));
    spindle.rotation.x -= 8 * dt;
  });
}

function planer(kit) {
  const { root, m, group, box, cyl, pipe, animate } = kit;
  cabinet(kit, 1.74, .912, 1.42);
  wheel(kit, [-.265, .533, .812]);
  box(root, [1.63, .114, 1.32], m.steel, [0, .969, 0]);
  const rollers = [];
  for (const sign of sides) {
    for (const z of [-.485, .485]) box(root, [.764, .113, .064], m.dark, [sign * 1.182, .951, z]);
    for (let i = 0; i < 4; i++) {
      const roll = moving(group(root, [sign * (.901 + .183 * i), .948, 0]));
      cyl(roll, .078, .894, m.steel, [0, 0, 0], Z);
      cyl(roll, .047, 1.077, m.dark, [0, 0, 0], Z);
      box(roll, [.055, .011, .018], m.ivory, [0, 0, .542]);
      rollers.push(roll);
    }
    box(root, [.228, .859, .214], m.teal, [sign * .627, 1.345, .577]);
    box(root, [.228, .859, .214], m.teal, [sign * .627, 1.345, -.577]);
    cyl(root, .055, .652, m.steel, [sign * .632, 1.484, .709]);
  }
  box(root, [1.387, .377, 1.113], m.dark, [0, 1.369, 0]);
  box(root, [1.57, .301, 1.215], m.ivory, [0, 1.708, 0]);
  box(root, [1.585, .097, 1.248], m.yellow, [0, 1.55, 0]);
  for (let i = -2; i <= 2; i++) box(root, [.026, .127, .014], m.dark, [-.252 + i * .061, 1.708, .61]);
  panel(kit, [.23, 1.692, .659]);
  box(root, [.854, .124, .738], m.teal, [0, 1.917, -.17]);
  pipe(root, [[0, 1.978, -.17], [0, 2.299, -.25], [.223, 2.398, -.601],
    [.836, 2.392, -.875], [1.044, 2.15, -.908], [1.044, .29, -.908]], .139, m.steel);
  for (const y of [.392, 1.723, 2.039]) cyl(root, .155, .073, m.dark, [1.044, y, -.908]);
  const timber = stock(kit, [0, 1.08, 0]);
  box(timber, [2.293, .107, .719], m.wood, [0, 0, 0]);
  animate((t, dt) => {
    timber.position.x = -.417 * Math.cos(t * 1.31);
    for (const roll of rollers) roll.rotation.z -= 7 * Math.sin(t * 1.31) * dt;
  });
}

function assemblyBench(kit, second) {
  const { root, m, group, box, cyl, pipe, animate } = kit;
  const enamel = second ? m.blue : m.teal;
  for (const sign of sides) {
    const x = 1.234 * sign;
    for (const z of [-.587, .587]) {
      box(root, [.108, .925, .108], enamel, [x, .503, z]);
      cyl(root, .081, .069, m.rubber, [x, .035, z]);
    }
    box(root, [.096, 1.454, .096], m.dark, [x, 1.712, -.639]);
    box(root, [.107, .107, 1.12], m.dark, [x, 2.384, -.155]);
    box(root, [.102, .064, .62], m.steel, [x, 2.174, -.425], [-.731, 0, 0]);
  }
  box(root, [2.55, .067, 1.164], m.dark, [0, .231, 0]);
  box(root, [2.67, .15, 1.368], enamel, [0, .851, 0]);
  box(root, [2.883, .112, 1.52], m.woodEdge, [0, .988, 0]);
  for (const x of [-.712, 0, .712]) {
    box(root, [.668, .362, 1.007], m.ivory, [x, .635, .076]);
    box(root, [.264, .045, .082], m.dark, [x, .718, .612]);
  }
  box(root, [2.65, .098, .127], m.yellow, [0, 2.388, .329]);
  box(root, [2.45, .067, .102], m.light, [0, 2.334, -.494]);
  box(root, [2.45, .123, .157], m.dark, [0, 2.402, -.494]);
  for (const sign of sides) {
    const x = 1.04 * sign;
    box(root, [.062, .051, 1.274], m.steel, [x, 1.067, -.005]);
    for (const z of [-.375, .375]) {
      box(root, [.173, .119, .13], m.dark, [x, 1.141, z]);
      cyl(root, .025, .29, m.steel, [x, 1.19, z]);
      box(root, [.271, .058, .072], m.yellow, [x - sign * .062, 1.264, z]);
      cyl(root, .034, .11, m.rubber, [x - sign * .174, 1.18, z]);
    }
  }
  const work = stock(kit, [0, 1.044, 0]);
  for (const sign of sides) {
    box(work, [1.772, .081, .192], m.wood, [0, .04, .363 * sign]);
    box(work, [.156, .069, .968], m.woodEdge, [.712 * sign, .115, 0]);
    if (second) box(work, [.092, .464, .864], m.wood, [.387 * sign, .313, 0]);
  }
  if (second) box(work, [.864, .062, .78], m.woodEdge, [0, .576, 0]);
  // Carriage, pneumatic spring balancer, driver, handle and angled magazine.
  const trolley = moving(group(root, [0, 2.387, .329]));
  box(trolley, [.218, .161, .186], m.steel, [0, 0, 0]);
  cyl(trolley, .095, .118, m.dark, [0, -.102, 0], Z);
  const drop = second ? .502 : .96;
  const mount = group(trolley, [0, 0, 0]);
  mount.rotation.y = HALF_PI;
  const driver = group(mount, [0, -drop, 0]);
  cyl(driver, .022, drop - .072, m.steel, [0, drop / 2 + .039, 0]);
  cyl(driver, .081, .235, enamel, [0, .038, 0]);
  cyl(driver, .093, .059, m.yellow, [0, .168, 0]);
  cyl(driver, .035, .156, m.steel, [0, -.137, 0]);
  box(driver, [.292, .072, .072], m.rubber, [.164, .079, 0]);
  box(driver, [.374, .081, .06], m.dark, [.172, -.068, 0], [0, 0, .418]);
  pipe(mount, [[.036, -.114, 0], [.23, -.102, 0], [.449, -drop * .571, .02], [.317, -drop + .08, 0]], .017, m.dark);
  animate(t => {
    // Dwell at each joint while the gun fires and retracts.
    const swing = Math.cos(t * 2.3);
    trolley.position.x = (second ? .377 : .712) * Math.max(-1, Math.min(1, swing * 1.39));
    driver.position.y = -drop - .021 * Math.pow(swing, 24);
  });
}

export function buildTool(id, kit) {
  switch (id) {
    case 'band_saw': return bandSaw(kit);
    case 'table_saw': return tableSaw(kit);
    case 'miter_saw': return miterSaw(kit);
    case 'planer': return planer(kit);
    case 'nail_gun_1':
    case 'nail_gun_2': return assemblyBench(kit, id === 'nail_gun_2');
  }
}
