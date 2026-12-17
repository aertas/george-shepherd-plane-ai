import * as THREE from 'three';

/**
 * Pure Cinematic Camera System (NO free mouse orbit clutter!):
 * - DOCKED: Classic 1946 waterfront framing with gentle breathing drift (never clips umbrellas/walls!).
 * - AUTO_TAKEOFF: Open-water starboard-front low angle (0 foreground obstructions!) transitioning into behind-tail chase.
 * - CRUISE: Smooth spring-lagged behind-aircraft chase camera (banks subtly with A/D turns for effortless flight feel).
 * - AUTO_LANDING: Wide approach -> low sea-skimming splash camera -> locks back into iconic 1946 waterfront frame.
 * - DIRECTOR TOUR & Live WSL /__director bridge for fully automated broadcast capture.
 */
export function createDirector({ camera, autopilot, setDusk, setBlueprint, setHudVisible }) {
  // 'auto' follows flight phase smartly; or locked to 'poster' | 'pierClose' | 'chase' | 'lowWater' | 'wing' | 'frontHero' | 'overhead'
  let camMode = 'auto';
  let tourActive = false;
  let tourTime = 0;
  let tourEventsDone = new Set();

  const smoothPos = camera.position.clone();
  const smoothTarget = new THREE.Vector3(-3, 5.4, -2);
  const desiredPos = new THREE.Vector3();
  const desiredTarget = new THREE.Vector3();
  const tmpLocal = new THREE.Vector3();
  const yawQuat = new THREE.Quaternion();
  const upAxis = new THREE.Vector3(0, 1, 0);

  let smoothYaw = 0;

  function normalizeAngle(a) {
    while (a > Math.PI) a -= Math.PI * 2;
    while (a < -Math.PI) a += Math.PI * 2;
    return a;
  }

  function resolveEffectivePreset(timeSec) {
    if (camMode !== 'auto') return camMode;
    const m = autopilot.getMode();
    if (m === 'DOCKED') return 'poster';
    if (m === 'AUTO_TAKEOFF') {
      return autopilot.getAltitudeMeters() < 4.0 ? 'takeoffBay' : 'chase';
    }
    if (m === 'CRUISE') return 'chase';
    if (m === 'AUTO_LANDING') {
      const alt = autopilot.getAltitudeMeters();
      const distPier = Math.hypot(autopilot.getPosition().x, autopilot.getPosition().z);
      if (distPier < 28 && alt < 1.0) return 'poster';
      if (alt < 9.5) return 'lowWater';
      return 'chase';
    }
    return 'chase';
  }

  function computePresetTransform(preset, timeSec, dt) {
    const p = autopilot.getPosition();
    const rawYaw = autopilot.getYaw();

    // Spring-lagged yaw during flight makes A/D banking look super cinematic!
    const yawDiff = normalizeAngle(rawYaw - smoothYaw);
    smoothYaw = normalizeAngle(smoothYaw + yawDiff * Math.min(1, dt * 2.4));

    yawQuat.setFromAxisAngle(upAxis, preset === 'chase' ? smoothYaw : rawYaw);

    const toWorld = (lx, ly, lz) => {
      tmpLocal.set(lx, ly, lz).applyQuaternion(yawQuat).add(p);
      return tmpLocal.clone();
    };

    if (preset === 'poster') {
      // Clean unobstructed 1946 waterfront composition (port-forward over water looking back toward plane + pier + distant palms)
      const breathX = Math.sin(timeSec * 0.25) * 0.9;
      const breathY = Math.cos(timeSec * 0.32) * 0.25;
      if (autopilot.getMode() === 'DOCKED' || Math.hypot(p.x, p.z) < 30) {
        desiredPos.set(-29.5 + breathX, 4.4 + breathY, -32.5);
        desiredTarget.set(-3.0, 5.2, -2.0);
      } else {
        desiredPos.copy(toWorld(-31, 4.8, -30));
        desiredTarget.copy(toWorld(0, 5.0, -1.5));
      }
    } else if (preset === 'pierClose') {
      // Tight close-up on port boarding door, ladder resting on wooden pier & spinning engines
      desiredPos.copy(toWorld(-14.2, 3.1, -11.8));
      desiredTarget.copy(toWorld(-3.6, 2.3, -3.8));
    } else if (preset === 'takeoffBay') {
      // Positioned cleanly on open-bay starboard-forward side (+X, -Z) so shoreline/umbrellas NEVER block takeoff!
      desiredPos.copy(toWorld(29, 6.2, -24));
      desiredTarget.copy(toWorld(0, 4.5, -2));
    } else if (preset === 'chase') {
      // Iconic behind-the-tail flight camera: slightly elevated, generous view of wings, tail & turquoise bay ahead
      const bankOffset = THREE.MathUtils.clamp(-yawDiff * 14, -8, 8);
      desiredPos.copy(toWorld(bankOffset, 15.5, 48.0));
      desiredTarget.copy(toWorld(0, 5.5, -14.0));
    } else if (preset === 'lowWater') {
      // Dramatic low sea-skimming camera on open-bay (+X) side catching hull touchdown spray & giant bow!
      desiredPos.copy(toWorld(27, 3.4, -19));
      desiredTarget.copy(toWorld(0, 4.6, 1.5));
    } else if (preset === 'wing') {
      // Over-the-wing angle watching the 3-blade green propellers spin against ocean & clouds
      desiredPos.copy(toWorld(-23.5, 9.6, 9.5));
      desiredTarget.copy(toWorld(-3.0, 5.4, -14.0));
    } else if (preset === 'frontHero') {
      // Majestic head-on 3/4 view showing all 4 spinning props, bow flare & observation canopy
      desiredPos.copy(toWorld(18, 7.2, -43));
      desiredTarget.copy(toWorld(0, 4.8, 0));
    } else if (preset === 'overhead') {
      // Clean top-down architectural blueprint view
      desiredPos.copy(toWorld(0, 68, 10));
      desiredTarget.copy(toWorld(0, 2, -2));
    }
  }

  function runTourCue(id, condition, fn) {
    if (condition && !tourEventsDone.has(id)) {
      tourEventsDone.add(id);
      fn();
    }
  }

  function startTour() {
    tourActive = true;
    tourTime = 0;
    tourEventsDone = new Set();
    autopilot.resetDocked();
    setDusk(false);
    setBlueprint(false);
    camMode = 'poster';
  }

  function stopTour() {
    tourActive = false;
    autopilot.setDirectorSteer(null);
    camMode = 'auto';
  }

  function handleCommand(cmd) {
    if (!cmd || typeof cmd !== 'object') return;
    if (cmd.camera) camMode = cmd.camera;
    if (cmd.action === 'takeoff') autopilot.startTakeoff();
    if (cmd.action === 'land') autopilot.startLanding();
    if (cmd.action === 'resetDocked') {
      stopTour();
      autopilot.resetDocked();
      camMode = 'poster';
    }
    if (cmd.action === 'tourStart') startTour();
    if (cmd.action === 'tourStop') stopTour();
    if (typeof cmd.steer === 'number' || cmd.steer === null) {
      autopilot.setDirectorSteer(cmd.steer);
    }
    if (typeof cmd.dusk === 'boolean') setDusk(cmd.dusk);
    if (typeof cmd.blueprint === 'boolean') setBlueprint(cmd.blueprint);
    if (typeof cmd.hud === 'boolean') setHudVisible(cmd.hud);
  }

  // Subscribe to Vite dev server live director commands (/__director -> WebSocket HMR event)
  if (import.meta.hot) {
    import.meta.hot.on('director:cmd', (payload) => {
      console.log('[Director Bridge]', payload);
      handleCommand(payload);
    });
  }

  window.__director = {
    cmd: handleCommand,
    startTour,
    stopTour,
    getState: () => ({
      mode: autopilot.getMode(),
      camMode,
      tourActive,
      tourTime: Number(tourTime.toFixed(1)),
      alt: Number(autopilot.getAltitudeMeters().toFixed(1)),
      spd: Number(autopilot.getSpeedKnots().toFixed(1)),
    }),
  };

  return {
    setCamMode(m) {
      camMode = m;
    },
    getCamMode: () => camMode,
    isTourActive: () => tourActive,
    startTour,
    stopTour,
    handleCommand,

    update(dt, timeSec) {
      // Full automated 62-second broadcast sequence (engines off -> takeoff -> turns -> blueprint -> dusk -> landing -> 1946 dock)
      if (tourActive) {
        tourTime += dt;

        runTourCue('start', tourTime >= 0.0, () => {
          camMode = 'poster';
        });
        runTourCue('pierClose', tourTime >= 3.2, () => {
          camMode = 'pierClose';
        });
        runTourCue('takeoff', tourTime >= 4.8, () => {
          autopilot.startTakeoff();
        });
        runTourCue('bayClear', tourTime >= 10.2, () => {
          camMode = 'takeoffBay';
        });
        runTourCue('chaseClimb', tourTime >= 16.5, () => {
          camMode = 'chase';
        });
        runTourCue('cruiseTurnRight', tourTime >= 22.5, () => {
          camMode = 'wing';
          autopilot.setDirectorSteer(0.58);
        });
        runTourCue('blueprintOn', tourTime >= 28.0, () => {
          camMode = 'frontHero';
          autopilot.setDirectorSteer(-0.45);
          setBlueprint(true);
        });
        runTourCue('duskReveal', tourTime >= 32.2, () => {
          setBlueprint(false);
          setDusk(true);
          camMode = 'chase';
          autopilot.setDirectorSteer(0.38);
        });
        runTourCue('autoLand', tourTime >= 37.5, () => {
          setDusk(false);
          autopilot.setDirectorSteer(null);
          autopilot.startLanding();
          camMode = 'overhead';
        });
        runTourCue('landLowCam', tourTime >= 43.0, () => {
          camMode = 'lowWater';
        });
        runTourCue('finalPoster', tourTime >= 52.0, () => {
          camMode = 'poster';
        });
        if (tourTime > 58.0 && autopilot.getMode() === 'DOCKED') {
          tourActive = false;
          camMode = 'auto';
        }
      }

      const effPreset = resolveEffectivePreset(timeSec);
      computePresetTransform(effPreset, timeSec, dt);

      const lerpSpeed = effPreset === 'chase' ? 3.8 : 2.6;
      smoothPos.lerp(desiredPos, Math.min(1, dt * lerpSpeed));
      smoothTarget.lerp(desiredTarget, Math.min(1, dt * (lerpSpeed + 0.8)));

      camera.position.copy(smoothPos);
      camera.lookAt(smoothTarget);
    },
  };
}
