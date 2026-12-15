// Browser webcam mode (Part 3.3). Looks at the person's own camera once a moment and answers with numbers only:
// is a face there, how big, where is the nose, how tilted. The picture never leaves the device (POST-07).
// Needs dempo_face.js (face-api.js and the models) to be loaded first.
(function () {
  async function sample(video) {
    if (!video || video.readyState < 2 || !video.videoWidth) return { present: false, ready: false };
    const found = await faceapi
      .detectSingleFace(video, new faceapi.TinyFaceDetectorOptions({ inputSize: 320, scoreThreshold: 0.5 }))
      .withFaceLandmarks();
    if (!found) return { present: false, ready: true };
    const w = video.videoWidth;
    const p = found.landmarks.positions;
    const left = p[36], right = p[45]; // outer eye corners
    const roll = (Math.atan2(right.y - left.y, right.x - left.x) * 180) / Math.PI;
    return {
      present: true,
      ready: true,
      confidence: found.detection.score,
      faceWidth: found.detection.box.width / w, // as a share of the frame width
      noseX: p[30].x / w,
      noseY: p[30].y / w, // divided by the width too, so x and y share one unit
      roll: Math.abs(roll),
    };
  }

  window.DempoWebcam = {
    sample: async (video) => {
      try { return Object.assign({ ok: true, error: null }, await sample(video)); }
      catch (e) { return { ok: false, error: String((e && e.message) || e), present: false }; }
    },
  };
})();
