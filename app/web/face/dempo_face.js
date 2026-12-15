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
 */
(function () {
  const BASE = new URL('.', document.currentScript.src).href;
  let loading = null;

  function addScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error('Could not load the face library.'));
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
      throw new Error('This browser cannot use the camera. Open DEMPO over https in Chrome, Edge or Safari.');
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
        throw new Error('Camera permission is blocked. Allow the camera for this site and try again.');
      }
      if (e && (e.name === 'NotFoundError' || e.name === 'OverconstrainedError')) {
        throw new Error('No camera was found on this device.');
      }
      throw new Error('The camera could not be opened.');
    }
  }

  function stopCamera(video) {
    const stream = video && video.srcObject;
    if (stream) stream.getTracks().forEach((t) => t.stop());
    if (video) video.srcObject = null;
  }

  const opts = () => new faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.5 });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function waitForFace(video, ms) {
    const end = Date.now() + ms;
    while (Date.now() < end) {
      if (video.readyState >= 2 && (await faceapi.detectSingleFace(video, opts()))) return true;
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
        if (m.eyes < base.eyes * 0.72) state.closed = true;
        return state.closed && m.eyes > base.eyes * 0.88;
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
    const deadline = Date.now() + 15000;
    say('Look straight at the camera');

    while (Date.now() < deadline) {
      const found = await faceapi.detectSingleFace(video, opts()).withFaceLandmarks().withFaceDescriptor();
      if (!found) { say('Face not found. Look at the camera'); await sleep(150); continue; }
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
    throw new Error(passed ? 'We could not get a steady view of your face. Try again.' : 'The check was not completed in time. Try again.');
  }

  async function readMetrics(el) {
    const found = await faceapi.detectSingleFace(el, opts()).withFaceLandmarks();
    return found ? metrics(found.landmarks) : null;
  }

  async function codeFromElement(el) {
    const found = await faceapi.detectSingleFace(el, opts()).withFaceLandmarks().withFaceDescriptor();
    return found ? Array.from(found.descriptor) : null;
  }

  // The app calls these: they never throw, they answer {ok, error, ...} so the message always arrives.
  async function safe(fn) {
    try { return Object.assign({ ok: true, error: null }, await fn()); }
    catch (e) { return { ok: false, error: String((e && e.message) || e) }; }
  }
  const safeApi = {
    load: () => safe(async () => { await load(); return {}; }),
    start: (video) => safe(async () => { await startCamera(video); return {}; }),
    wait: (video, ms) => safe(async () => ({ found: await waitForFace(video, ms) })),
    capture: (video, action, cb) => safe(() => capture(video, action, cb)),
  };

  window.DempoFace = { load, startCamera, stopCamera, waitForFace, capture, codeFromElement, readMetrics, prompts, safe: safeApi };
})();
