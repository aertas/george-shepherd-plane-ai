import * as THREE from 'three';

/**
 * 1946 Saturday Evening Post inspired sky dome + stylized tropical turquoise ocean shader.
 * Supports smooth Day <-> Dusk transitions via uDusk uniform (0 = sunny 1946 day, 1 = golden dusk).
 */
export function createSkyAndOcean(scene) {
  // --- Sky Dome ---
  const skyGeo = new THREE.SphereGeometry(900, 32, 24);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uDusk: { value: 0.0 },
      uSunDir: { value: new THREE.Vector3(-0.55, 0.48, -0.68).normalize() },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldDir;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldDir = normalize(wp.xyz);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uDusk;
      uniform vec3 uSunDir;
      varying vec3 vWorldDir;

      void main() {
        vec3 dir = normalize(vWorldDir);
        float h = clamp(dir.y, 0.0, 1.0);

        // 1946 Saturday Evening Post Day Palette (deep teal-blue zenith -> warm turquoise horizon)
        vec3 dayZenith  = vec3(0.055, 0.275, 0.445);
        vec3 dayMid     = vec3(0.145, 0.560, 0.675);
        vec3 dayHorizon = vec3(0.790, 0.905, 0.895);

        // Golden Tropical Dusk Palette
        vec3 duskZenith  = vec3(0.055, 0.050, 0.145);
        vec3 duskMid     = vec3(0.245, 0.165, 0.345);
        vec3 duskHorizon = vec3(0.955, 0.525, 0.285);

        vec3 zenith  = mix(dayZenith,  duskZenith,  uDusk);
        vec3 mid     = mix(dayMid,     duskMid,     uDusk);
        vec3 horizon = mix(dayHorizon, duskHorizon, uDusk);

        vec3 col = mix(horizon, mid, smoothstep(0.0, 0.28, h));
        col = mix(col, zenith, smoothstep(0.22, 0.82, h));

        // Soft sun glow
        float sunAmt = max(dot(dir, normalize(uSunDir)), 0.0);
        vec3 sunGlowCol = mix(vec3(1.0, 0.96, 0.84), vec3(1.0, 0.62, 0.28), uDusk);
        col += sunGlowCol * pow(sunAmt, 14.0) * mix(0.24, 0.62, uDusk);
        col += vec3(1.0, 0.98, 0.92) * pow(sunAmt, 320.0) * 1.1;

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  const skyMesh = new THREE.Mesh(skyGeo, skyMat);
  scene.add(skyMesh);

  // --- Stylized Tropical Ocean ---
  const oceanGeo = new THREE.PlaneGeometry(1600, 1600, 220, 220);
  oceanGeo.rotateX(-Math.PI / 2);

  const oceanMat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0.0 },
      uDusk: { value: 0.0 },
      uBlueprint: { value: 0.0 },
      uSunDir: { value: new THREE.Vector3(-0.55, 0.48, -0.68).normalize() },
      uFogColor: { value: new THREE.Color('#c8e5e3') },
      uFogDensity: { value: 0.00145 },
    },
    vertexShader: /* glsl */ `
      uniform float uTime;
      varying vec3 vWorldPos;
      varying float vWaveH;

      float wave(vec2 p, float t) {
        float w = 0.0;
        w += sin(p.x * 0.11 + p.y * 0.07 + t * 1.15) * 0.14;
        w += sin(p.x * -0.08 + p.y * 0.15 + t * 1.45) * 0.09;
        w += sin(p.x * 0.24 - p.y * 0.19 + t * 2.05) * 0.045;
        return w;
      }

      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        float distFade = 1.0 - smoothstep(180.0, 680.0, length(wp.xz));
        float h = wave(wp.xz, uTime) * distFade;
        wp.y += h;
        vWorldPos = wp.xyz;
        vWaveH = h;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uDusk;
      uniform float uBlueprint;
      uniform vec3 uSunDir;
      uniform vec3 uFogColor;
      uniform float uFogDensity;

      varying vec3 vWorldPos;
      varying float vWaveH;

      float microWave(vec2 p, float t) {
        float m = sin(p.x * 0.45 + p.y * 0.32 + t * 1.8) * 0.5;
        m += sin(p.x * -0.71 + p.y * 0.55 + t * 2.3) * 0.35;
        m += sin(p.x * 1.35 + p.y * -1.12 + t * 3.1) * 0.2;
        return m;
      }

      void main() {
        vec2 p = vWorldPos.xz;
        float eps = 0.35;
        float h0 = microWave(p, uTime);
        float hx = microWave(p + vec2(eps, 0.0), uTime);
        float hz = microWave(p + vec2(0.0, eps), uTime);

        vec3 N = normalize(vec3((h0 - hx) * 0.18, 1.0, (h0 - hz) * 0.18));
        vec3 V = normalize(cameraPosition - vWorldPos);
        vec3 L = normalize(uSunDir);

        // Shallow turquoise bay near origin <-> deeper ocean outward
        float dist = length(p);
        float shallow = 1.0 - smoothstep(18.0, 145.0, dist);

        vec3 dayShallow = vec3(0.11, 0.68, 0.69);
        vec3 dayDeep    = vec3(0.04, 0.31, 0.46);
        vec3 duskShallow = vec3(0.08, 0.24, 0.34);
        vec3 duskDeep    = vec3(0.04, 0.08, 0.18);

        vec3 baseCol = mix(
          mix(dayDeep, dayShallow, shallow),
          mix(duskDeep, duskShallow, shallow),
          uDusk
        );

        // Fresnel sky reflection
        float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.6);
        vec3 skyRefl = mix(vec3(0.60, 0.85, 0.88), vec3(0.88, 0.44, 0.28), uDusk);
        vec3 col = mix(baseCol, skyRefl, fresnel * 0.58);

        // Sun specular shimmer
        vec3 H = normalize(L + V);
        float spec = pow(max(dot(N, H), 0.0), 110.0);
        vec3 specCol = mix(vec3(1.0, 0.97, 0.86), vec3(1.0, 0.66, 0.32), uDusk);
        col += specCol * spec * mix(0.85, 1.25, uDusk);

        // Subtle wave crest highlight
        col += vec3(0.75, 0.96, 0.96) * smoothstep(0.14, 0.24, vWaveH) * (1.0 - uDusk) * 0.22;

        // Blueprint grid override when Blueprint mode is active
        if (uBlueprint > 0.01) {
          vec2 g = abs(fract(p / 6.0 - 0.5) - 0.5) / fwidth(p / 6.0);
          float line = 1.0 - min(min(g.x, g.y), 1.0);
          vec3 bpCol = mix(vec3(0.051, 0.047, 0.102), vec3(0.357, 0.361, 0.902), line * 0.45);
          col = mix(col, bpCol, uBlueprint);
        }

        // Exponential distance fog matching horizon
        float camDist = length(cameraPosition - vWorldPos);
        float fogFactor = 1.0 - exp(-pow(camDist * uFogDensity, 2.0));
        vec3 targetFog = mix(uFogColor, vec3(0.051, 0.047, 0.102), uBlueprint);
        col = mix(col, targetFog, clamp(fogFactor, 0.0, 1.0));

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const oceanMesh = new THREE.Mesh(oceanGeo, oceanMat);
  oceanMesh.receiveShadow = true;
  scene.add(oceanMesh);

  return {
    skyMesh,
    oceanMesh,
    update(timeSec, duskFactor, blueprintFactor, sunDir) {
      skyMat.uniforms.uDusk.value = duskFactor;
      skyMat.uniforms.uSunDir.value.copy(sunDir);

      oceanMat.uniforms.uTime.value = timeSec;
      oceanMat.uniforms.uDusk.value = duskFactor;
      oceanMat.uniforms.uBlueprint.value = blueprintFactor;
      oceanMat.uniforms.uSunDir.value.copy(sunDir);

      const dayFog = new THREE.Color('#c8e5e3');
      const duskFog = new THREE.Color('#c96b45');
      oceanMat.uniforms.uFogColor.value.copy(dayFog).lerp(duskFog, duskFactor);
    },
  };
}
