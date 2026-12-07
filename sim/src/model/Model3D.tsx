// Lerna in 3D, in millimetres, for renders and the pitch video.
// /model?view=iso|front|back|side|exploded&screen=face|question|music&spin=1&labels=0
// Parts and sizes follow docs/HARDWARE.md (2.4" ILI9341 module, DMA45-8 speakers, ESP32-S3 DevKit, INMP441, 2x MAX98357A).

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { CSS2DObject, CSS2DRenderer } from "three/examples/jsm/renderers/CSS2DRenderer.js";

const W = 190; // width
const H = 100; // height
const D = 80; // depth at the bottom
const TILT = (15 * Math.PI) / 180; // front face leans back 15 degrees
const TOP_FRONT = D / 2 - H * Math.tan(TILT); // z of the face's top edge
const BEVEL = 5;

const SHELL = 0xe3d8c5;
const SHELL_DARK = 0xd5cab8;
const INK = 0x2a2622;
const ORANGE = 0xf07a32;

function params() {
  const p = new URLSearchParams(location.search);
  return {
    view: p.get("view") ?? "iso",
    screen: p.get("screen") ?? "face",
    spin: p.get("spin") === "1",
    labels: p.get("labels") !== "0",
    bg: p.get("bg") ?? "#efe8dd",
  };
}

function roundedRect(w: number, h: number, r: number) {
  const s = new THREE.Shape();
  s.moveTo(-w / 2 + r, -h / 2);
  s.lineTo(w / 2 - r, -h / 2);
  s.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
  s.lineTo(w / 2, h / 2 - r);
  s.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
  s.lineTo(-w / 2 + r, h / 2);
  s.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
  s.lineTo(-w / 2, -h / 2 + r);
  s.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
  return s;
}

function slab(w: number, h: number, t: number, r: number, mat: THREE.Material) {
  const g = new THREE.ExtrudeGeometry(roundedRect(w, h, r), { depth: t, bevelEnabled: true, bevelSize: 0.6, bevelThickness: 0.6, bevelSegments: 3, curveSegments: 10 });
  const m = new THREE.Mesh(g, mat);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

function grilleTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const g = c.getContext("2d")!;
  g.fillStyle = "#cfc3b0";
  g.fillRect(0, 0, 512, 512);
  g.fillStyle = "#3a332c";
  const step = 22;
  for (let y = step / 2; y < 512; y += step)
    for (let x = step / 2 + ((y / step) % 2 ? step / 2 : 0); x < 512; x += step) {
      if ((x - 256) ** 2 + (y - 256) ** 2 > 236 ** 2) continue;
      g.beginPath();
      g.arc(x, y, 6.2, 0, Math.PI * 2);
      g.fill();
    }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function label(text: string, sub = "") {
  const el = document.createElement("div");
  el.className = "m-label";
  el.innerHTML = `<b>${text}</b>${sub ? `<small>${sub}</small>` : ""}`;
  return new CSS2DObject(el);
}

function pcb(w: number, h: number, color: number, t = 1.6) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, t), new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.1 }));
  m.castShadow = true;
  return m;
}

