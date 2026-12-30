function juntaFloats(parts) {
  let total = 0;
  for (let i = 0; i < parts.length; i += 1) total += parts[i].length;
  const out = new Float32Array(total);
  let offset = 0;
  for (let i = 0; i < parts.length; i += 1) {
    out.set(parts[i], offset);
    offset += parts[i].length;
  }
  return out;
}

function reduzTaxa(input, inRate, outRate) {
  if (inRate === outRate) return input;
  const ratio = inRate / outRate;
  const length = Math.max(1, Math.round(input.length / ratio));
  const out = new Float32Array(length);
  for (let i = 0; i < length; i += 1) {
    out[i] = input[Math.min(input.length - 1, Math.floor(i * ratio))] || 0;
  }
  return out;
}

function floatParaPcm16(input) {
  const out = new Uint8Array(input.length * 2);
  for (let i = 0; i < input.length; i += 1) {
    let sample = Math.max(-1, Math.min(1, input[i]));
    sample = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
    const value = sample | 0;
    out[i * 2] = value & 0xff;
    out[i * 2 + 1] = (value >> 8) & 0xff;
  }
  return out;
}

function bytesParaBase64(bytes) {
  let binary = "";
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  }
  return btoa(binary);
}

function rmsDe(chunk) {
  let sum = 0;
  for (let i = 0; i < chunk.length; i += 1) sum += chunk[i] * chunk[i];
  return Math.sqrt(sum / Math.max(chunk.length, 1));
}

function paraGravacao(keepAudio) {
  const sessao = gravacao;
  gravacao = null;
  if (!sessao) return null;
  if (sessao.timer) clearInterval(sessao.timer);
  if (sessao.waveTimer) clearInterval(sessao.waveTimer);
  try {
    if (sessao.processor) sessao.processor.disconnect();
    if (sessao.source) sessao.source.disconnect();
    if (sessao.mute) sessao.mute.disconnect();
  } catch (_err) {
    // Já estava desligado.
  }
  if (sessao.stream) {
    sessao.stream.getTracks().forEach(function (track) {
      track.stop();
    });
  }
  if (sessao.context && sessao.context.state !== "closed") {
    sessao.context.close().catch(function () {});
  }
  if (!keepAudio) return null;
  const merged = juntaFloats(sessao.chunks || []);
  if (!merged.length) return null;
  return floatParaPcm16(reduzTaxa(merged, sessao.rate || 48000, 16000));
}

function atualizaOnda(level) {
  const bars = document.querySelectorAll("#dictacao-wave i");
  bars.forEach(function (bar, index) {
    const amp = Math.max(0.15, Math.min(1, level * (1.2 + (index % 3) * 0.35)));
    bar.style.height = Math.round(4 + amp * 14) + "px";
  });
}

function formatoTimer(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  const min = Math.floor(total / 60);
  const sec = total % 60;
  return min + ":" + String(sec).padStart(2, "0");
}

function iniciaGravacao(opts) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    post({
      action: "toast",
      text: "Este editor não consegue abrir o microfone.",
      error: true,
    });
    return Promise.reject(new Error("no-media"));
  }
  paraGravacao(false);
  return navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const context = new AudioCtx();
    const source = context.createMediaStreamSource(stream);
    const processor = context.createScriptProcessor(4096, 1, 1);
    const mute = context.createGain();
    mute.gain.value = 0;
    const chunks = [];
    let lastVoice = Date.now();
    let spoke = false;
    processor.onaudioprocess = function (event) {
      if (opts && opts.muted && opts.muted()) return;
      const data = new Float32Array(event.inputBuffer.getChannelData(0));
      chunks.push(data);
      const level = rmsDe(data);
      if (opts && opts.onLevel) opts.onLevel(level);
      const voiceFloor = opts && opts.voiceFloor != null ? opts.voiceFloor : 0.018;
      const silenceFloor = opts && opts.silenceFloor != null ? opts.silenceFloor : 0.01;
      if (level >= voiceFloor) {
        spoke = true;
        lastVoice = Date.now();
      }
      if (
        opts &&
        opts.onSilence &&
        spoke &&
        level < silenceFloor &&
        Date.now() - lastVoice > (opts.silenceMs || 1200)
      ) {
        opts.onSilence();
      }
    };
    source.connect(processor);
    processor.connect(mute);
    mute.connect(context.destination);
    gravacao = {
      stream: stream,
      context: context,
      source: source,
      processor: processor,
      mute: mute,
      chunks: chunks,
      rate: context.sampleRate || 48000,
      startedAt: Date.now(),
      timer: null,
      waveTimer: null,
    };
    return gravacao;
  });
}

function mostraDictacao(on) {
  document.getElementById("dictacao").hidden = !on;
  pedido.hidden = !!on;
  ditando = !!on;
  atualizaAcaoComposer();
}

function cancelaDictacao() {
  paraGravacao(false);
  mostraDictacao(false);
}

function confirmaDictacao() {
  const pcm = paraGravacao(true);
  mostraDictacao(false);
  if (!pcm || pcm.length < 3200) {
    post({
      action: "toast",
      text: "Fale um pouco mais e confirme de novo.",
      error: true,
    });
    return;
  }
  post({
    action: "transcribe",
    audio: bytesParaBase64(pcm),
    rate: 16000,
    lang: "pt-BR",
    send: false,
  });
}

function iniciaDictacao() {
  if (ditando) {
    confirmaDictacao();
    return;
  }
  iniciaGravacao({
    onLevel: atualizaOnda,
  })
    .then(function (sessao) {
      mostraDictacao(true);
      document.getElementById("dictacao-timer").textContent = "0:00";
      sessao.timer = setInterval(function () {
        document.getElementById("dictacao-timer").textContent = formatoTimer(
          Date.now() - sessao.startedAt,
        );
      }, 250);
    })
    .catch(function (err) {
      const name = err && err.name ? String(err.name) : "";
      let text = "Não foi possível iniciar o Voice Input.";
      if (name === "NotAllowedError" || name === "SecurityError") {
        text = "Microphone blocked. Allow it in your system or browser settings.";
      } else if (name === "NotFoundError" || name === "DevicesNotFoundError") {
        text = "Não há microfone disponível neste computador.";
      }
      post({ action: "toast", text: text, error: true });
    });
}
