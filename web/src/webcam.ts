// Camera mode, loaded only when the visitor presses the button (a separate chunk).
// Pose estimation runs in this browser with MediaPipe Pose Landmarker (lite), Apache-2.0.
// Every file comes from this site's vendor/mediapipe/ directory: no CDN, no upload.

import { StepCounter, angleAt } from '../../export/stride-run.ts';

// MediaPipe's 33 landmarks (BlazePose): the ones used here
const L = { lShoulder: 11, rShoulder: 12, lHip: 23, rHip: 24, lKnee: 25, rKnee: 26, lAnkle: 27, rAnkle: 28, lHeel: 29, rHeel: 30, lToe: 31, rToe: 32 };
const BONES: [number, number][] = [
  [11, 12], [11, 23], [12, 24], [23, 24], [11, 13], [13, 15], [12, 14], [14, 16],
  [23, 25], [25, 27], [27, 29], [29, 31], [27, 31], [24, 26], [26, 28], [28, 30], [30, 32], [28, 32],
];

interface Landmark { x: number; y: number; z: number; visibility?: number }

export interface CameraUI {
  canvas: HTMLCanvasElement;
  cadence: HTMLElement;
  knee: HTMLElement;
  status: (s: string) => void;
}

/** Stats for automated checks (headless browser with a fake camera). */
export const stats = { frames: 0, detections: 0, inferMs: 0, knee: NaN, cadence: NaN, delegate: '' };

// MediaPipe's WASM prints informational lines ("INFO: Created TensorFlow Lite XNNPACK delegate...")
// through console.error. Show those as debug messages; real errors still go to console.error.
let consoleFiltered = false;
function filterInfoLogs() {
  if (consoleFiltered) return;
  consoleFiltered = true;
  const err = console.error.bind(console);
  console.error = (...args: unknown[]) => {
    const first = typeof args[0] === 'string' ? args[0] : '';
    if (/^(INFO:|I\d{4} |W\d{4} )/.test(first)) console.debug(...args);
    else err(...args);
  };
}

function vendorBase(): string {
  return new URL('vendor/mediapipe', document.baseURI).href;
}

async function createLandmarker(vision: any, base: string) {
  const fileset = await vision.FilesetResolver.forVisionTasks(base);
  const opts = (delegate: 'GPU' | 'CPU') => ({
    baseOptions: { modelAssetPath: `${base}/pose_landmarker_lite.task`, delegate },
    runningMode: 'VIDEO',
    numPoses: 1,
    minPoseDetectionConfidence: 0.5,
    minPosePresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  });
  const forced = new URLSearchParams(location.search).get('delegate')?.toUpperCase(); // ?delegate=cpu for testing
  if (forced === 'CPU') {
    stats.delegate = 'CPU';
    return vision.PoseLandmarker.createFromOptions(fileset, opts('CPU'));
  }
  try {
    const lm = await vision.PoseLandmarker.createFromOptions(fileset, opts('GPU'));
    stats.delegate = 'GPU';
    return lm;
  } catch {
    const lm = await vision.PoseLandmarker.createFromOptions(fileset, opts('CPU'));
    stats.delegate = 'CPU';
    return lm;
  }
}

