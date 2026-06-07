(() => {
  const video = document.getElementById('interview-video');
  const statusEl = document.getElementById('record-status');
  const transcriptEl = document.getElementById('live-transcript');
  const answersField = document.getElementById('answers-field');
  const audioField = document.getElementById('audio-base64');
  const durationField = document.getElementById('duration-sec');
  const recordingsField = document.getElementById('recordings-json');
  const micBar = document.getElementById('mic-bar');
  const form = document.getElementById('interview-form');
  const startBtn = document.getElementById('start-recording');
  const stopBtn = document.getElementById('stop-recording');
  const speechHint = document.getElementById('speech-hint');
  const configEl = document.getElementById('interview-config');

  if (!form || !video) return;

  let stream = null;
  let recorder = null;
  let chunks = [];
  let recognition = null;
  let transcriptParts = [];
  let recordingsByQuestion = [];
  let startedAt = 0;
  let questionIndex = 0;

  const questions = JSON.parse(document.getElementById('interview-questions-json').textContent || '[]');
  const prepSeconds = parseInt(configEl?.dataset.prepSeconds || '0', 10) || 0;
  const speechSupported = !!(window.SpeechRecognition || window.webkitSpeechRecognition);

  if (!speechSupported && speechHint) {
    speechHint.style.display = 'block';
  }

  function setStatus(text, color) {
    if (statusEl) {
      statusEl.textContent = text;
      statusEl.style.color = color || 'var(--text-secondary)';
    }
  }

  function syncRecordingsField() {
    if (recordingsField) {
      recordingsField.value = JSON.stringify(recordingsByQuestion);
    }
  }

  async function initCamera() {
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480 },
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      video.srcObject = stream;
      setStatus('Camera ready — click Start Recording', 'var(--success)');
      return true;
    } catch {
      setStatus('Allow camera & microphone to record your interview.', 'var(--danger)');
      return false;
    }
  }

  function updateTranscriptDisplay() {
    const header = questions.map((q, i) => `Q${i + 1}: ${q}\nA${i + 1}: ${transcriptParts[i] || ''}`).join('\n\n');
    if (transcriptEl) transcriptEl.textContent = header || 'Speak your answer or type below…';
    if (answersField) answersField.value = header;
  }

  function startSpeech() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    recognition = new SR();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.onresult = (event) => {
      let interim = '';
      let final = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const t = event.results[i][0].transcript;
        if (event.results[i].isFinal) final += t + ' ';
        else interim += t;
      }
      if (final) {
        transcriptParts[questionIndex] = ((transcriptParts[questionIndex] || '') + final).trim();
      } else if (interim) {
        const copy = [...transcriptParts];
        copy[questionIndex] = ((copy[questionIndex] || '') + interim).trim();
        const header = questions.map((q, i) => `Q${i + 1}: ${q}\nA${i + 1}: ${copy[i] || ''}`).join('\n\n');
        if (transcriptEl) transcriptEl.textContent = header;
      }
      updateTranscriptDisplay();
    };
    try {
      recognition.start();
    } catch {
      /* already started */
    }
  }

  function stopSpeech() {
    if (recognition) {
      try {
        recognition.stop();
      } catch {
        /* ignore */
      }
      recognition = null;
    }
  }

  function monitorMic() {
    if (!stream) return;
    const ctx = new AudioContext();
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    source.connect(analyser);
    analyser.fftSize = 256;
    const data = new Uint8Array(analyser.frequencyBinCount);

    const tick = () => {
      if (!recorder || recorder.state !== 'recording') return;
      analyser.getByteFrequencyData(data);
      const avg = data.reduce((a, b) => a + b, 0) / data.length;
      if (micBar) micBar.style.width = `${Math.min(100, Math.round(avg * 1.2))}%`;
      requestAnimationFrame(tick);
    };
    tick();
  }

  function runPrepCountdown(onDone) {
    if (prepSeconds <= 0) {
      onDone();
      return;
    }
    let left = prepSeconds;
    setStatus(`Get ready — recording starts in ${left}s`, 'var(--warning)');
    startBtn.disabled = true;
    const timer = setInterval(() => {
      left -= 1;
      if (left <= 0) {
        clearInterval(timer);
        onDone();
      } else {
        setStatus(`Get ready — recording starts in ${left}s`, 'var(--warning)');
      }
    }, 1000);
  }

  function beginRecording() {
    chunks = [];
    transcriptParts[questionIndex] = transcriptParts[questionIndex] || '';
    const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : 'audio/webm';
    recorder = new MediaRecorder(stream, { mimeType: mime });
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    recorder.start(1000);
    startedAt = Date.now();
    setStatus('LIVE RECORDING — speak now', 'var(--danger)');
    startBtn.disabled = true;
    stopBtn.disabled = false;
    startSpeech();
    monitorMic();
  }

  startBtn?.addEventListener('click', async () => {
    if (!stream && !(await initCamera())) return;
    runPrepCountdown(beginRecording);
  });

  stopBtn?.addEventListener('click', () => {
    if (!recorder) return;
    recorder.onstop = async () => {
      stopSpeech();
      const duration = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
      const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
      const reader = new FileReader();
      reader.onloadend = () => {
        const dataUrl = reader.result ? String(reader.result) : '';
        recordingsByQuestion = recordingsByQuestion.filter((r) => r.questionIndex !== questionIndex);
        if (dataUrl) {
          recordingsByQuestion.push({
            questionIndex,
            audioBase64: dataUrl,
            durationSec: duration,
          });
          recordingsByQuestion.sort((a, b) => a.questionIndex - b.questionIndex);
        }
        syncRecordingsField();
        if (audioField && recordingsByQuestion[0]) {
          audioField.value = recordingsByQuestion[0].audioBase64;
        }
        if (durationField) {
          durationField.value = String(recordingsByQuestion.reduce((s, r) => s + r.durationSec, 0));
        }
      };
      reader.readAsDataURL(blob);

      setStatus('Recording saved — submit or record next question', 'var(--success)');
      startBtn.disabled = false;
      stopBtn.disabled = true;
      if (questionIndex < questions.length - 1) {
        questionIndex += 1;
        setStatus(`Question ${questionIndex + 1} of ${questions.length} — click Start Recording`, 'var(--primary)');
      }
    };
    recorder.stop();
    recorder = null;
  });

  form.addEventListener('submit', (e) => {
    updateTranscriptDisplay();
    syncRecordingsField();
    if (!answersField?.value.trim()) {
      e.preventDefault();
      setStatus('Add a spoken or typed answer before submitting.', 'var(--warning)');
    }
  });

  initCamera();
})();
