/**
 * Women's Menstrual Health & Wellness 3D Animation in Three.js
 * Features a breathing 3D blooming lotus flower, a 28-bead 4-phase menstrual cycle ring,
 * orbiting lunar-phase spheres, and botanical sage leaves (with Canvas 2D fallback).
 */

const THREE_CDN = "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js";

function prefersReducedMotion() {
  return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function phaseColorForDay(dayIndex, totalDays = 28) {
  const ratio = dayIndex / totalDays;
  if (ratio < 5 / 28) return 0xd9385a; // Menstrual (Coral-Rose)
  if (ratio < 13 / 28) return 0xf29ab2; // Follicular (Blush-Peach)
  if (ratio < 17 / 28) return 0x3b9170; // Ovulatory Window (Sage-Emerald)
  return 0x8b6ae0; // Luteal (Iris-Lavender)
}

function initFallbackCanvas(canvas, variant) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  let rafId = 0;
  const resize = () => {
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(rect.width * (window.devicePixelRatio || 1)));
    canvas.height = Math.max(200, Math.floor(rect.height * (window.devicePixelRatio || 1)));
  };
  resize();
  window.addEventListener("resize", resize);

  const start = performance.now();
  const draw = (now) => {
    const t = (now - start) * 0.001;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const cx = variant === "hero" ? w * 0.62 : w * 0.5;
    const cy = h * 0.5;
    const baseR = Math.min(w, h) * 0.28;
    const breathe = 1 + Math.sin(t * 1.4) * 0.04;

    // 28-day phase beads
    for (let i = 0; i < 28; i++) {
      const a = (i / 28) * Math.PI * 2 + t * 0.12;
      const x = cx + Math.cos(a) * baseR * breathe;
      const y = cy + Math.sin(a) * baseR * breathe;
      ctx.beginPath();
      ctx.arc(x, y, Math.max(4, baseR * 0.045), 0, Math.PI * 2);
      const hex = phaseColorForDay(i).toString(16).padStart(6, "0");
      ctx.fillStyle = `#${hex}88`;
      ctx.fill();
    }

    // Center blooming lotus petals
    const petalCount = 8;
    for (let p = 0; p < petalCount; p++) {
      const a = (p / petalCount) * Math.PI * 2 + t * 0.08;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(a);
      ctx.beginPath();
      ctx.ellipse(0, -baseR * 0.32 * breathe, baseR * 0.16, baseR * 0.34, 0, 0, Math.PI * 2);
      ctx.fillStyle = p % 2 === 0 ? "rgba(217, 56, 90, 0.22)" : "rgba(139, 106, 224, 0.20)";
      ctx.fill();
      ctx.restore();
    }

    if (!prefersReducedMotion()) {
      rafId = requestAnimationFrame(draw);
    }
  };
  rafId = requestAnimationFrame(draw);

  window.addEventListener("beforeunload", () => cancelAnimationFrame(rafId), { once: true });
}

