import './style.css';
import * as THREE from 'three';
import { createSkyAndOcean } from './ocean.js';
import { createTropicalCove } from './cove.js';
import { createWaterEffects } from './wake.js';
import { loadFlyingBoat } from './plane.js';
import { createAutopilot } from './autopilot.js';
import { createDirector } from './director.js';

const canvas = document.getElementById('scene-canvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();

const camera = new THREE.PerspectiveCamera(40, window.innerWidth / window.innerHeight, 0.2, 2400);
camera.position.set(-29.5, 4.4, -32.5);
camera.lookAt(-3.0, 5.2, -2.0);

// --- Lighting (1946 Tropical Sun + Sky Fill + Turquoise Water Bounce) ---
const hemiLight = new THREE.HemisphereLight('#d6f3ff', '#1e7b84', 0.95);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight('#fff4d8', 2.8);
sunLight.position.set(-55, 48, -68);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 10;
sunLight.shadow.camera.far = 320;
const sBound = 68;
sunLight.shadow.camera.left = -sBound;
sunLight.shadow.camera.right = sBound;
sunLight.shadow.camera.top = sBound;
sunLight.shadow.camera.bottom = -sBound;
sunLight.shadow.bias = -0.0005;
scene.add(sunLight);

const waterBounce = new THREE.DirectionalLight('#49c6cc', 0.62);
waterBounce.position.set(18, -12, 22);
scene.add(waterBounce);

// --- World Systems ---
const env = createSkyAndOcean(scene);
const cove = createTropicalCove(scene);
const waterEffects = createWaterEffects(scene);

// --- UI Hooks ---
const hudEl = document.getElementById('hud');
const loadingEl = document.getElementById('loading');
const statusLine = document.getElementById('status-line');
const steerHint = document.getElementById('steer-hint');
const pilotBar = document.getElementById('pilot-bar');

const btnTakeoff = document.getElementById('btn-takeoff');
const btnLand = document.getElementById('btn-land');
const autoStatus = document.getElementById('auto-status');
const btnTour = document.getElementById('btn-tour');
const tourLabel = document.getElementById('tour-label');
const btnCam = document.getElementById('btn-cam');
const btnLighting = document.getElementById('btn-lighting');
const btnWireframe = document.getElementById('btn-wireframe');

const telAlt = document.getElementById('tel-alt');
const telSpd = document.getElementById('tel-spd');
const telRpm = document.getElementById('tel-rpm');
const telState = document.getElementById('tel-state');

const CAM_CYCLE = [
  { id: 'auto', label: 'CAM · AUTO' },
  { id: 'poster', label: 'CAM · 1946' },
  { id: 'chase', label: 'CAM · CHASE' },
  { id: 'wing', label: 'CAM · WING' },
  { id: 'frontHero', label: 'CAM · FRONT' },
  { id: 'pierClose', label: 'CAM · PIER' },
  { id: 'overhead', label: 'CAM · TOP' },
];
let camIdx = 0;

const state = {
  duskTarget: 0.0,
  duskFactor: 0.0,
  blueprintTarget: 0.0,
  blueprintFactor: 0.0,
  keys: { left: false, right: false },
};

let plane = null;
let autopilot = null;
let director = null;

function setDusk(enabled) {
  state.duskTarget = enabled ? 1.0 : 0.0;
  btnLighting.classList.toggle('active', enabled);
}

function setBlueprint(enabled) {
  state.blueprintTarget = enabled ? 1.0 : 0.0;
  btnWireframe.classList.toggle('active', enabled);
  if (plane) plane.setBlueprint(enabled);
}

function setHudVisible(visible) {
  hudEl.classList.toggle('hud-off', !visible);
}

// --- Controls ---
btnTakeoff.addEventListener('click', () => {
  if (!autopilot || !director) return;
  if (director.isTourActive()) director.stopTour();
  camIdx = 0;
  btnCam.textContent = CAM_CYCLE[0].label;
  director.setCamMode('auto');
  autopilot.startTakeoff();
});

btnLand.addEventListener('click', () => {
  if (!autopilot || !director) return;
  if (director.isTourActive()) director.stopTour();
  camIdx = 0;
  btnCam.textContent = CAM_CYCLE[0].label;
  director.setCamMode('auto');
  autopilot.startLanding();
});

btnTour.addEventListener('click', () => {
  if (!director) return;
  if (director.isTourActive()) {
    director.stopTour();
  } else {
    director.startTour();
  }
});

btnCam.addEventListener('click', () => {
  if (!director) return;
  camIdx = (camIdx + 1) % CAM_CYCLE.length;
  director.setCamMode(CAM_CYCLE[camIdx].id);
  btnCam.textContent = CAM_CYCLE[camIdx].label;
});

btnLighting.addEventListener('click', () => setDusk(state.duskTarget < 0.5));
btnWireframe.addEventListener('click', () => setBlueprint(state.blueprintTarget < 0.5));

window.addEventListener('keydown', (e) => {
  const k = e.key.toLowerCase();
  if (k === 'h') setHudVisible(hudEl.classList.contains('hud-off'));
  if (k === 'c' && director) btnCam.click();
  if (k === 'a' || e.key === 'ArrowLeft') state.keys.left = true;
  if (k === 'd' || e.key === 'ArrowRight') state.keys.right = true;
  if (k === 't' && director) {
    if (director.isTourActive()) director.stopTour();
    else director.startTour();
  }
});

window.addEventListener('keyup', (e) => {
  const k = e.key.toLowerCase();
  if (k === 'a' || e.key === 'ArrowLeft') state.keys.left = false;
  if (k === 'd' || e.key === 'ArrowRight') state.keys.right = false;
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// --- Load 1.4 MB GLB Model & Initialize Autopilot + Director ---
loadFlyingBoat()
  .then((loaded) => {
    plane = loaded;
    scene.add(plane.root);
    autopilot = createAutopilot(plane, waterEffects);
    director = createDirector({
      camera,
      autopilot,
      setDusk,
      setBlueprint,
      setHudVisible,
    });
    loadingEl.classList.add('done');
  })
  .catch((err) => {
    console.error('GLB Load Error:', err);
    loadingEl.innerHTML = `<div class="mono">LOAD ERROR: ${err.message}</div>`;
  });

// --- Main Render Loop ---
const clock = new THREE.Clock();
const daySunPos = new THREE.Vector3(-55, 48, -68);
const duskSunPos = new THREE.Vector3(-105, 11, -55);
const sunDir = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  const elapsed = clock.elapsedTime;

  state.duskFactor = THREE.MathUtils.lerp(state.duskFactor, state.duskTarget, Math.min(1, dt * 2.2));
  state.blueprintFactor = THREE.MathUtils.lerp(state.blueprintFactor, state.blueprintTarget, Math.min(1, dt * 4.0));

  const planePos = autopilot ? autopilot.getPosition() : new THREE.Vector3();
  sunDir.copy(daySunPos).lerp(duskSunPos, state.duskFactor).normalize();
  sunLight.position.copy(planePos).addScaledVector(sunDir, 105);
  sunLight.target.position.copy(planePos);
  sunLight.target.updateMatrixWorld();

  sunLight.color.set('#fff4d8').lerp(new THREE.Color('#ff8c42'), state.duskFactor);
  sunLight.intensity = THREE.MathUtils.lerp(2.8, 1.55, state.duskFactor);
  hemiLight.intensity = THREE.MathUtils.lerp(0.95, 0.42, state.duskFactor);
  hemiLight.color.set('#d6f3ff').lerp(new THREE.Color('#6a5b9a'), state.duskFactor);
  waterBounce.intensity = THREE.MathUtils.lerp(0.62, 0.22, state.duskFactor);

  env.update(elapsed, state.duskFactor, state.blueprintFactor, sunDir);
  cove.update(elapsed, state.duskFactor, state.blueprintFactor);

  if (plane && autopilot && director) {
    const steerInput = (state.keys.right ? 1 : 0) - (state.keys.left ? 1 : 0);
    autopilot.setManualSteer(steerInput);

    plane.setDusk(state.duskFactor);
    plane.update(dt);
    autopilot.update(dt, elapsed, state.blueprintFactor);
    director.update(dt, elapsed);

    const m = autopilot.getMode();
    const touring = director.isTourActive();

    // Mooring ropes cast off automatically when not docked!
    cove.setMooringVisible(m === 'DOCKED');

    // Update Telemetry
    telAlt.textContent = `${autopilot.getAltitudeMeters().toFixed(1)} m`;
    telSpd.textContent = `${Math.round(autopilot.getSpeedKnots())} kt`;
    telRpm.textContent = `${Math.round(plane.getAvgRpm())}`;
    telState.textContent = m.replace('_', ' ');

    // State-driven Pilot Bar visibility (only show valid action for current state!)
    btnTakeoff.classList.toggle('hidden', m !== 'DOCKED');
    btnLand.classList.toggle('hidden', m !== 'CRUISE');
    autoStatus.classList.toggle('hidden', m !== 'AUTO_TAKEOFF' && m !== 'AUTO_LANDING');
    if (m === 'AUTO_TAKEOFF') autoStatus.textContent = 'AUTOPILOT · TAKEOFF';
    if (m === 'AUTO_LANDING') autoStatus.textContent = 'AUTOPILOT · LANDING';

    // Dim pilot bar during automated Director Showcase
    pilotBar.classList.toggle('dimmed', touring);
    btnTour.classList.toggle('active', touring);
    tourLabel.textContent = touring ? 'STOP SHOWCASE' : 'AUTO SHOWCASE';

    steerHint.classList.toggle('hidden', m !== 'CRUISE' || touring);

    if (touring) {
      statusLine.textContent = 'AUTO SHOWCASE · AUTOMATED CINEMATIC FLIGHT';
    } else if (m === 'DOCKED') {
      statusLine.textContent = 'DOCKED AT 1946 PIER · ENGINES OFF · BOARDING OPEN';
    } else if (m === 'AUTO_TAKEOFF') {
      statusLine.textContent = 'AUTOPILOT TAKEOFF · DOORS CLOSED · CLIMBING';
    } else if (m === 'CRUISE') {
      statusLine.textContent = 'CRUISE ALTITUDE 58M · USE A / D OR ARROWS';
    } else if (m === 'AUTO_LANDING') {
      statusLine.textContent = 'AUTOPILOT APPROACH · WATER TOUCHDOWN & DOCKING';
    }
  }

  renderer.render(scene, camera);
}

animate();
