import * as THREE from 'three';

/**
 * Procedural 1946 gouache-style canvas textures (zero external asset requests)
 */
function makeStoneWallTexture() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 128;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#5c493b'; // mortar
  ctx.fillRect(0, 0, 256, 128);

  const palette = ['#9d836b', '#8e735c', '#ab9178', '#7f6753', '#b39980'];
  const rows = 5;
  const rowH = 128 / rows;
  for (let r = 0; r < rows; r++) {
    let x = (r % 2) * -18;
    while (x < 256) {
      const w = 28 + ((r * 17 + Math.abs(x) * 7) % 24);
      ctx.fillStyle = palette[(r * 3 + Math.abs(x)) % palette.length];
      ctx.fillRect(x + 2, r * rowH + 2, w - 3, rowH - 3);
      // Warm sunlit top highlight
      ctx.fillStyle = 'rgba(255,244,220,0.16)';
      ctx.fillRect(x + 2, r * rowH + 2, w - 3, 3);
      x += w;
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.repeat.set(16, 1.4);
  return tex;
}

function makeWoodPlankTexture() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#9f774d';
  ctx.fillRect(0, 0, 256, 256);

  const planks = 12;
  const ph = 256 / planks;
  for (let i = 0; i < planks; i++) {
    const shade = 0.88 + ((i * 37) % 24) * 0.01;
    ctx.fillStyle = `rgb(${Math.round(176 * shade)}, ${Math.round(134 * shade)}, ${Math.round(90 * shade)})`;
    ctx.fillRect(0, i * ph + 1, 256, ph - 2);
    ctx.fillStyle = '#5e4026';
    ctx.fillRect(0, i * ph, 256, 2);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.repeat.set(6, 2);
  return tex;
}

function makeGrassTexture() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#4c7c40';
  ctx.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 650; i++) {
    const x = (i * 73) % 256;
    const y = (i * 137) % 256;
    ctx.fillStyle = i % 2 === 0 ? 'rgba(110,158,76,0.28)' : 'rgba(42,84,38,0.25)';
    ctx.fillRect(x, y, 6, 4);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.repeat.set(14, 14);
  return tex;
}

/**
 * Guaranteed collision-free 1946 Tropical Cove:
 * - Aircraft docked at (0, 0.15, 0), port wingtip reaches x = -27.0m.
 * - Seawall & solid island terrace sit strictly at x <= -33.5m (>= 6.5m clearance from wingtip!).
 * - All palms, lamps & café umbrellas are placed mathematically INSIDE the solid land polygon (0 items in water).
 * - Long wooden boarding pier connects shore (-33.5m) straight to the aircraft port boarding ladder (-4.1m, z=-3.8m)
 *   sitting cleanly at y = 0.56m right beneath the deployed ladder treads!
 */
