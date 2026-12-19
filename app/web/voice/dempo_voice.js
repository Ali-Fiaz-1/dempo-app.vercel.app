/* Voice for the help assistant, using the browser's own speech features (nothing is sent to DEMPO as audio).
   Listening needs Chrome, Edge or Safari; the browser may send the audio to its own speech service. Speaking works in every modern browser. */
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var rec = null;

  var barge = null;

  function voicesFor(lang) {
    var voices = (window.speechSynthesis && window.speechSynthesis.getVoices()) || [];
    var base = lang.split('-')[0];
    var all = voices.filter(function (v) { return v.lang.replace('_', '-').indexOf(base) === 0; });
    if (base !== 'en') return all;
    // English for Pakistan: a Pakistani voice first, then a South Asian one, then British; only then any other English.
    var order = ['en-PK', 'en-IN', 'en-GB'];
    for (var i = 0; i < order.length; i++) {
      var group = all.filter(function (v) { return v.lang.replace('_', '-') === order[i]; });
      if (group.length) return group;
    }
    return all;
  }

  function pickVoice(lang, name) {
    var list = voicesFor(lang);
    return list.find(function (v) { return v.name === name; }) || list[0] || null;
  }

  window.DempoVoice = {
    canListen: function () { return !!SR; },
    canSpeak: function () { return 'speechSynthesis' in window; },
    // onText(text, isFinal) while the person talks; onEnd(errorCode) when listening stops ('' when fine).
    listen: function (lang, onText, onEnd) {
      if (!SR) { onEnd('unsupported'); return; }
      var self = this;
      try { if (rec) rec.abort(); } catch (e) {}
      rec = new SR();
      rec.lang = lang;
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      var failed = '';
      rec.onresult = function (event) {
        var text = '', final = false;
        for (var i = event.resultIndex; i < event.results.length; i++) {
          text += event.results[i][0].transcript;
          if (event.results[i].isFinal) final = true;
        }
        onText(text, final);
      };
      rec.onerror = function (event) { failed = event.error || 'error'; };
      rec.onend = function () {
        rec = null;
        // A browser that does not know Pakistani English tries Indian English (the closest accent), then plain English.
        var next = { 'en-PK': 'en-IN', 'en-IN': 'en-US' }[lang];
        if (failed === 'language-not-supported' && next) { self.listen(next, onText, onEnd); return; }
        onEnd(failed);
      };
      try { rec.start(); } catch (e) { onEnd('error'); }
    },
    stopListening: function () { try { if (rec) rec.stop(); } catch (e) {} },
    // The names of the voices this device has for the language, as JSON text.
    voiceNames: function (lang) { return JSON.stringify(voicesFor(lang).map(function (v) { return v.name; })); },
    // pitch/rate make the three styles (woman, man, girl) on any voice; a named voice changes the real voice.
    speak: function (text, lang, voiceName, pitch, rate, onEnd) {
      if (!('speechSynthesis' in window)) { onEnd(); return; }
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      var voice = pickVoice(lang, voiceName);
      u.lang = voice ? voice.lang : lang;
      if (voice) u.voice = voice;
      u.pitch = pitch;
      u.rate = rate;
      u.onend = function () { onEnd(); };
      u.onerror = function () { onEnd(); };
      window.speechSynthesis.speak(u);
    },
    stopSpeaking: function () { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); },
    // Listens while the assistant is talking, so the person can cut in. onHeard(text) fires for every guess; the app decides if it is an interruption.
    listenWhileSpeaking: function (lang, onHeard) {
      if (!SR) return;
      try { if (barge) barge.abort(); } catch (e) {}
      barge = new SR();
      barge.lang = lang;
      barge.onerror = function (event) {
        var next = { 'en-PK': 'en-IN', 'en-IN': 'en-US' }[lang];
        if (event.error === 'language-not-supported' && next) { barge = null; window.DempoVoice.listenWhileSpeaking(next, onHeard); }
      };
      barge.interimResults = true;
      barge.continuous = true;
      barge.onresult = function (event) {
        var text = '', final = false;
        for (var i = event.resultIndex; i < event.results.length; i++) {
          text += event.results[i][0].transcript;
          if (event.results[i].isFinal) final = true;
        }
        onHeard(text, final);
      };
      barge.onend = function () { barge = null; };
      try { barge.start(); } catch (e) { barge = null; }
    },
    stopListeningWhileSpeaking: function () { try { if (barge) barge.abort(); } catch (e) {} barge = null; }
  };
})();
