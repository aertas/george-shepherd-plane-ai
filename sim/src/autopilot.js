import * as THREE from 'three';

const DEG = Math.PI / 180;
const WATER_Y = 0.16; // Calibrated so red waterline meets sea & boarding ladder rests cleanly on pier deck!
const CRUISE_ALT = 58.0; // Comfortably clears every 46m island peak with >=12m margin!
const CRUISE_SPEED_MPS = 42.0; // ~82 kt visual sweet spot for scenic cove flight

function normalizeAngle(a) {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

/**
 * Flight & Autopilot State Machine:
 * - DOCKED: Moored at 1946 wooden pier (0, WATER_Y, 0), engines OFF, door/ramp OPEN.
 * - AUTO_TAKEOFF: Retracts ramp/door -> sequential engine start -> clears pier -> accelerates with wake -> lifts off to CRUISE_ALT.
 * - CRUISE: Effortless altitude-hold flight; user (or Director bridge) steers left/right with A/D or Arrow keys.
 * - AUTO_LANDING: Dynamic smooth approach curve from ANY air position -> glides down -> splashes onto bay -> curves cleanly to pier -> engines off -> door/ramp open.
 */
export function createAutopilot(plane, waterEffects) {
  const pos = new THREE.Vector3(0, WATER_Y, 0);
  const forward = new THREE.Vector3(0, 0, -1); // Nose points -Z when yaw=0

  let mode = 'DOCKED'; // 'DOCKED' | 'AUTO_TAKEOFF' | 'CRUISE' | 'AUTO_LANDING'
  let phaseTimer = 0;
  let yaw = 0; // 0 => facing -Z (north / open sea ahead of pier)
  let pitch = 0;
  let roll = 0;
  let speedMps = 0;

  // Manual / Director steering input (-1 = left, +1 = right)
  let manualSteer = 0;
  let directorSteer = null; // When non-null, overrides manual steering

  // Dynamic spline paths for takeoff & landing
  let activeCurve = null;
  let curveDuration = 1;
  let curveT = 0;
  let splashTriggered = false;
  let takeoffStartYaw = 0;

  function buildTakeoffCurve() {
    // From pier (0,0) gently veer right (+X) away from pier/shore, accelerate along open bay (-Z), then climb cleanly to 58m
    return new THREE.CatmullRomCurve3(
      [
        new THREE.Vector3(0, WATER_Y, 0),
        new THREE.Vector3(7, WATER_Y, -16),
        new THREE.Vector3(18, WATER_Y, -44),
        new THREE.Vector3(24, WATER_Y + 0.3, -95),
        new THREE.Vector3(24, 9.5, -162),
        new THREE.Vector3(16, 32.0, -235),
        new THREE.Vector3(0, CRUISE_ALT, -305),
      ],
      false,
      'centripetal',
      0.5
    );
  }

  function buildLandingCurve(curPos, curYaw) {
    // Forward direction at landing start
    const fwd = new THREE.Vector3(-Math.sin(curYaw), 0, -Math.cos(curYaw)).normalize();
    const p0 = curPos.clone();
    const p1 = curPos.clone().addScaledVector(fwd, 60);
    p1.y = Math.max(44, curPos.y * 0.9);

    // Wide scenic base leg strictly over open turquoise bay (+X, +Z), well clear of hills
    const entrySideX = Math.max(85, Math.min(195, Math.abs(curPos.x) + 70));
    const p2 = new THREE.Vector3(entrySideX, 34.0, 155);
    const p3 = new THREE.Vector3(46, 16.0, 215);
    // Final aligned glide slope heading -Z toward bay touchdown zone
    const p4 = new THREE.Vector3(22, 4.8, 145);
    const p5 = new THREE.Vector3(16, WATER_Y, 92); // Touchdown splash!
    const p6 = new THREE.Vector3(11, WATER_Y, 44); // Decelerate on water
    const p7 = new THREE.Vector3(3.2, WATER_Y, 15); // Gentle S-curve into pier
    const p8 = new THREE.Vector3(0, WATER_Y, 0); // Exact 1946 docked berth!

    return new THREE.CatmullRomCurve3([p0, p1, p2, p3, p4, p5, p6, p7, p8], false, 'centripetal', 0.5);
  }

  function applyTransform(timeSec) {
    plane.root.position.copy(pos);

    // Subtle ocean bobbing when on water, micro aerodynamic float in air
    if (pos.y <= WATER_Y + 0.6) {
      const waveFade = THREE.MathUtils.clamp(1.0 - speedMps / 25.0, 0.25, 1.0);
      plane.root.position.y += Math.sin(timeSec * 1.15) * 0.11 * waveFade;
      plane.root.rotation.order = 'YXZ';
      plane.root.rotation.set(
        pitch + Math.cos(timeSec * 0.78) * 0.008 * waveFade,
        yaw,
        roll + Math.sin(timeSec * 0.92) * 0.013 * waveFade
      );
    } else {
      plane.root.position.y += Math.sin(timeSec * 0.9) * 0.22;
      plane.root.rotation.order = 'YXZ';
      plane.root.rotation.set(pitch, yaw, roll);
    }

    forward.set(-Math.sin(yaw), 0, -Math.cos(yaw)).normalize();
  }

  // Initial docked state
  plane.setDoorOpen(true);
  plane.setAllTargetRpm(0);
  applyTransform(0);

  return {
    getMode: () => mode,
    getPosition: () => pos,
    getForward: () => forward,
    getYaw: () => yaw,
    getSpeedKnots: () => speedMps * 1.94384,
    getAltitudeMeters: () => Math.max(0, pos.y - WATER_Y),

    setManualSteer(val) {
      manualSteer = THREE.MathUtils.clamp(val, -1, 1);
    },
    setDirectorSteer(val) {
      directorSteer = val === null ? null : THREE.MathUtils.clamp(val, -1, 1);
    },

    startTakeoff() {
      if (mode !== 'DOCKED') return false;
      mode = 'AUTO_TAKEOFF';
      phaseTimer = 0;
      curveT = 0;
      activeCurve = buildTakeoffCurve();
      curveDuration = 12.5;
      takeoffStartYaw = yaw;
      plane.setDoorOpen(false);
      return true;
    },

    startLanding() {
      if (mode !== 'CRUISE' && mode !== 'AUTO_TAKEOFF') return false;
      mode = 'AUTO_LANDING';
      phaseTimer = 0;
      curveT = 0;
      splashTriggered = false;
      activeCurve = buildLandingCurve(pos, yaw);
      const len = activeCurve.getLength();
      curveDuration = THREE.MathUtils.clamp(len / 24.0, 16.0, 24.0);
      plane.setDoorOpen(false);
      return true;
    },

    resetDocked() {
      mode = 'DOCKED';
      phaseTimer = 0;
      pos.set(0, WATER_Y, 0);
      yaw = 0;
      pitch = 0;
      roll = 0;
      speedMps = 0;
      directorSteer = null;
      plane.setAllTargetRpm(0);
      plane.setDoorOpen(true);
      applyTransform(0);
    },

    update(dt, timeSec, blueprintFactor) {
      phaseTimer += dt;

      if (mode === 'DOCKED') {
        pos.lerp(new THREE.Vector3(0, WATER_Y, 0), Math.min(1, dt * 3));
        yaw = normalizeAngle(yaw + normalizeAngle(0 - yaw) * Math.min(1, dt * 3));
        pitch = THREE.MathUtils.lerp(pitch, 0, Math.min(1, dt * 4));
        roll = THREE.MathUtils.lerp(roll, 0, Math.min(1, dt * 4));
        speedMps = 0;
        plane.setAllTargetRpm(0);
      } else if (mode === 'AUTO_TAKEOFF') {
        // Stage 1 (0..2.4s): Door & ramp close
        if (phaseTimer < 2.2) {
          speedMps = 0;
        }
        // Stage 2 (2.2..5.4s): Sequential engine ignition (L2 -> L1 -> R1 -> R2)
        else if (phaseTimer < 5.4) {
          const st = phaseTimer - 2.2;
          if (st > 0.0) plane.setEngineTargetRpm(0, 1400);
          if (st > 0.65) plane.setEngineTargetRpm(1, 1400);
          if (st > 1.3) plane.setEngineTargetRpm(2, 1400);
          if (st > 1.95) plane.setEngineTargetRpm(3, 1400);
          speedMps = 0;
        }
        // Stage 3 (5.4s..end): Throttle up -> taxi clear -> accelerate -> lift off!
        else {
          plane.setAllTargetRpm(2350);
          const moveTime = phaseTimer - 5.4;
          const rawU = THREE.MathUtils.clamp(moveTime / curveDuration, 0, 1);
          // Smooth ease-in acceleration on water, steady climb speed in air
          const u = rawU < 0.45 ? (rawU / 0.45) * (rawU / 0.45) * 0.35 : 0.35 + ((rawU - 0.45) / 0.55) * 0.65;

          const prevPos = pos.clone();
          const newPos = activeCurve.getPointAt(THREE.MathUtils.clamp(u, 0, 1));
          const tan = activeCurve.getTangentAt(THREE.MathUtils.clamp(u, 0, 1));

          pos.copy(newPos);
          speedMps = dt > 0 ? prevPos.distanceTo(newPos) / dt : 0;

          const targetYaw = Math.atan2(-tan.x, -tan.z);
          yaw = normalizeAngle(yaw + normalizeAngle(targetYaw - yaw) * Math.min(1, dt * 4.5));

          const climbPitch = Math.atan2(tan.y, Math.hypot(tan.x, tan.z)) * 0.85;
          pitch = THREE.MathUtils.lerp(pitch, THREE.MathUtils.clamp(climbPitch, -4 * DEG, 12 * DEG), Math.min(1, dt * 4));
          const targetRoll = normalizeAngle(targetYaw - yaw) * 1.4;
          roll = THREE.MathUtils.lerp(roll, THREE.MathUtils.clamp(targetRoll, -12 * DEG, 12 * DEG), Math.min(1, dt * 3));

          if (rawU >= 1.0) {
            mode = 'CRUISE';
            phaseTimer = 0;
            speedMps = CRUISE_SPEED_MPS;
            plane.setAllTargetRpm(1950);
          }
        }
      } else if (mode === 'CRUISE') {
        plane.setAllTargetRpm(1950);
        speedMps = THREE.MathUtils.lerp(speedMps, CRUISE_SPEED_MPS, Math.min(1, dt * 2.0));

        // Combine manual A/D or Director steer + gentle soft boundary turn if flying >420m from bay
        let steer = directorSteer !== null ? directorSteer : manualSteer;
        const distFromOrigin = Math.hypot(pos.x, pos.z);
        if (distFromOrigin > 390 && Math.abs(steer) < 0.05) {
          const toCenterYaw = Math.atan2(pos.x, pos.z); // heading back toward (0,0)
          const diff = normalizeAngle(toCenterYaw - yaw);
          steer = THREE.MathUtils.clamp(-diff * 1.1, -0.7, 0.7);
        }

        // Left (-1) => turn +yaw, bank +roll; Right (+1) => turn -yaw, bank -roll
        const turnRate = -steer * 0.52;
        yaw = normalizeAngle(yaw + turnRate * dt);
        const targetRoll = -steer * 24 * DEG;
        roll = THREE.MathUtils.lerp(roll, targetRoll, Math.min(1, dt * 3.2));
        pitch = THREE.MathUtils.lerp(pitch, 0.015, Math.min(1, dt * 2.5));

        pos.x += -Math.sin(yaw) * speedMps * dt;
        pos.z += -Math.cos(yaw) * speedMps * dt;
        pos.y = THREE.MathUtils.lerp(pos.y, CRUISE_ALT, Math.min(1, dt * 1.6));
      } else if (mode === 'AUTO_LANDING') {
        // Phase A: Follow smooth approach -> touchdown -> taxi to pier
        if (curveT < 1.0) {
          // Decelerate smoothly during final 35% of the curve (water taxi & docking)
          const pace = curveT > 0.65 ? THREE.MathUtils.lerp(1.0, 0.28, (curveT - 0.65) / 0.35) : 1.0;
          curveT = Math.min(1.0, curveT + (dt / curveDuration) * pace);

          const prevPos = pos.clone();
          const newPos = activeCurve.getPointAt(curveT);
          const tan = activeCurve.getTangentAt(curveT);

          // Trigger dramatic water splash burst the moment the hull kisses the bay!
          if (!splashTriggered && prevPos.y > WATER_Y + 0.45 && newPos.y <= WATER_Y + 0.45) {
            splashTriggered = true;
            const fwdSplash = new THREE.Vector3(-Math.sin(yaw), 0, -Math.cos(yaw)).normalize();
            waterEffects.triggerSplashBurst(newPos, fwdSplash);
          }

          pos.copy(newPos);
          speedMps = dt > 0 ? prevPos.distanceTo(newPos) / dt : 0;

          // Engine throttle down smoothly after touchdown
          if (curveT < 0.62) {
            plane.setAllTargetRpm(1450);
          } else if (curveT < 0.92) {
            plane.setAllTargetRpm(820);
          } else {
            plane.setAllTargetRpm(380);
          }

          // Align yaw to tangent, then blend smoothly to exact 0° pier heading near end
          let targetYaw = Math.atan2(-tan.x, -tan.z);
          if (curveT > 0.88) {
            const blend = (curveT - 0.88) / 0.12;
            targetYaw = normalizeAngle(targetYaw + normalizeAngle(0 - targetYaw) * blend);
          }
          const yawDiff = normalizeAngle(targetYaw - yaw);
          yaw = normalizeAngle(yaw + yawDiff * Math.min(1, dt * 5.0));

          const onWater = pos.y <= WATER_Y + 0.6;
          const glidePitch = onWater ? 0.02 * (speedMps / 25) : Math.atan2(tan.y, Math.hypot(tan.x, tan.z)) * 0.7;
          pitch = THREE.MathUtils.lerp(pitch, THREE.MathUtils.clamp(glidePitch, -6 * DEG, 6 * DEG), Math.min(1, dt * 4));
          const targetRoll = onWater ? 0 : THREE.MathUtils.clamp(yawDiff * 1.9, -22 * DEG, 22 * DEG);
          roll = THREE.MathUtils.lerp(roll, targetRoll, Math.min(1, dt * 3.5));

          if (curveT >= 1.0) {
            phaseTimer = 0; // Start docking shutdown countdown
          }
        } else {
          // Phase B (0..3.6s after stopping at pier): Sequential engine shutdown -> open door & deploy ladder
          pos.set(0, WATER_Y, 0);
          yaw = normalizeAngle(yaw + normalizeAngle(0 - yaw) * Math.min(1, dt * 4));
          pitch = THREE.MathUtils.lerp(pitch, 0, Math.min(1, dt * 4));
          roll = THREE.MathUtils.lerp(roll, 0, Math.min(1, dt * 4));
          speedMps = 0;

          if (phaseTimer > 0.0) plane.setEngineTargetRpm(0, 0);
          if (phaseTimer > 0.45) plane.setEngineTargetRpm(3, 0);
          if (phaseTimer > 0.9) plane.setEngineTargetRpm(1, 0);
          if (phaseTimer > 1.35) plane.setEngineTargetRpm(2, 0);
          if (phaseTimer > 1.8) plane.setDoorOpen(true);

          if (phaseTimer > 3.8) {
            mode = 'DOCKED';
            phaseTimer = 0;
          }
        }
      }

      applyTransform(timeSec);

      // Update ocean wake & spray particles
      waterEffects.update(dt, pos, forward, speedMps * 1.94384, Math.max(0, pos.y - WATER_Y), blueprintFactor);
    },
  };
}
