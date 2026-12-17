import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const DEG = Math.PI / 180;
const PROP_ORDER = ['Prop_L2', 'Prop_L1', 'Prop_R1', 'Prop_R2'];

/**
 * Loads george_shepherd_plane.glb and exposes clean animation & material controllers:
 * - Strict parent-only propeller nodes (Prop_L2, Prop_L1, Prop_R1, Prop_R2) with per-engine RPM
 * - Boarding_Door (local rotation.y: 0 deg CLOSED <-> 168 deg OPEN)
 * - Boarding_Ramp (local rotation.z: +90 deg STOWED <-> -24 deg DEPLOYED)
 * - Warm cabin window glow in Dusk mode + Blueprint wireframe mode
 */
export async function loadFlyingBoat(modelUrl = './models/george_shepherd_plane.glb') {
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(modelUrl);

  const root = new THREE.Group();
  root.name = 'FlyingBoatController';

  const model = gltf.scene;
  root.add(model);

  const propMap = new Map();
  const blurDiscMats = [];
  let boardingDoor = null;
  let boardingRamp = null;

  const originalMaterials = new Map();
  let windowGlassMat = null;
  let canopyGlassMat = null;
  const navMats = [];

  const blurDiscGeo = new THREE.CircleGeometry(2.3, 32);

  model.traverse((obj) => {
    if (obj.isMesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
      originalMaterials.set(obj, obj.material);

      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        if (!m) continue;
        if (m.name === 'Mat_WindowGlass') {
          windowGlassMat = m;
          m.roughness = 0.14;
          m.metalness = 0.1;
        } else if (m.name === 'Mat_CanopyGlass') {
          canopyGlassMat = m;
          m.transparent = true;
          m.opacity = 0.42;
          m.roughness = 0.08;
        } else if (m.name === 'Mat_NavRed' || m.name === 'Mat_NavGreen' || m.name === 'Mat_NavWhite') {
          navMats.push(m);
        }
      }
    }

    // Exact match ONLY for top-level propeller pivot nodes (never child multi-material primitives!)
    if (/^Prop_[LR][12]$/.test(obj.name)) {
      propMap.set(obj.name, obj);
    } else if (obj.name === 'Boarding_Door') {
      boardingDoor = obj;
    } else if (obj.name === 'Boarding_Ramp') {
      boardingRamp = obj;
    }
  });

  // Order propellers L2 -> L1 -> R1 -> R2 for sequential engine startup/shutdown
  const props = PROP_ORDER.map((n) => propMap.get(n)).filter(Boolean);
  const currentRpms = props.map(() => 0);
  const targetRpms = props.map(() => 0);

  for (let i = 0; i < props.length; i++) {
    const discMat = new THREE.MeshBasicMaterial({
      color: 0x264123,
      transparent: true,
      opacity: 0.0,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    const disc = new THREE.Mesh(blurDiscGeo, discMat);
    disc.position.set(0, 0, -0.04);
    props[i].add(disc);
    blurDiscMats.push(discMat);
  }

  // Blueprint wireframe material (AERTAS #0D0C1A + #64E5FF)
  const blueprintMat = new THREE.MeshBasicMaterial({
    color: 0x6ae2ff,
    wireframe: true,
    transparent: true,
    opacity: 0.58,
  });

  // Start docked with door OPEN & ladder DEPLOYED, engines OFF
  let doorProgress = 1.0;
  let targetDoorOpen = true;
  let blueprintActive = false;

  function applyDoorPose(t) {
    const doorT = THREE.MathUtils.smoothstep(t, 0.0, 0.56);
    const rampT = THREE.MathUtils.smoothstep(t, 0.44, 1.0);

    if (boardingDoor) {
      boardingDoor.rotation.set(0, THREE.MathUtils.lerp(0, 168 * DEG, doorT), 0);
    }
    if (boardingRamp) {
      boardingRamp.rotation.set(0, 0, THREE.MathUtils.lerp(90 * DEG, -24 * DEG, rampT));
    }
  }
  applyDoorPose(1.0);

  return {
    root,
    model,
    props,
    getAvgRpm() {
      if (!currentRpms.length) return 0;
      return currentRpms.reduce((a, b) => a + b, 0) / currentRpms.length;
    },
    setAllTargetRpm(rpm) {
      for (let i = 0; i < targetRpms.length; i++) targetRpms[i] = rpm;
    },
    setEngineTargetRpm(index, rpm) {
      if (index >= 0 && index < targetRpms.length) targetRpms[index] = rpm;
    },
    setDoorOpen(isOpen) {
      targetDoorOpen = isOpen;
    },
    isDoorFullyClosed: () => doorProgress <= 0.01,
    isDoorFullyOpen: () => doorProgress >= 0.99,
    setDusk(duskFactor) {
      if (windowGlassMat) {
        windowGlassMat.emissive = new THREE.Color('#ffbe55');
        windowGlassMat.emissiveIntensity = duskFactor * 1.95;
      }
      if (canopyGlassMat) {
        canopyGlassMat.emissive = new THREE.Color('#ffcf75');
        canopyGlassMat.emissiveIntensity = duskFactor * 0.45;
      }
      for (const nm of navMats) {
        if (nm.name === 'Mat_NavRed') nm.emissive = new THREE.Color('#ff2222');
        if (nm.name === 'Mat_NavGreen') nm.emissive = new THREE.Color('#22ff66');
        if (nm.name === 'Mat_NavWhite') nm.emissive = new THREE.Color('#ffffff');
        nm.emissiveIntensity = 0.55 + duskFactor * 3.8;
      }
    },
    setBlueprint(enabled) {
      if (blueprintActive === enabled) return;
      blueprintActive = enabled;
      model.traverse((obj) => {
        if (obj.isMesh && originalMaterials.has(obj)) {
          obj.material = enabled ? blueprintMat : originalMaterials.get(obj);
        }
      });
    },
    update(dt) {
      // Per-engine RPM spin + individual blur disc
      for (let i = 0; i < props.length; i++) {
        const rate = targetRpms[i] > currentRpms[i] ? 1.85 : 1.35;
        currentRpms[i] = THREE.MathUtils.lerp(currentRpms[i], targetRpms[i], Math.min(1, dt * rate));
        if (currentRpms[i] < 4 && targetRpms[i] === 0) currentRpms[i] = 0;

        const radPerSec = (currentRpms[i] / 60) * Math.PI * 2 * 0.28;
        const dir = i < 2 ? 1 : -1; // Symmetric counter-rotation look
        props[i].rotation.z += radPerSec * dt * dir;

        blurDiscMats[i].opacity = blueprintActive
          ? 0.0
          : THREE.MathUtils.clamp((currentRpms[i] - 600) / 2800, 0, 0.22);
      }

      // Door & boarding ramp sequence
      const targetT = targetDoorOpen ? 1.0 : 0.0;
      if (Math.abs(doorProgress - targetT) > 0.0005) {
        const speed = 0.48;
        doorProgress += Math.sign(targetT - doorProgress) * Math.min(Math.abs(targetT - doorProgress), dt * speed);
        applyDoorPose(doorProgress);
      }
    },
  };
}