export async function startCamera(ui: CameraUI): Promise<() => void> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('this browser has no camera access');
  ui.status('Asking for the camera…');
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } },
    audio: false,
  });
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.srcObject = stream;
  await video.play();

  ui.status('Loading the pose model from this site (about 8 MB, once)…');
  const base = vendorBase();
  filterInfoLogs();
  let landmarker: any;
  try {
    const vision = await import(/* runtime URL, not bundled */ `${base}/vision_bundle.mjs`);
    landmarker = await createLandmarker(vision, base);
  } catch (e) {
    stream.getTracks().forEach((t) => t.stop());
    throw e;
  }
  ui.status('Runs on your device. Nothing is uploaded. Stand side-on and run on the spot.');

  const ctx = ui.canvas.getContext('2d')!;
  const counter = new StepCounter({ window: 6, hysteresis: 0.06, alpha: 0.5 });
  let raf = 0, lastVideoTime = -1, kneeShown = NaN, stopped = false;
  let lms: Landmark[] | null = null;

  const draw = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const r = ui.canvas.getBoundingClientRect();
    const w = Math.round(r.width * dpr), h = Math.round(r.height * dpr);
    if (ui.canvas.width !== w || ui.canvas.height !== h) { ui.canvas.width = w; ui.canvas.height = h; }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, w, h);
    // the camera image, mirrored, in grey and faint: enough to frame yourself
    const vw = video.videoWidth || 640, vh = video.videoHeight || 480;
    const s = Math.max(w / vw, h / vh);
    const dw = vw * s, dh = vh * s, ox = (w - dw) / 2, oy = (h - dh) / 2;
    ctx.save();
    ctx.translate(w, 0);
    ctx.scale(-1, 1);
    ctx.globalAlpha = 0.28;
    ctx.filter = 'grayscale(1) contrast(1.1)';
    ctx.drawImage(video, ox, oy, dw, dh);
    ctx.restore();
    ctx.filter = 'none';
    ctx.globalAlpha = 1;
    if (!lms) return;
    const P = (i: number): [number, number] => [w - (ox + lms![i].x * dw), oy + lms![i].y * dh];
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 2 * dpr;
    ctx.lineCap = 'round';
    ctx.beginPath();
    for (const [a, b] of BONES) {
      if ((lms[a].visibility ?? 1) < 0.3 || (lms[b].visibility ?? 1) < 0.3) continue;
      const [x0, y0] = P(a), [x1, y1] = P(b);
      ctx.moveTo(x0, y0);
      ctx.lineTo(x1, y1);
    }
    ctx.stroke();
  };

  const loop = () => {
    if (stopped) return;
    raf = requestAnimationFrame(loop);
    if (video.readyState < 2 || video.currentTime === lastVideoTime) { draw(); return; }
    lastVideoTime = video.currentTime;
    const t0 = performance.now();
    const res = landmarker.detectForVideo(video, t0);
    stats.inferMs = 0.9 * stats.inferMs + 0.1 * (performance.now() - t0);
    stats.frames++;
    lms = res.landmarks?.[0] ?? null;
    if (lms) {
      stats.detections++;
      const vis = (i: number) => lms![i].visibility ?? 1;
      const vw = video.videoWidth || 640, vh = video.videoHeight || 480;
      const px = (i: number): [number, number] => [lms![i].x * vw, lms![i].y * vh];
      // knee flexion of the better-seen leg, from the 2D image (side-on view)
      const leftScore = vis(L.lHip) + vis(L.lKnee) + vis(L.lAnkle);
      const rightScore = vis(L.rHip) + vis(L.rKnee) + vis(L.rAnkle);
      const [h, k, a] = leftScore >= rightScore ? [L.lHip, L.lKnee, L.lAnkle] : [L.rHip, L.rKnee, L.rAnkle];
      if (vis(h) > 0.5 && vis(k) > 0.5 && vis(a) > 0.5) {
        const flex = 180 - angleAt(...px(h), ...px(k), ...px(a));
        kneeShown = Number.isNaN(kneeShown) ? flex : kneeShown + 0.35 * (flex - kneeShown);
        stats.knee = kneeShown;
        ui.knee.textContent = Math.round(kneeShown).toString();
      }
      // steps: the two ankles swap heights once per step; normalise by leg length so distance does not matter
      const leg = Math.hypot(px(L.lHip)[0] - px(L.lAnkle)[0], px(L.lHip)[1] - px(L.lAnkle)[1]) || 1;
      const c = counter.push(t0 / 1000, (px(L.lAnkle)[1] - px(L.rAnkle)[1]) / leg);
      stats.cadence = c;
      ui.cadence.textContent = Number.isNaN(c) ? '–' : Math.round(c).toString();
    }
    draw();
  };
  loop();

  return () => {
    stopped = true;
    cancelAnimationFrame(raf);
    stream.getTracks().forEach((t) => t.stop());
    landmarker?.close?.();
    ui.cadence.textContent = '–';
    ui.knee.textContent = '–';
  };
}