export function Model3D() {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const opt = params();
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    renderer.setSize(el.clientWidth, el.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.92;
    el.appendChild(renderer.domElement);
    const labels = new CSS2DRenderer();
    labels.setSize(el.clientWidth, el.clientHeight);
    labels.domElement.className = "m-labels";
    el.appendChild(labels.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(opt.bg);
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.55;

    const camera = new THREE.PerspectiveCamera(28, el.clientWidth / el.clientHeight, 1, 5000);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.target.set(0, H / 2 - 4, 0);

    const key = new THREE.DirectionalLight(0xffffff, 2.2);
    key.position.set(-180, 320, 260);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    Object.assign(key.shadow.camera, { left: -250, right: 250, top: 250, bottom: -250, near: 10, far: 900 });
    key.shadow.radius = 6;
    scene.add(key);
    scene.add(new THREE.HemisphereLight(0xfffaf0, 0xd8cbb8, 0.6));

    const ground = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), new THREE.ShadowMaterial({ opacity: 0.22 }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -BEVEL - 3;
    ground.receiveShadow = true;
    scene.add(ground);

    const exploded = opt.view === "exploded";
    const device = new THREE.Group();
    scene.add(device);

    // ---- shell: side profile extruded across the width, rounded edges
    const profile = new THREE.Shape();
    profile.moveTo(-D / 2, 0);
    profile.lineTo(D / 2, 0);
    profile.lineTo(D / 2, H);
    profile.lineTo(-TOP_FRONT, H);
    profile.lineTo(-D / 2, 0);
    const shellGeo = new THREE.ExtrudeGeometry(profile, { depth: W - 2 * BEVEL, bevelEnabled: true, bevelSize: BEVEL, bevelThickness: BEVEL, bevelSegments: 8, curveSegments: 12 });
    shellGeo.rotateY(Math.PI / 2);
    shellGeo.translate(-(W - 2 * BEVEL) / 2, 0, 0);
    const shellMat = new THREE.MeshPhysicalMaterial({ color: SHELL, roughness: 0.62, clearcoat: 0.15, transparent: exploded, opacity: exploded ? 0.22 : 1 });
    const shell = new THREE.Mesh(shellGeo, shellMat);
    if (exploded && opt.labels) {
      const l = label("Carcasă printată 3D", "PLA, 190 × 100 × 80 mm");
      l.position.set(-60, H + 18, -20);
      device.add(l);
    }
    shell.castShadow = !exploded;
    shell.receiveShadow = true;
    device.add(shell);

    // ---- the front face as its own frame: x right, y up along the face, z out of it
    const faceLen = H / Math.cos(TILT);
    const face = new THREE.Group();
    face.position.set(0, H / 2, (D / 2 + TOP_FRONT) / 2 + BEVEL * 0.98);
    face.rotation.x = -TILT;
    device.add(face);
    const faceOut = new THREE.Group(); // parts that come off with the faceplate in the exploded view
    face.add(faceOut);

    if (exploded) {
      const plate = slab(W - 6, faceLen - 6, 3, 10, new THREE.MeshPhysicalMaterial({ color: SHELL, roughness: 0.6 }));
      if (opt.labels) {
        const l = label("Fața: ecran, grile, butoane", "");
        l.position.set(0, faceLen / 2 + 6, 0);
        faceOut.add(l);
      }
      plate.position.z = -3;
      faceOut.add(plate);
    }

    const grille = grilleTexture();
    for (const sx of [-62, 62]) {
      const rim = new THREE.Mesh(new THREE.TorusGeometry(25.5, 1.4, 16, 80), new THREE.MeshStandardMaterial({ color: SHELL_DARK, roughness: 0.5 }));
      rim.position.set(sx, 0, 0.2);
      faceOut.add(rim);
      const disc = new THREE.Mesh(new THREE.CircleGeometry(24.5, 96), new THREE.MeshStandardMaterial({ map: grille, roughness: 0.8 }));
      disc.position.set(sx, 0, 0.1);
      disc.receiveShadow = true;
      faceOut.add(disc);
    }

    // screen: bezel, panel with a real screenshot of the simulator, glass
    const bezel = slab(66, 54, 1.4, 6, new THREE.MeshPhysicalMaterial({ color: 0x161412, roughness: 0.25, clearcoat: 0.8 }));
    bezel.position.set(0, 12, -0.6);
    faceOut.add(bezel);
    const shot = new THREE.TextureLoader().load(`/screens/${opt.screen}.png?v=${Date.now()}`); // never the browser cache: the screens get re-shot
    shot.colorSpace = THREE.SRGBColorSpace;
    shot.anisotropy = 8;
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(48.96, 36.72), new THREE.MeshBasicMaterial({ map: shot, toneMapped: false }));
    panel.position.set(0, 13, 1.45);
    faceOut.add(panel);
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(60, 48), new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.08, roughness: 0.05, clearcoat: 1 }));
    glass.position.set(0, 12, 1.6);
    faceOut.add(glass);

    // four small direction buttons in a diamond + A + B (plain 6 x 6 tactile switches under round caps)
    const keyMat = new THREE.MeshPhysicalMaterial({ color: 0x3a3530, roughness: 0.45, clearcoat: 0.3 });
    for (const [dx, dy] of [[0, 8.5], [-8.5, 0], [8.5, 0], [0, -8.5]]) {
      const k = new THREE.Mesh(new THREE.CylinderGeometry(3.6, 3.6, 2.6, 32), keyMat);
      k.rotation.x = Math.PI / 2;
      k.position.set(-18 + dx, -30 + dy, 1.3);
      k.castShadow = true;
      faceOut.add(k);
    }
    const btn = (x: number, y: number, color: number) => {
      const b = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 5.6, 3, 40), new THREE.MeshPhysicalMaterial({ color, roughness: 0.35, clearcoat: 0.6 }));
      b.rotation.x = Math.PI / 2;
      b.position.set(x, y, 1.5);
      b.castShadow = true;
      faceOut.add(b);
    };
    btn(30, -30, ORANGE);
    btn(12, -30, 0x6b7480);

    // microphone holes and the status LED, above the screen
    for (const mx of [-3, 0, 3]) {
      const hole = new THREE.Mesh(new THREE.CircleGeometry(0.7, 20), new THREE.MeshBasicMaterial({ color: 0x1b1815 }));
      hole.position.set(mx, 43.5, 0.05);
      faceOut.add(hole);
    }
    const led = new THREE.Mesh(new THREE.CircleGeometry(1.2, 24), new THREE.MeshBasicMaterial({ color: 0x5ee6b0 }));
    led.position.set(-10, 43.5, 0.06);
    faceOut.add(led);

    // logo on the top surface
    const logoC = document.createElement("canvas");
    logoC.width = 512;
    logoC.height = 128;
    const lg = logoC.getContext("2d")!;
    lg.fillStyle = "#e8682a";
    lg.font = "900 96px Nunito, sans-serif";
    lg.textAlign = "center";
    lg.textBaseline = "middle";
    lg.fillText("lerna", 256, 70);
    const logoTex = new THREE.CanvasTexture(logoC);
    logoTex.colorSpace = THREE.SRGBColorSpace;
    const logo = new THREE.Mesh(new THREE.PlaneGeometry(44, 11), new THREE.MeshBasicMaterial({ map: logoTex, transparent: true }));
    logo.rotation.x = -Math.PI / 2;
    logo.position.set(0, H + BEVEL + 0.05, (TOP_FRONT - D / 2) / 2);
    if (!exploded) device.add(logo);

    // back: USB-C and a vent grid
    const back = new THREE.Group();
    back.position.set(0, 0, -D / 2 - BEVEL - 0.05);
    back.rotation.y = Math.PI;
    device.add(back);
    const usb = slab(9.2, 3.4, 0.4, 1.6, new THREE.MeshStandardMaterial({ color: 0x111111 }));
    usb.position.set(0, 14, 0);
    back.add(usb);
    for (let i = 0; i < 9; i++) {
      const v = slab(3, 26, 0.3, 1.4, new THREE.MeshStandardMaterial({ color: 0x8e8475 }));
      v.position.set(-24 + i * 6, 58, 0);
      back.add(v);
    }

    // feet
    for (const fx of [-78, 78])
      for (const fz of [-30, 30]) {
        const f = new THREE.Mesh(new THREE.CylinderGeometry(5, 5, 3, 24), new THREE.MeshStandardMaterial({ color: 0x2b2826, roughness: 0.9 }));
        f.position.set(fx, -BEVEL - 1.5, fz);
        device.add(f);
      }

    // ---- the inside, shown in the exploded view: layers pulled out along the face normal
    if (exploded) {
      faceOut.position.z = 165;
      const inside = new THREE.Group();
      face.add(inside);
      const put = (o: THREE.Object3D, x: number, y: number, z: number) => {
        o.position.set(x, y, z);
        inside.add(o);
      };
      const tag = (text: string, sub: string, x: number, y: number, z: number) => opt.labels && put(label(text, sub), x, y, z);
      // layer 1: screen module 70.5 x 43.3 and the button board
      const lcd = pcb(70.5, 43.3, 0x1f5f3a);
      put(lcd, 0, 12, 118);
      const lcdPanel = new THREE.Mesh(new THREE.PlaneGeometry(48.96, 36.72), new THREE.MeshBasicMaterial({ map: shot, toneMapped: false }));
      put(lcdPanel, 0, 13, 119);
      tag("Ecran TFT 2,4\"", "320 × 240, ILI9341, SPI", 0, 46, 118);
      put(pcb(64, 24, 0x2d6a4f), 4, -31, 118);
      tag("Placa cu butoane", "4 direcții + A + B", 4, -50, 118);
      // layer 2: speakers DMA45-8
      for (const sx of [-62, 62]) {
        const spk = new THREE.Group();
        spk.add(slab(45, 45, 2, 6, new THREE.MeshStandardMaterial({ color: 0x2a2a2a, metalness: 0.4, roughness: 0.4 })));
        const cone = new THREE.Mesh(new THREE.CylinderGeometry(19, 9, 8, 48, 1, true), new THREE.MeshStandardMaterial({ color: 0xb8bcc2, metalness: 0.8, roughness: 0.3, side: THREE.DoubleSide }));
        cone.rotation.x = Math.PI / 2;
        cone.position.z = 1;
        spk.add(cone);
        const magnet = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 12, 40), new THREE.MeshStandardMaterial({ color: 0x555a60, metalness: 0.7, roughness: 0.3 }));
        magnet.rotation.x = Math.PI / 2;
        magnet.position.z = -8;
        spk.add(magnet);
        put(spk, sx, 0, 78);
      }
      tag("2 × difuzor Dayton DMA45-8", "45 mm, câte o cameră închisă", -62, 34, 78);
      // layer 3: electronics
      put(pcb(18, 18, 0x3d2b6b), -40, -30, 40);
      put(pcb(18, 18, 0x3d2b6b), 40, -30, 40);
      tag("2 × amplificator MAX98357A", "I2S, stereo", 40, -48, 40);
      put(pcb(14, 14, 0x1c2a6b), 0, 42, 40);
      tag("Microfon I2S INMP441", "", 0, 56, 40);
      put(pcb(63.3, 25.4, 0x161616), 0, 4, 40);
      const can = new THREE.Mesh(new THREE.BoxGeometry(18, 25, 3), new THREE.MeshStandardMaterial({ color: 0xcfd3d8, metalness: 0.9, roughness: 0.25 }));
      put(can, 14, 4, 42);
      tag("ESP32-S3", "Wi-Fi, legătura cu creierul AI", -52, 4, 40);
      // layer 4: power, at the back
      put(pcb(14, 12, 0x223355), 0, -38, -10);
      tag("Intrare USB-C, 5 V", "", 0, -52, -10);
    }

    // ---- camera per view
    const views: Record<string, [number, number, number]> = {
      iso: [-300, 190, 420],
      front: [0, 92, 520],
      back: [260, 170, -420],
      side: [560, 110, 40],
      exploded: [-560, 250, 330],
      top: [0, 560, 120],
    };
    const [cx, cy, cz] = views[opt.view] ?? views.iso;
    camera.position.set(cx, cy, cz);
    if (exploded) controls.target.set(0, 52, 95);
    controls.update();

    let raf = 0;
    const t0 = performance.now();
    const loop = () => {
      if (opt.spin) {
        const a = ((performance.now() - t0) / 1000) * 0.35;
        const r = Math.hypot(cx, cz);
        camera.position.set(Math.sin(a - 0.6) * r, cy, Math.cos(a - 0.6) * r);
        camera.lookAt(controls.target);
      } else controls.update();
      renderer.render(scene, camera);
      labels.render(scene, camera);
      raf = requestAnimationFrame(loop);
    };
    loop();
    const onResize = () => {
      camera.aspect = el.clientWidth / el.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(el.clientWidth, el.clientHeight);
      labels.setSize(el.clientWidth, el.clientHeight);
    };
    window.addEventListener("resize", onResize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      renderer.dispose();
      el.innerHTML = "";
    };
  }, []);

  return <div ref={host} className="model3d" />;
}