export async function mountWellness3D(canvasId, variant = "hero") {
  const canvas = document.getElementById(canvasId);
  if (!canvas || prefersReducedMotion()) return;

  try {
    const THREE = await import(THREE_CDN);
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(300, rect.width || window.innerWidth);
    const height = Math.max(240, rect.height || window.innerHeight);

    const renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: true,
      powerPreference: "low-power",
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height, false);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.z = variant === "hero" ? 8.6 : 10.2;

    const ambient = new THREE.AmbientLight(0xffffff, 1.55);
    scene.add(ambient);

    const roseKey = new THREE.DirectionalLight(0xffdbe4, 2.1);
    roseKey.position.set(5, 6, 7);
    scene.add(roseKey);

    const lavenderRim = new THREE.DirectionalLight(0xd9ccff, 1.45);
    lavenderRim.position.set(-5, -4, 4);
    scene.add(lavenderRim);

    const rootGroup = new THREE.Group();
    if (variant === "hero") {
      rootGroup.position.set(1.25, -0.05, 0);
    }
    scene.add(rootGroup);

    // 1. Center 3D Blooming Lotus Sculpture (Women's Wellness & Vitality Emblem)
    const lotusGroup = new THREE.Group();
    lotusGroup.rotation.x = 0.42;
    rootGroup.add(lotusGroup);

    const coreGeo = new THREE.SphereGeometry(0.42, 28, 28);
    const coreMat = new THREE.MeshStandardMaterial({
      color: 0xffd1dc,
      emissive: 0xd9385a,
      emissiveIntensity: 0.25,
      roughness: 0.2,
      metalness: 0.15,
      transparent: true,
      opacity: variant === "hero" ? 0.92 : 0.65,
    });
    const lotusCore = new THREE.Mesh(coreGeo, coreMat);
    lotusGroup.add(lotusCore);

    const petalGeo = new THREE.SphereGeometry(0.48, 24, 24);
    petalGeo.scale(0.52, 1.55, 0.22);
    petalGeo.translate(0, 0.62, 0);

    const petalLayers = [
      { count: 6, radius: 0.22, tilt: 0.48, scale: 0.85, color: 0xe84a6c, y: 0.05 },
      { count: 8, radius: 0.34, tilt: 0.86, scale: 1.08, color: 0xf49bb2, y: -0.04 },
      { count: 10, radius: 0.46, tilt: 1.18, scale: 1.24, color: 0xb59ae8, y: -0.14 },
    ];

    const animatedPetals = [];
    petalLayers.forEach((layer, layerIdx) => {
      for (let i = 0; i < layer.count; i++) {
        const angle = (i / layer.count) * Math.PI * 2 + layerIdx * 0.32;
        const pivot = new THREE.Group();
        pivot.rotation.y = angle;
        pivot.position.y = layer.y;

        const mat = new THREE.MeshStandardMaterial({
          color: layer.color,
          transparent: true,
          opacity: variant === "hero" ? 0.78 : 0.44,
          roughness: 0.25,
          metalness: 0.1,
        });
        const petal = new THREE.Mesh(petalGeo, mat);
        petal.position.z = layer.radius;
        petal.rotation.x = layer.tilt;
        petal.scale.setScalar(layer.scale);
        pivot.add(petal);
        lotusGroup.add(pivot);

        animatedPetals.push({
          mesh: petal,
          baseTilt: layer.tilt,
          phase: layerIdx * 0.7 + i * 0.4,
        });
      }
    });

    // 2. 28-Day 4-Phase Menstrual Cycle Bead Ring + Delicate Orbital Track
    const cycleRingGroup = new THREE.Group();
    cycleRingGroup.rotation.x = 0.58;
    cycleRingGroup.rotation.z = -0.22;
    rootGroup.add(cycleRingGroup);

    const trackGeo = new THREE.TorusGeometry(2.75, 0.025, 16, 120);
    const trackMat = new THREE.MeshStandardMaterial({
      color: 0xe5b3c0,
      transparent: true,
      opacity: variant === "hero" ? 0.55 : 0.3,
      roughness: 0.3,
    });
    cycleRingGroup.add(new THREE.Mesh(trackGeo, trackMat));

    const beadGeo = new THREE.SphereGeometry(0.12, 20, 20);
    const cycleBeads = [];
    for (let day = 0; day < 28; day++) {
      const angle = (day / 28) * Math.PI * 2;
      const isOvulationPeak = day === 13 || day === 14;
      const mat = new THREE.MeshStandardMaterial({
        color: phaseColorForDay(day, 28),
        emissive: isOvulationPeak ? 0x3b9170 : phaseColorForDay(day, 28),
        emissiveIntensity: isOvulationPeak ? 0.45 : 0.12,
        transparent: true,
        opacity: variant === "hero" ? 0.9 : 0.52,
        roughness: 0.2,
        metalness: 0.12,
      });
      const bead = new THREE.Mesh(beadGeo, mat);
      bead.position.set(Math.cos(angle) * 2.75, Math.sin(angle) * 2.75, 0);
      if (isOvulationPeak) {
        bead.scale.setScalar(1.45);
      } else if (day < 5) {
        bead.scale.setScalar(1.18);
      }
      cycleRingGroup.add(bead);
      cycleBeads.push({ mesh: bead, day, baseScale: bead.scale.x });
    }

    // 3. Outer Botanical Sage Leaves & Lunar Satellites
    const leafGeo = new THREE.SphereGeometry(0.24, 18, 18);
    leafGeo.scale(0.45, 1.35, 0.14);

    const outerGroup = new THREE.Group();
    outerGroup.rotation.x = -0.35;
    outerGroup.rotation.y = 0.35;
    rootGroup.add(outerGroup);

    const outerTrack = new THREE.Mesh(
      new THREE.TorusGeometry(3.65, 0.018, 12, 120),
      new THREE.MeshStandardMaterial({
        color: 0x789786,
        transparent: true,
        opacity: variant === "hero" ? 0.42 : 0.22,
      })
    );
    outerGroup.add(outerTrack);

    const floatingBotanicals = [];
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      const isLeaf = i % 2 === 0;
      const mesh = new THREE.Mesh(
        isLeaf ? leafGeo : new THREE.SphereGeometry(0.16, 20, 20),
        new THREE.MeshStandardMaterial({
          color: isLeaf ? 0x4ca885 : 0xdcd6ef,
          transparent: true,
          opacity: variant === "hero" ? 0.78 : 0.42,
          roughness: 0.25,
        })
      );
      mesh.position.set(Math.cos(a) * 3.65, Math.sin(a) * 3.65, (i % 3 - 1) * 0.25);
      mesh.rotation.z = a + Math.PI / 2;
      outerGroup.add(mesh);
      floatingBotanicals.push({ mesh, baseZ: mesh.position.z, phase: i * 0.8 });
    }

    let pointerX = 0;
    let pointerY = 0;
    const onMove = (e) => {
      pointerX = (e.clientX / window.innerWidth - 0.5) * 0.65;
      pointerY = (e.clientY / window.innerHeight - 0.5) * 0.55;
    };
    window.addEventListener("pointermove", onMove, { passive: true });

    const onResize = () => {
      const r = canvas.getBoundingClientRect();
      if (!r.width || !r.height) return;
      camera.aspect = r.width / r.height;
      camera.updateProjectionMatrix();
      renderer.setSize(r.width, r.height, false);
    };
    window.addEventListener("resize", onResize);

    let rafId = 0;
    const start = performance.now();
    const animate = (now) => {
      const t = (now - start) * 0.001;

      // Smooth pointer parallax on the entire women's health sculpture
      rootGroup.rotation.y += (pointerX * 0.7 - rootGroup.rotation.y) * 0.035;
      rootGroup.rotation.x += (-pointerY * 0.45 - rootGroup.rotation.x) * 0.035;

      // Calm breathing motion on the blooming lotus
      const breath = Math.sin(t * 1.25);
      lotusGroup.rotation.y = t * 0.16;
      lotusCore.scale.setScalar(1 + breath * 0.07);
      animatedPetals.forEach((p) => {
        p.mesh.rotation.x = p.baseTilt + Math.sin(t * 1.25 + p.phase) * 0.06;
      });

      // Gentle cycle orbit & subtle wave pulse around the 28 days
      cycleRingGroup.rotation.z = -0.22 + t * 0.1;
      const activeIndex = Math.floor((t * 2.2) % 28);
      cycleBeads.forEach((b) => {
        const pulse = b.day === activeIndex ? 1.35 : 1.0;
        b.mesh.scale.setScalar(b.baseScale * pulse);
      });

      // Outer botanical & lunar orbit
      outerGroup.rotation.z = -t * 0.07;
      floatingBotanicals.forEach((item) => {
        item.mesh.position.z = item.baseZ + Math.sin(t * 1.1 + item.phase) * 0.18;
      });

      renderer.render(scene, camera);
      rafId = requestAnimationFrame(animate);
    };
    rafId = requestAnimationFrame(animate);

    window.addEventListener(
      "beforeunload",
      () => {
        cancelAnimationFrame(rafId);
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("resize", onResize);
        renderer.dispose();
      },
      { once: true }
    );
  } catch {
    initFallbackCanvas(canvas, variant);
  }
}
