import * as THREE from 'three';

/**
 * Water wake & spray particle system for flying boat water takeoff, touchdown & taxi.
 * Spawns buoyant white foam rings on the sea surface and arcing water spray droplets.
 */
export function createWaterEffects(scene) {
  const MAX_PARTICLES = 420;

  const positions = new Float32Array(MAX_PARTICLES * 3);
  const velocities = new Float32Array(MAX_PARTICLES * 3);
  const ages = new Float32Array(MAX_PARTICLES);
  const lifetimes = new Float32Array(MAX_PARTICLES);
  const sizes = new Float32Array(MAX_PARTICLES);
  const isSpray = new Uint8Array(MAX_PARTICLES);

  for (let i = 0; i < MAX_PARTICLES; i++) {
    ages[i] = 999;
    lifetimes[i] = 1;
    positions[i * 3 + 1] = -100;
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));
  geo.setAttribute('aAlpha', new THREE.BufferAttribute(new Float32Array(MAX_PARTICLES), 1));

  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      uColor: { value: new THREE.Color('#eefaf9') },
    },
    vertexShader: /* glsl */ `
      attribute float aSize;
      attribute float aAlpha;
      varying float vAlpha;
      void main() {
        vAlpha = aAlpha;
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = aSize * (360.0 / max(1.0, -mvPosition.z));
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      varying float vAlpha;
      void main() {
        vec2 c = gl_PointCoord - vec2(0.5);
        float d = length(c);
        if (d > 0.5) discard;
        float soft = smoothstep(0.5, 0.08, d);
        gl_FragColor = vec4(uColor, soft * vAlpha);
      }
    `,
  });

  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  scene.add(points);

  let cursor = 0;
  let spawnAcc = 0;

  function spawnOne(x, y, z, vx, vy, vz, life, size, sprayFlag) {
    const idx = cursor;
    cursor = (cursor + 1) % MAX_PARTICLES;

    positions[idx * 3] = x;
    positions[idx * 3 + 1] = y;
    positions[idx * 3 + 2] = z;

    velocities[idx * 3] = vx;
    velocities[idx * 3 + 1] = vy;
    velocities[idx * 3 + 2] = vz;

    ages[idx] = 0;
    lifetimes[idx] = life;
    sizes[idx] = size;
    isSpray[idx] = sprayFlag ? 1 : 0;
  }

  return {
    /** Burst dramatic splash cloud on water touchdown */
    triggerSplashBurst(planePos, planeForward) {
      const right = new THREE.Vector3(-planeForward.z, 0, planeForward.x).normalize();
      for (let i = 0; i < 65; i++) {
        const side = i % 2 === 0 ? 1 : -1;
        const spread = 3.2 + Math.random() * 4.2;
        const along = (Math.random() - 0.5) * 14.0;
        const px = planePos.x + right.x * side * spread + planeForward.x * along;
        const pz = planePos.z + right.z * side * spread + planeForward.z * along;
        const vx = right.x * side * (4.5 + Math.random() * 6.5) - planeForward.x * (2 + Math.random() * 4);
        const vy = 3.2 + Math.random() * 5.8;
        const vz = right.z * side * (4.5 + Math.random() * 6.5) - planeForward.z * (2 + Math.random() * 4);
        spawnOne(px, 0.35, pz, vx, vy, vz, 1.3 + Math.random() * 0.9, 5.5 + Math.random() * 5.5, true);
      }
    },

    update(dt, planePos, planeForward, speedKnots, altitudeMeters, blueprintFactor) {
      points.visible = blueprintFactor < 0.7;

      // Spawn continuous V-wake foam & hull spray when skimming or taxiing on water
      const onWater = altitudeMeters < 2.2;
      if (onWater && speedKnots > 4.0) {
        const intensity = THREE.MathUtils.clamp(speedKnots / 65.0, 0.12, 1.6);
        spawnAcc += dt * (28 + intensity * 65);
        const right = new THREE.Vector3(-planeForward.z, 0, planeForward.x).normalize();

        while (spawnAcc >= 1.0) {
          spawnAcc -= 1.0;
          const side = Math.random() > 0.5 ? 1 : -1;
          const wakeOffset = 2.6 + Math.random() * 1.6;
          const backOffset = -2.0 - Math.random() * 8.0;

          // Surface foam V-wake
          const fx = planePos.x + right.x * side * wakeOffset + planeForward.x * backOffset;
          const fz = planePos.z + right.z * side * wakeOffset + planeForward.z * backOffset;
          spawnOne(
            fx,
            0.18,
            fz,
            right.x * side * (1.2 + intensity * 2.4),
            0.05,
            right.z * side * (1.2 + intensity * 2.4),
            2.6 + Math.random() * 1.4,
            5.0 + intensity * 6.0,
            false
          );

          // Arcing side spray droplets at medium/high water speed
          if (speedKnots > 18.0 && Math.random() < 0.55) {
            const sx = planePos.x + right.x * side * 3.4 + planeForward.x * (3.0 - Math.random() * 6.0);
            const sz = planePos.z + right.z * side * 3.4 + planeForward.z * (3.0 - Math.random() * 6.0);
            spawnOne(
              sx,
              0.3,
              sz,
              right.x * side * (3.0 + intensity * 5.0),
              1.6 + Math.random() * (2.8 * intensity),
              right.z * side * (3.0 + intensity * 5.0),
              0.85 + Math.random() * 0.55,
              3.5 + intensity * 3.2,
              true
            );
          }
        }
      }

      // Advance existing particles
      const alphaAttr = geo.attributes.aAlpha;
      const posAttr = geo.attributes.position;
      const sizeAttr = geo.attributes.aSize;

      for (let i = 0; i < MAX_PARTICLES; i++) {
        ages[i] += dt;
        const life = lifetimes[i];
        if (ages[i] >= life) {
          alphaAttr.array[i] = 0;
          positions[i * 3 + 1] = -100;
          continue;
        }
        const t = ages[i] / life;
        if (isSpray[i]) {
          velocities[i * 3 + 1] -= 9.8 * dt;
          positions[i * 3] += velocities[i * 3] * dt;
          positions[i * 3 + 1] = Math.max(0.05, positions[i * 3 + 1] + velocities[i * 3 + 1] * dt);
          positions[i * 3 + 2] += velocities[i * 3 + 2] * dt;
          alphaAttr.array[i] = Math.sin(t * Math.PI) * 0.62;
          sizeAttr.array[i] = sizes[i] * (0.8 + t * 0.9);
        } else {
          // Flat expanding wake foam
          velocities[i * 3] *= 1 - dt * 0.8;
          velocities[i * 3 + 2] *= 1 - dt * 0.8;
          positions[i * 3] += velocities[i * 3] * dt;
          positions[i * 3 + 1] = 0.16;
          positions[i * 3 + 2] += velocities[i * 3 + 2] * dt;
          alphaAttr.array[i] = (1.0 - t) * (1.0 - t) * 0.48;
          sizeAttr.array[i] = sizes[i] * (0.9 + t * 2.2);
        }
      }

      posAttr.needsUpdate = true;
      alphaAttr.needsUpdate = true;
      sizeAttr.needsUpdate = true;
    },
  };
}
