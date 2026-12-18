/* Voice for the help assistant, using the browser's own speech features (nothing is sent to DEMPO as audio).
   Listening needs Chrome, Edge or Safari; the browser may send the audio to its own speech service. Speaking works in every modern browser. */
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var rec = null;

  function pickVoice(lang) {
    var voices = (window.speechSynthesis && window.speechSynthesis.getVoices()) || [];
    var base = lang.split('-')[0];
    return voices.find(function (v) { return v.lang === lang; }) || voices.find(function (v) { return v.lang.indexOf(base) === 0; }) || null;
  }

  window.DempoVoice = {
    canListen: function () { return !!SR; },
    canSpeak: function () { return 'speechSynthesis' in window; },
    // onText(text, isFinal) while the person talks; onEnd(errorCode) when listening stops ('' when fine).
    listen: function (lang, onText, onEnd) {
      if (!SR) { onEnd('unsupported'); return; }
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
      rec.onend = function () { rec = null; onEnd(failed); };
      try { rec.start(); } catch (e) { onEnd('error'); }
    },
    stopListening: function () { try { if (rec) rec.stop(); } catch (e) {} },
    speak: function (text, lang, onEnd) {
      if (!('speechSynthesis' in window)) { onEnd(); return; }
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = lang;
      var voice = pickVoice(lang);
      if (voice) u.voice = voice;
      u.rate = 0.95;
      u.onend = function () { onEnd(); };
      u.onerror = function () { onEnd(); };
      window.speechSynthesis.speak(u);
    },
    stopSpeaking: function () { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); }
  };
})();