export function createTropicalCove(scene) {
  const cove = new THREE.Group();
  cove.name = 'TropicalCove1946';

  const swayPalms = [];
  const lampBulbs = [];
  const lampLights = [];
  const sailboats = [];
  const clouds = [];

  const matWoodDark = new THREE.MeshStandardMaterial({ color: '#614025', roughness: 0.9 });
  const matWoodPlank = new THREE.MeshStandardMaterial({ map: makeWoodPlankTexture(), roughness: 0.82 });
  const matStone = new THREE.MeshStandardMaterial({ map: makeStoneWallTexture(), roughness: 0.9 });
  const matStoneTop = new THREE.MeshStandardMaterial({ color: '#c4ab91', roughness: 0.84 });
  const matPromenade = new THREE.MeshStandardMaterial({ color: '#d7c29f', roughness: 0.92 });
  const matGrass = new THREE.MeshStandardMaterial({ map: makeGrassTexture(), roughness: 0.92 });
  const matFoliageRed = new THREE.MeshStandardMaterial({ color: '#c93822', roughness: 0.8 });
  const matFoliageLeaf = new THREE.MeshStandardMaterial({ color: '#2b5e2d', roughness: 0.85 });
  const matPalmTrunk = new THREE.MeshStandardMaterial({ color: '#6e5239', roughness: 0.92 });
  const matPalmLeaf = new THREE.MeshStandardMaterial({
    color: '#2c6833',
    roughness: 0.74,
    side: THREE.DoubleSide,
  });
  const matChrome = new THREE.MeshStandardMaterial({ color: '#cfd6dc', metalness: 0.72, roughness: 0.28 });
  const matWhite = new THREE.MeshStandardMaterial({ color: '#f4efe2', roughness: 0.74 });
  const matRed = new THREE.MeshStandardMaterial({ color: '#c63524', roughness: 0.72 });
  const matGreen = new THREE.MeshStandardMaterial({ color: '#2f6a3f', roughness: 0.78 });
  const matRope = new THREE.MeshStandardMaterial({ color: '#c7b089', roughness: 0.95 });
  const matIsland = new THREE.MeshStandardMaterial({ color: '#397358', roughness: 0.94 });
  const matIslandFar = new THREE.MeshStandardMaterial({ color: '#589084', roughness: 0.96 });

  // Helper: shoreline X edge as a gentle curve always strictly <= -33.5m
  // Closest point is at z = -8 where x = -33.5m; curves gracefully further west at north/south ends.
  function shoreEdgeX(z) {
    const dz = z + 8;
    return -33.5 - Math.min(28, (dz * dz) * 0.0028);
  }

  // =========================================================================
  // 1. SOLID ISLAND TERRACE, PROMENADE & CURVED STONE SEAWALL (x <= -33.5m)
  // =========================================================================
  const shoreGroup = new THREE.Group();
  shoreGroup.name = 'WaterfrontPromenade';

  // Extrude exact land polygon matching shoreEdgeX(z) so NOTHING ever floats in water!
  const landShape = new THREE.Shape();
  const zMin = -92;
  const zMax = 76;
  const steps = 36;
  // Shape lives in (x, y) where y maps to -z after rotateX(-PI/2) -> so shapeY = -z
  landShape.moveTo(-165, -zMin);
  for (let i = 0; i <= steps; i++) {
    const z = zMin + (i / steps) * (zMax - zMin);
    landShape.lineTo(shoreEdgeX(z), -z);
  }
  landShape.lineTo(-165, -zMax);
  landShape.closePath();

  const landGeo = new THREE.ExtrudeGeometry(landShape, { depth: 3.4, bevelEnabled: false });
  landGeo.rotateX(-Math.PI / 2);
  const landMesh = new THREE.Mesh(landGeo, matPromenade);
  landMesh.position.y = -1.6; // Top surface cleanly at y = +1.8m above sea
  landMesh.receiveShadow = true;
  shoreGroup.add(landMesh);

  // Inner lush grass lawn inset 4.2m behind the stone promenade walkway
  const grassShape = new THREE.Shape();
  grassShape.moveTo(-164, -(zMin + 2));
  for (let i = 0; i <= steps; i++) {
    const z = zMin + 2 + (i / steps) * (zMax - zMin - 4);
    grassShape.lineTo(shoreEdgeX(z) - 4.4, -z);
  }
  grassShape.lineTo(-164, -(zMax - 2));
  grassShape.closePath();

  const grassGeo = new THREE.ExtrudeGeometry(grassShape, { depth: 0.16, bevelEnabled: false });
  grassGeo.rotateX(-Math.PI / 2);
  const grassMesh = new THREE.Mesh(grassGeo, matGrass);
  grassMesh.position.y = 1.72; // Top at y = +1.88m
  grassMesh.receiveShadow = true;
  shoreGroup.add(grassMesh);

  // Textured rustic stone seawall hugging shoreEdgeX(z) exactly
  const wallSteps = 26;
  for (let i = 0; i < wallSteps; i++) {
    const z0 = -64 + (i / wallSteps) * 116;
    const z1 = -64 + ((i + 1) / wallSteps) * 116;
    const x0 = shoreEdgeX(z0);
    const x1 = shoreEdgeX(z1);
    const mx = (x0 + x1) * 0.5;
    const mz = (z0 + z1) * 0.5;
    const segLen = Math.hypot(x1 - x0, z1 - z0) + 0.25;
    const ang = Math.atan2(x1 - x0, z1 - z0);

    // Leave a clean 4.6m opening right where the wooden pier stairs meet the promenade (z ~ -3.8)
    if (mz > -6.1 && mz < -1.5) continue;

    const wall = new THREE.Mesh(new THREE.BoxGeometry(1.15, 2.35, segLen), matStone);
    wall.position.set(mx + 0.25, 1.35, mz);
    wall.rotation.y = ang;
    wall.castShadow = true;
    wall.receiveShadow = true;
    shoreGroup.add(wall);

    const cap = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.22, segLen + 0.05), matStoneTop);
    cap.position.set(mx + 0.25, 2.6, mz);
    cap.rotation.y = ang;
    cap.receiveShadow = true;
    shoreGroup.add(cap);

    // Natural clustered bougainvillea draping over select wall sections (NOT giant smooth balls!)
    if (i % 3 === 1 && mz > -42 && mz < 24) {
      const vine = new THREE.Group();
      vine.position.set(mx + 0.82, 2.52, mz);
      vine.rotation.y = ang;
      for (let b = 0; b < 7; b++) {
        const bl = new THREE.Mesh(
          new THREE.DodecahedronGeometry(0.32 + (b % 3) * 0.12, 0),
          b % 3 === 0 ? matFoliageLeaf : matFoliageRed
        );
        bl.position.set((b % 2) * 0.16, -0.18 * (b % 4), (b - 3) * 0.45);
        bl.scale.set(0.85, 0.72, 1.15);
        vine.add(bl);
      }
      shoreGroup.add(vine);
    }
  }

  cove.add(shoreGroup);

  // =========================================================================
  // 2. LONG WOODEN BOARDING PIER (Connects x = -33.5m shore to ladder at x = -4.2m)
  //    Sits cleanly at y = +0.58m right under the deployed Boarding_Ramp!
  //    Positioned at z = -3.8m (clear of the port float at z ~ +1..+5 and well below wing at y=5.5m)
  // =========================================================================
  const pierGroup = new THREE.Group();
  pierGroup.name = 'BoardingPier';

  // Main pier walkway from x = -4.25 to x = -33.8 (length 29.55m, width 3.6m)
  const pierLen = 29.6;
  const pierCenterX = -4.25 - pierLen * 0.5;
  const pierDeck = new THREE.Mesh(new THREE.BoxGeometry(pierLen, 0.24, 3.6), matWoodPlank);
  pierDeck.position.set(pierCenterX, 0.56, -3.8);
  pierDeck.castShadow = true;
  pierDeck.receiveShadow = true;
  pierGroup.add(pierDeck);

  // Wider boarding platform pad right under the aircraft boarding door & ladder
  const padMesh = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.26, 5.4), matWoodPlank);
  padMesh.position.set(-6.4, 0.57, -3.8);
  padMesh.castShadow = true;
  padMesh.receiveShadow = true;
  pierGroup.add(padMesh);

  // Gentle wooden steps climbing from pier (y=0.68m) up to promenade terrace (y=1.82m) at x=-33.5m
  for (let s = 0; s < 5; s++) {
    const step = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.24, 3.5), matWoodPlank);
    step.position.set(-31.8 - s * 0.55, 0.78 + s * 0.24, -3.8);
    step.receiveShadow = true;
    pierGroup.add(step);
  }

  // Timber support pilings along the pier
  const pilingGeo = new THREE.CylinderGeometry(0.2, 0.24, 4.6, 8);
  for (let px = -4.6; px >= -32.2; px -= 3.9) {
    for (const pz of [-5.4, -2.2]) {
      const p = new THREE.Mesh(pilingGeo, matWoodDark);
      p.position.set(px, -1.65, pz);
      p.castShadow = true;
      pierGroup.add(p);
    }
  }

  // White railing along the rear (+Z) edge of the pier (low enough to stay far below wing & floats!)
  const postGeo = new THREE.BoxGeometry(0.1, 0.92, 0.1);
  for (let px = -5.2; px >= -32.5; px -= 2.8) {
    const post = new THREE.Mesh(postGeo, matWhite);
    post.position.set(px, 1.12, -2.08);
    pierGroup.add(post);
  }
  const rail = new THREE.Mesh(new THREE.BoxGeometry(27.8, 0.09, 0.12), matWhite);
  rail.position.set(-18.8, 1.56, -2.08);
  pierGroup.add(rail);

  // Classic life preserver ring hanging on pier railing
  const lifeRing = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.09, 10, 18), matWhite);
  lifeRing.position.set(-11.5, 1.15, -1.96);
  pierGroup.add(lifeRing);

  // Mooring bollards on the boarding platform
  const bollardGeo = new THREE.CylinderGeometry(0.16, 0.2, 0.48, 10);
  for (const bz of [-6.1, -1.5]) {
    const b = new THREE.Mesh(bollardGeo, matWoodDark);
    b.position.set(-4.65, 0.92, bz);
    pierGroup.add(b);
  }

  // Mooring lines (visible ONLY when docked; cast off automatically on takeoff!)
  const mooringGroup = new THREE.Group();
  function addMooringLine(pA, pB) {
    const curve = new THREE.QuadraticBezierCurve3(
      pA,
      pA.clone().lerp(pB, 0.5).add(new THREE.Vector3(0, -0.35, 0)),
      pB
    );
    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 12, 0.035, 6, false), matRope);
    mooringGroup.add(tube);
  }
  addMooringLine(new THREE.Vector3(-4.65, 1.05, -6.1), new THREE.Vector3(-3.3, 1.65, -9.8));
  addMooringLine(new THREE.Vector3(-4.65, 1.05, -1.5), new THREE.Vector3(-3.5, 1.55, 1.4));
  pierGroup.add(mooringGroup);

  // Small vintage red-and-cream tender boat moored quietly beside the pier
  const tender = new THREE.Group();
  const boatHull = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.52, 4.1), matRed);
  boatHull.position.y = 0.08;
  const boatDeck = new THREE.Mesh(new THREE.BoxGeometry(1.38, 0.14, 3.8), matWhite);
  boatDeck.position.y = 0.34;
  const boatGlass = new THREE.Mesh(
    new THREE.BoxGeometry(1.1, 0.32, 0.1),
    new THREE.MeshStandardMaterial({ color: '#7cc6d6', transparent: true, opacity: 0.65 })
  );
  boatGlass.position.set(0, 0.54, -0.45);
  boatGlass.rotation.x = -0.35;
  tender.add(boatHull, boatDeck, boatGlass);
  tender.position.set(-12.5, 0.04, 1.2);
  tender.rotation.y = 0.28;
  pierGroup.add(tender);

  cove.add(pierGroup);

  // =========================================================================
  // 3. PROMENADE STREET LAMPS & HUMAN-SCALE CAFÉ UMBRELLAS (ALL ON SOLID LAND!)
  // =========================================================================
  function addStreetLamp(z) {
    const x = shoreEdgeX(z) - 1.3; // Strictly on promenade behind stone wall (>= 7.8m away from wingtip!)
    const lamp = new THREE.Group();
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.13, 4.1, 10), matChrome);
    pole.position.y = 2.05;
    pole.castShadow = true;
    const bulbMat = new THREE.MeshStandardMaterial({
      color: '#fff6d6',
      emissive: '#ffbe55',
      emissiveIntensity: 0.15,
      roughness: 0.2,
    });
    const globe = new THREE.Mesh(new THREE.SphereGeometry(0.32, 14, 12), bulbMat);
    globe.position.y = 4.22;
    lamp.add(pole, globe);
    lamp.position.set(x, 1.8, z);
    shoreGroup.add(lamp);
    lampBulbs.push(bulbMat);

    const pt = new THREE.PointLight('#ffbd59', 0.0, 26, 1.6);
    pt.position.set(x, 5.8, z);
    shoreGroup.add(pt);
    lampLights.push(pt);
  }
  addStreetLamp(-26);
  addStreetLamp(-11.5);
  addStreetLamp(6.5);
  addStreetLamp(22);

  // Human-scale 1946 café umbrellas + round bistro table & chairs, strictly on grass/promenade
  function addCafeSet(z, insetFromWall, tiltZ = 0.05) {
    const x = shoreEdgeX(z) - insetFromWall;
    const set = new THREE.Group();

    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.045, 2.35, 8), matWoodDark);
    pole.position.y = 1.18;
    set.add(pole);

    const canopy = new THREE.Group();
    canopy.position.y = 2.3;
    const slices = 8;
    const sliceMats = [matRed, matWhite, matGreen, matWhite];
    for (let s = 0; s < slices; s++) {
      const a0 = (s / slices) * Math.PI * 2;
      const geo = new THREE.ConeGeometry(1.48, 0.56, 3, 1, true, a0, (Math.PI * 2) / slices + 0.02);
      const mesh = new THREE.Mesh(geo, sliceMats[s % sliceMats.length]);
      mesh.castShadow = true;
      canopy.add(mesh);
    }
    set.add(canopy);

    // Small round white bistro table
    const tableTop = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.58, 0.07, 14), matWhite);
    tableTop.position.y = 0.78;
    const tableLeg = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.16, 0.78, 8), matChrome);
    tableLeg.position.y = 0.39;
    set.add(tableTop, tableLeg);

    set.position.set(x, 1.88, z);
    set.rotation.z = tiltZ;
    shoreGroup.add(set);
  }
  addCafeSet(-18.5, 5.8, -0.05);
  addCafeSet(-12.5, 8.2, 0.04);
  addCafeSet(3.5, 6.4, -0.04);
  addCafeSet(12.0, 8.8, 0.05);

  // =========================================================================
  // 4. PALM TREES (100% STRICTLY ON SOLID LAND, NEVER IN WATER!)
  // =========================================================================
  function createPalmTree(z, insetFromWall, height, leanAngle, leanDirRad) {
    const baseX = shoreEdgeX(z) - insetFromWall;
    const tree = new THREE.Group();
    tree.position.set(baseX, 1.85, z);

    const segments = 13;
    let cur = new THREE.Vector3(0, 0, 0);
    const segLen = height / segments;

    for (let i = 0; i < segments; i++) {
      const frac = i / segments;
      const rBot = THREE.MathUtils.lerp(0.36, 0.14, frac);
      const rTop = THREE.MathUtils.lerp(0.36, 0.14, (i + 1) / segments);
      const curveAngle = leanAngle * Math.pow(frac + 0.15, 1.2);

      const dx = Math.sin(curveAngle) * Math.cos(leanDirRad) * segLen;
      const dz = Math.sin(curveAngle) * Math.sin(leanDirRad) * segLen;
      const dy = Math.cos(curveAngle) * segLen;

      const next = cur.clone().add(new THREE.Vector3(dx, dy, dz));
      const dir = next.clone().sub(cur).normalize();

      const segMesh = new THREE.Mesh(
        new THREE.CylinderGeometry(rTop, rBot, segLen * 1.08, 8),
        matPalmTrunk
      );
      segMesh.position.copy(cur).lerp(next, 0.5);
      segMesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
      segMesh.castShadow = true;
      tree.add(segMesh);
      cur = next;
    }

    const crown = new THREE.Group();
    crown.position.copy(cur);
    const frondCount = 12;
    for (let f = 0; f < frondCount; f++) {
      const az = (f / frondCount) * Math.PI * 2 + (f % 2) * 0.18;
      const frondGroup = new THREE.Group();
      frondGroup.rotation.y = az;

      const droop = 0.2 + (f % 3) * 0.25;
      const len = 4.2 + (f % 2) * 0.9;
      let fx = 0;
      let fy = 0;
      for (let k = 0; k < 4; k++) {
        const kf = k / 4;
        const sl = len / 4;
        const w = Math.sin((kf + 0.18) * Math.PI) * 0.95;
        const pitch = droop + kf * 0.85;
        const leaf = new THREE.Mesh(new THREE.PlaneGeometry(sl * 1.1, Math.max(0.22, w)), matPalmLeaf);
        leaf.rotation.x = -Math.PI / 2;
        const holder = new THREE.Group();
        holder.position.set(fx, fy, 0);
        holder.rotation.z = -pitch;
        leaf.position.x = sl * 0.5;
        holder.add(leaf);
        frondGroup.add(holder);
        fx += Math.cos(pitch) * sl;
        fy -= Math.sin(pitch) * sl;
      }
      crown.add(frondGroup);
    }

    for (let c = 0; c < 4; c++) {
      const ca = (c / 4) * Math.PI * 2;
      const nut = new THREE.Mesh(new THREE.SphereGeometry(0.19, 8, 8), matWoodDark);
      nut.position.set(Math.cos(ca) * 0.24, -0.3, Math.sin(ca) * 0.24);
      crown.add(nut);
    }

    tree.add(crown);
    shoreGroup.add(tree);
    swayPalms.push({ crown, phase: baseX * 0.25 + z * 0.2 });
  }

  // Signature tall leaning palm near waterfront promenade + grove strictly on land
  createPalmTree(-22.0, 2.8, 19.5, 0.26, 0.15);
  createPalmTree(-34.0, 6.5, 16.5, 0.22, -0.35);
  createPalmTree(-14.0, 12.5, 15.8, 0.18, 0.2);
  createPalmTree(8.5, 4.5, 18.2, 0.25, 0.45);
  createPalmTree(22.0, 9.0, 15.5, 0.2, -0.2);
  createPalmTree(-46.0, 11.0, 17.5, 0.22, 0.1);
  createPalmTree(-2.0, 16.5, 14.5, 0.16, -0.25);

  // =========================================================================
  // 5. BACKGROUND TROPICAL HILLS, SAILBOATS & SOFT 1946 CLOUDS
  // =========================================================================
  const islands = [
    { x: -135, z: -28, rx: 62, ry: 28, rz: 74, mat: matIsland },
    { x: -185, z: -135, rx: 82, ry: 42, rz: 72, mat: matIslandFar },
    { x: -190, z: 85, rx: 74, ry: 34, rz: 82, mat: matIslandFar },
    { x: 325, z: -260, rx: 95, ry: 38, rz: 70, mat: matIslandFar },
    { x: 340, z: 220, rx: 110, ry: 46, rz: 85, mat: matIslandFar },
  ];
  for (const isl of islands) {
    const hillGeo = new THREE.SphereGeometry(1, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.52);
    const hill = new THREE.Mesh(hillGeo, isl.mat);
    hill.scale.set(isl.rx, isl.ry, isl.rz);
    hill.position.set(isl.x, -1.5, isl.z);
    cove.add(hill);
  }

  // Distant graceful white sailboats on the open turquoise bay
  function createSailboat(x, z, yaw, scale = 1.0) {
    const sb = new THREE.Group();
    const hull = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.45, 3.6), matWhite);
    hull.position.y = 0.15;
    const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 5.2, 6), matWoodDark);
    mast.position.y = 2.7;

    const sailShape = new THREE.Shape();
    sailShape.moveTo(0, 0);
    sailShape.lineTo(0, 4.4);
    sailShape.lineTo(2.1, 0.2);
    sailShape.closePath();
    const sail = new THREE.Mesh(
      new THREE.ShapeGeometry(sailShape),
      new THREE.MeshStandardMaterial({ color: '#fbf8ee', side: THREE.DoubleSide, roughness: 0.7 })
    );
    sail.position.set(0, 0.65, 0);
    sail.rotation.y = Math.PI / 2;

    sb.add(hull, mast, sail);
    sb.position.set(x, 0, z);
    sb.rotation.y = yaw;
    sb.scale.setScalar(scale);
    cove.add(sb);
    sailboats.push({ group: sb, phase: x * 0.1 });
  }
  createSailboat(82, -95, 0.7, 1.2);
  createSailboat(155, -52, -0.4, 1.0);
  createSailboat(75, 130, 1.3, 1.1);

  // Soft stylized 1946 cumulus clouds high above the bay (gives thrilling depth & speed in flight!)
  const cloudMat = new THREE.MeshStandardMaterial({
    color: '#fdf9ee',
    roughness: 0.98,
    metalness: 0.0,
    transparent: true,
    opacity: 0.9,
  });
  const cloudSpots = [
    [-110, 92, -260, 1.6],
    [140, 108, -320, 2.0],
    [260, 96, -120, 1.7],
    [190, 105, 175, 1.8],
    [-190, 98, 120, 1.5],
    [35, 118, -460, 2.3],
    [-250, 110, -80, 1.9],
  ];
  for (const [cx, cy, cz, sc] of cloudSpots) {
    const cg = new THREE.Group();
    const puffs = [
      [0, 0, 0, 14],
      [-13, -2, 3, 10],
      [14, -1.5, -2, 11],
      [5, 4, 2, 9],
      [-6, 3, -3, 8],
    ];
    for (const [px, py, pz, pr] of puffs) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(pr, 12, 10), cloudMat);
      m.position.set(px, py, pz);
      m.scale.set(1.25, 0.52, 0.92);
      cg.add(m);
    }
    cg.position.set(cx, cy, cz);
    cg.scale.setScalar(sc);
    cove.add(cg);
    clouds.push({ group: cg, baseX: cx, speed: 0.45 + (Math.abs(cz) % 5) * 0.12 });
  }

  scene.add(cove);

  return {
    group: cove,
    setMooringVisible(visible) {
      mooringGroup.visible = visible;
    },
    update(timeSec, duskFactor, blueprintFactor) {
      cove.visible = blueprintFactor < 0.75;

      // Tint clouds softly warm peach/gold at dusk
      cloudMat.color.set('#fdf9ee').lerp(new THREE.Color('#ffad78'), duskFactor);

      for (const p of swayPalms) {
        p.crown.rotation.z = Math.sin(timeSec * 1.1 + p.phase) * 0.04;
        p.crown.rotation.x = Math.cos(timeSec * 0.85 + p.phase) * 0.03;
      }
      for (const bm of lampBulbs) {
        bm.emissiveIntensity = 0.15 + duskFactor * 3.8;
      }
      for (const pl of lampLights) {
        pl.intensity = duskFactor * 26.0;
      }
      for (const sb of sailboats) {
        sb.group.position.y = Math.sin(timeSec * 1.2 + sb.phase) * 0.12;
        sb.group.rotation.z = Math.sin(timeSec * 0.9 + sb.phase) * 0.04;
      }
      for (const cl of clouds) {
        cl.group.position.x = cl.baseX + Math.sin(timeSec * 0.04 * cl.speed) * 18;
      }
    },
  };
}
