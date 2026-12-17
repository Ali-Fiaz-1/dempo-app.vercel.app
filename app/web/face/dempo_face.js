/*
 * DEMPO face helper (Part 3.2). Runs in the browser; nothing leaves the device except the 128-number face codes.
 * Loads face-api.js and its models only when a face screen is opened, so the rest of the app stays light.
 *
 *   DempoFace.load()                      -> loads the library and models
 *   DempoFace.startCamera(video)          -> opens the front camera into <video>
 *   DempoFace.stopCamera(video)
 *   DempoFace.waitForFace(video, ms)      -> true when a face shows up in front of the camera
 *   DempoFace.capture(video, action, cb)  -> shows the challenge (blink, turn_left ...) and returns the face codes
 *   DempoFace.codeFromElement(el)         -> face code of one image/canvas/video frame (used for testing)
 *
 * Light: in a dim room the detector finds no face at all (measured: half the faces are lost at 40% brightness, all of them
 * at 28%), while the match itself is still fine. So the frame is brightened before it is read (up to x4), and when it is
 * still too dark the person is told so instead of waiting for a time-out.
 */
(function () {
  const BASE = new URL('.', document.currentScript.src).href;
  let loading = null;

  function addScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(fail('Could not load the face library. Check the connection and try again.', 'load'));
      document.head.appendChild(s);
    });
  }

  function load() {
    if (loading) return loading;
    loading = (async () => {
      if (!window.faceapi) await addScript(BASE + 'face-api.js');
      const url = BASE + 'model';
      await faceapi.tf.setBackend('webgl').catch(() => faceapi.tf.setBackend('cpu'));
      await faceapi.tf.ready();
      await Promise.all([
        faceapi.nets.tinyFaceDetector.loadFromUri(url),
        faceapi.nets.faceLandmark68Net.loadFromUri(url),
        faceapi.nets.faceRecognitionNet.loadFromUri(url),
      ]);
      return true;
    })();
    loading.catch(() => { loading = null; });
    return loading;
  }

  async function startCamera(video) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw fail('This browser cannot use the camera. Open DEMPO over https in Chrome, Edge or Safari.', 'camera_unsupported');
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      video.srcObject = stream;
      video.muted = true;
      video.setAttribute('playsinline', 'true');
      await video.play();
    } catch (e) {
      if (e && (e.name === 'NotAllowedError' || e.name === 'SecurityError')) {
        throw fail('Camera permission is blocked. Allow the camera for this site and try again.', 'camera_blocked');
      }
      if (e && (e.name === 'NotFoundError' || e.name === 'OverconstrainedError')) {
        throw fail('No camera was found on this device.', 'camera_missing');
      }
      throw fail('The camera could not be opened. Is another program using it?', 'camera_error');
    }
  }

  function stopCamera(video) {
    const stream = video && video.srcObject;
    if (stream) stream.getTracks().forEach((t) => t.stop());
    if (video) video.srcObject = null;
  }

  const opts = () => new faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.5 });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ---- light
  const MEAN_OK = 90; // average brightness (0-255) at or above which the picture is used as it is
  const MEAN_TARGET = 120; // dim pictures are brightened to about this
  const MAX_GAIN = 4; // more than this only multiplies the camera noise
  const TOO_DARK = 30; // below this the camera noise ruins the face code (measured: distances of 0.5 to 0.75 for the same person), so nothing is read
  const probe = document.createElement('canvas');
  probe.width = 32; probe.height = 24;
  const probeCtx = probe.getContext('2d', { willReadFrequently: true });
  const work = document.createElement('canvas');
  const workCtx = work.getContext('2d', { willReadFrequently: true });

  function frameSize(el) { return [el.videoWidth || el.naturalWidth || el.width || 640, el.videoHeight || el.naturalHeight || el.height || 480]; }

  function meanBrightness(el) {
    probeCtx.drawImage(el, 0, 0, probe.width, probe.height);
    const d = probeCtx.getImageData(0, 0, probe.width, probe.height).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    return sum / (d.length / 4);
  }

  // What to read the face from: the camera picture itself, or a brightened copy of it. Done by hand (no canvas filter),
  // because Safari does not support canvas filters.
  function view(el) {
    const mean = meanBrightness(el);
    if (mean >= MEAN_OK) return { input: el, mean, gain: 1 };
    const gain = Math.min(MAX_GAIN, MEAN_TARGET / Math.max(mean, 10));
    const [w, h] = frameSize(el);
    if (work.width !== w || work.height !== h) { work.width = w; work.height = h; }
    workCtx.drawImage(el, 0, 0, w, h);
    const img = workCtx.getImageData(0, 0, w, h);
    const lut = new Uint8ClampedArray(256);
    for (let i = 0; i < 256; i++) lut[i] = Math.min(255, Math.pow(i / 255, 0.85) * 255 * gain); // a little gamma keeps faces from turning grey
    const d = img.data;
    for (let i = 0; i < d.length; i += 4) { d[i] = lut[d[i]]; d[i + 1] = lut[d[i + 1]]; d[i + 2] = lut[d[i + 2]]; }
    workCtx.putImageData(img, 0, 0);
    return { input: work, mean, gain };
  }

  const ready = (el) => el.readyState === undefined || el.readyState >= 2; // canvases and images have no readyState

  // An error that carries why it happened (stage) and how bright the picture was, so the app can tell the server.
  function fail(message, stage, mean, startedAt) {
    const e = new Error(message);
    e.stage = stage;
    e.brightness = mean === undefined ? null : Math.round(mean);
    e.seconds = startedAt ? Math.round((Date.now() - startedAt) / 100) / 10 : null;
    return e;
  }
  const DARK_MESSAGE = 'It is too dark for the camera to see your face. Turn on a light or face a window, then try again.';

  async function waitForFace(video, ms) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      if (ready(video) && (await faceapi.detectSingleFace(view(video).input, opts()))) return true;
      await sleep(250);
    }
    return false;
  }

  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  // Numbers read from the 68 landmark points. Points: jaw 0-16, eyes 36-47, nose 27-35, mouth 48-67.
  function metrics(lm) {
    const p = lm.positions;
    const ear = (a, b, c, d, e, f) => (dist(p[b], p[f]) + dist(p[c], p[e])) / (2 * dist(p[a], p[d]));
    const eyes = (ear(36, 37, 38, 39, 40, 41) + ear(42, 43, 44, 45, 46, 47)) / 2;
    const jawWidth = dist(p[0], p[16]);
    const yaw = (p[30].x - (p[0].x + p[16].x) / 2) / jawWidth; // nose position across the face; image right is positive
    const mouth = dist(p[48], p[54]) / jawWidth;
    const eyeY = (p[36].y + p[45].y) / 2;
    const pitch = (p[30].y - eyeY) / Math.max(1, p[57].y - eyeY); // nose height between eyes and mouth
    return { eyes, yaw, mouth, pitch };
  }

  const prompts = {
    blink: 'Blink your eyes',
    turn_left: 'Slowly turn your head to your left',
    turn_right: 'Slowly turn your head to your right',
    smile: 'Smile',
    nod: 'Nod your head down and up',
  };

  // Did the person do the challenge? `base` is what their face looked like at the start.
  function done(action, m, base, state) {
    switch (action) {
      case 'blink':
        if (m.eyes < base.eyes * 0.8) state.closed = true; // a blink is short: with a slow device only half-closed eyes may be seen
        return state.closed && m.eyes > base.eyes * 0.9;
      case 'turn_left': return m.yaw - base.yaw > 0.1;
      case 'turn_right': return base.yaw - m.yaw > 0.1;
      case 'smile': return m.mouth > base.mouth * 1.1;
      case 'nod': return Math.abs(m.pitch - base.pitch) > 0.09;
      default: return false;
    }
  }

  async function capture(video, action, onStatus) {
    const say = (t) => { try { onStatus && onStatus(t); } catch (_) { /* the screen went away */ } };
    const frames = [];
    const base = { eyes: 0, yaw: 0, mouth: 0, pitch: 0, n: 0 };
    const state = {};
    let passed = false;
    const startedAt = Date.now();
    const deadline = startedAt + 25000;
    let mean = 128;
    let everFound = false;
    say('Look straight at the camera');

    while (Date.now() < deadline) {
      const seen = view(video);
      mean = seen.mean;
      if (mean < TOO_DARK) { say('Too dark. Turn on a light or face a window'); await sleep(300); continue; }
      const found = await faceapi.detectSingleFace(seen.input, opts()).withFaceLandmarks().withFaceDescriptor();
      if (!found) { say('Face not found. Look at the camera'); await sleep(150); continue; }
      everFound = true;
      const m = metrics(found.landmarks);
      const straight = Math.abs(m.yaw) < 0.12;

      if (base.n < 4) { // learn the resting face first
        if (!straight) { say('Look straight at the camera'); await sleep(120); continue; }
        for (const k of ['eyes', 'yaw', 'mouth', 'pitch']) base[k] = (base[k] * base.n + m[k]) / (base.n + 1);
        base.n += 1;
        if (frames.length < 3) frames.push(Array.from(found.descriptor));
        if (base.n === 4) say(prompts[action] || 'Follow the instruction');
      } else {
        if (!passed && done(action, m, base, state)) { passed = true; say('Good. Hold still'); }
        if (passed && straight && frames.length < 8) frames.push(Array.from(found.descriptor));
        if (passed && frames.length >= 6) return { frames };
        if (passed && !straight) say('Good. Look straight at the camera');
      }
      await sleep(100);
    }
    if (!everFound) throw fail(mean < TOO_DARK ? DARK_MESSAGE : 'The camera could not find your face. Sit closer, face the camera and try again.', mean < TOO_DARK ? 'dark' : 'no_face', mean, startedAt);
    if (!passed) throw fail(`The check was not completed in time. Do what it asks: ${prompts[action] || 'follow the instruction'}.`, 'liveness_' + action, mean, startedAt);
    throw fail('We could not get a steady view of your face. Try again.', 'unsteady', mean, startedAt);
  }

  async function readMetrics(el) {
    const found = await faceapi.detectSingleFace(view(el).input, opts()).withFaceLandmarks();
    return found ? metrics(found.landmarks) : null;
  }

  async function codeFromElement(el) {
    const found = await faceapi.detectSingleFace(view(el).input, opts()).withFaceLandmarks().withFaceDescriptor();
    return found ? Array.from(found.descriptor) : null;
  }

  // The app calls these: they never throw, they answer {ok, error, ...} so the message always arrives.
  async function safe(fn) {
    try { return Object.assign({ ok: true, error: null }, await fn()); }
    catch (e) { return { ok: false, error: String((e && e.message) || e), stage: (e && e.stage) || 'error', brightness: e && e.brightness !== undefined ? e.brightness : null, seconds: (e && e.seconds) || null }; }
  }
  const safeApi = {
    load: () => safe(async () => { await load(); return {}; }),
    start: (video) => safe(async () => { await startCamera(video); return {}; }),
    wait: (video, ms) => safe(async () => ({ found: await waitForFace(video, ms) })),
    capture: (video, action, cb) => safe(() => capture(video, action, cb)),
  };

  window.DempoFace = { load, startCamera, stopCamera, waitForFace, capture, codeFromElement, readMetrics, prompts, brightness: meanBrightness, view, safe: safeApi };
})();
