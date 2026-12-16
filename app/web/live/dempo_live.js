// Live screen and webcam viewing (Part 3.4), with WebRTC.
// The employee's browser sends the picture straight to the viewer's browser. The DEMPO server only passes the small
// set-up messages (offer, answer, network candidates); it never sees or stores the video.
// Peers are kept here by an id (the view session id), so Dart only passes strings.
(function () {
  const peers = {};

  // not_supported: this device or browser cannot do it (phones cannot share the screen);
  // permission_denied: the person said no in the browser's own prompt; other: anything else (camera busy, ...)
  function code(e) {
    const name = e && e.name;
    if (name === 'NotAllowedError' || name === 'SecurityError') return 'permission_denied';
    if (name === 'NotSupportedError' || name === 'TypeError' || (e && e.unsupported)) return 'not_supported';
    return 'other';
  }

  function err(e) {
    const name = e && e.name;
    if (e && e.unsupported) return e.message;
    if (name === 'NotAllowedError') return 'Permission was not given. Nothing is shared.';
    if (name === 'NotFoundError') return 'No camera was found on this device.';
    if (name === 'NotReadableError') return 'The camera is being used by another app.';
    return String((e && e.message) || e);
  }

  function supported() {
    return !!(window.RTCPeerConnection && navigator.mediaDevices);
  }

  // Tests and demos can replace this to use a made-up picture instead of a real screen or camera.
  async function media(kind) {
    if (window.DempoLive.fakeMedia) return window.DempoLive.fakeMedia(kind);
    if (kind === 'screen') {
      if (!navigator.mediaDevices.getDisplayMedia) {
        throw Object.assign(new Error('This device cannot share its screen. Phones and tablets cannot; use Chrome, Edge or Firefox on a computer.'), { unsupported: true });
      }
      return navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 10 }, audio: false });
    }
    return navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
  }

  function peer(id, iceJson, onSignal, onState) {
    const pc = new RTCPeerConnection({ iceServers: JSON.parse(iceJson || '[]') });
    const p = { pc, pending: [], stream: null, onState };
    pc.onicecandidate = (e) => { if (e.candidate) onSignal(JSON.stringify({ type: 'candidate', data: e.candidate.toJSON() })); };
    pc.onconnectionstatechange = () => onState(pc.connectionState);
    peers[id] = p;
    return p;
  }

  // Employee, step 1: ask the browser for the screen or the camera. Call this straight from the Accept click.
  async function capture(id, kind) {
    try {
      if (!supported()) return { ok: false, code: 'not_supported', error: 'This browser does not support live viewing.' };
      const stream = await media(kind);
      peers[id] = { stream, pending: [] };
      return { ok: true, error: null };
    } catch (e) {
      return { ok: false, code: code(e), error: err(e) };
    }
  }

  // Employee, step 2: connect and send the offer. onEnded runs when the person stops sharing in the browser bar.
  async function share(id, iceJson, onSignal, onState, onEnded) {
    try {
      const held = peers[id];
      if (!held || !held.stream) return { ok: false, error: 'Nothing to share.' };
      const p = peer(id, iceJson, onSignal, onState);
      p.stream = held.stream;
      p.stream.getTracks().forEach((t) => {
        t.onended = () => onEnded();
        p.pc.addTrack(t, p.stream);
      });
      const offer = await p.pc.createOffer();
      await p.pc.setLocalDescription(offer);
      onSignal(JSON.stringify({ type: 'offer', data: { type: offer.type, sdp: offer.sdp } }));
      return { ok: true, error: null };
    } catch (e) {
      return { ok: false, error: err(e) };
    }
  }

  // Viewer: get ready to receive the picture into this video element.
  function watch(id, iceJson, video, onSignal, onState) {
    try {
      if (!supported()) return { ok: false, error: 'This browser does not support live viewing.' };
      const p = peer(id, iceJson, onSignal, onState);
      p.pc.ontrack = (e) => {
        video.srcObject = e.streams[0] || new MediaStream([e.track]);
        video.play().catch(() => {});
      };
      return { ok: true, error: null };
    } catch (e) {
      return { ok: false, error: err(e) };
    }
  }

  // Either side: a set-up message from the other side, as {type, data} JSON.
  async function receive(id, json, onSignal) {
    const p = peers[id];
    if (!p || !p.pc) return { ok: false, error: 'Not connected.' };
    try {
      const msg = JSON.parse(json);
      if (msg.type === 'offer') {
        await p.pc.setRemoteDescription(msg.data);
        const answer = await p.pc.createAnswer();
        await p.pc.setLocalDescription(answer);
        onSignal(JSON.stringify({ type: 'answer', data: { type: answer.type, sdp: answer.sdp } }));
      } else if (msg.type === 'answer') {
        await p.pc.setRemoteDescription(msg.data);
      } else if (msg.type === 'candidate') {
        if (!p.pc.remoteDescription) { p.pending.push(msg.data); return { ok: true, error: null }; }
        await p.pc.addIceCandidate(msg.data);
      }
      if (p.pc.remoteDescription && p.pending.length) {
        const waiting = p.pending.splice(0);
        for (const c of waiting) await p.pc.addIceCandidate(c);
      }
      return { ok: true, error: null };
    } catch (e) {
      return { ok: false, error: err(e) };
    }
  }

  function close(id) {
    const p = peers[id];
    if (!p) return;
    delete peers[id];
    if (p.stream) p.stream.getTracks().forEach((t) => { t.onended = null; t.stop(); });
    if (p.pc) { p.pc.onconnectionstatechange = null; p.pc.close(); }
  }

  window.DempoLive = { supported, capture, share, watch, receive, close, fakeMedia: null };
})();
