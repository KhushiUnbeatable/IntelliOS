/**
 * IntelliOS Desktop Companion - Frontend Controller
 * 
 * Synchronizes the holographic animated orb, real-time telemetry,
 * dynamic UI panels (CPU/Memory/Disk/Processes), and two-way voice interaction.
 */

document.addEventListener('DOMContentLoaded', () => {

  // DOM Elements
  const commandInput = document.getElementById('commandInput');
  const sendBtn = document.getElementById('sendBtn');
  const micBtn = document.getElementById('micBtn');
  const chatStream = document.getElementById('chatStream');
  const orbStatusBadge = document.getElementById('orbStatusBadge');
  const badgeText = document.getElementById('badgeText');
  const dynamicPanelsContainer = document.getElementById('dynamicPanelsContainer');
  const spectrumBar = document.getElementById('spectrumBar');

  // Gauges
  const cpuGaugeVal = document.getElementById('cpuGaugeVal');
  const cpuCircleFill = document.getElementById('cpuCircleFill');
  const ramGaugeVal = document.getElementById('ramGaugeVal');
  const ramCircleFill = document.getElementById('ramCircleFill');
  const diskGaugeVal = document.getElementById('diskGaugeVal');
  const diskCircleFill = document.getElementById('diskCircleFill');
  const netGaugeVal = document.getElementById('netGaugeVal');
  const insightHealth = document.getElementById('insightHealth');
  const insightRam = document.getElementById('insightRam');
  const topAppsList = document.getElementById('topAppsList');

  // State
  let currentOrbState = 'ready'; // ready | listening | thinking | speaking
  let isRecording = false;
  let mediaRecorder = null;
  let audioChunks = [];
  let audioContext = null;

  // ============================================================
  // 1. ANIMATED HOLOGRAPHIC ORB (HTML5 Canvas)
  // ============================================================
  const canvas = document.getElementById('orbCanvas');
  const ctx = canvas.getContext('2d');

  let orbRadius = 55;
  let pulseAngle = 0;
  const particles = [];
  const PARTICLE_COUNT = 45;

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    particles.push({
      x: (Math.random() - 0.5) * 160,
      y: (Math.random() - 0.5) * 160,
      z: (Math.random() - 0.5) * 160,
      size: Math.random() * 2.2 + 0.8,
      speedX: (Math.random() - 0.5) * 0.02,
      speedY: (Math.random() - 0.5) * 0.02
    });
  }

  function drawOrb() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;

    pulseAngle += (currentOrbState === 'speaking' ? 0.08 : (currentOrbState === 'listening' ? 0.05 : 0.025));

    let dynamicRadius = orbRadius + Math.sin(pulseAngle) * 6;
    if (currentOrbState === 'speaking') {
      dynamicRadius = orbRadius + Math.sin(pulseAngle * 2) * 12;
    } else if (currentOrbState === 'listening') {
      dynamicRadius = orbRadius + Math.sin(pulseAngle * 1.5) * 8;
    }

    // Outer Glow Gradient
    const glowGrad = ctx.createRadialGradient(centerX, centerY, 5, centerX, centerY, dynamicRadius * 1.8);
    if (currentOrbState === 'listening') {
      glowGrad.addColorStop(0, 'rgba(0, 255, 136, 0.8)');
      glowGrad.addColorStop(0.5, 'rgba(0, 242, 254, 0.4)');
      glowGrad.addColorStop(1, 'rgba(0, 255, 136, 0)');
    } else if (currentOrbState === 'thinking') {
      glowGrad.addColorStop(0, 'rgba(192, 132, 252, 0.9)');
      glowGrad.addColorStop(0.6, 'rgba(127, 0, 255, 0.35)');
      glowGrad.addColorStop(1, 'rgba(127, 0, 255, 0)');
    } else if (currentOrbState === 'speaking') {
      glowGrad.addColorStop(0, 'rgba(0, 242, 254, 1.0)');
      glowGrad.addColorStop(0.5, 'rgba(79, 172, 254, 0.5)');
      glowGrad.addColorStop(1, 'rgba(0, 242, 254, 0)');
    } else {
      glowGrad.addColorStop(0, 'rgba(0, 242, 254, 0.6)');
      glowGrad.addColorStop(0.6, 'rgba(79, 172, 254, 0.25)');
      glowGrad.addColorStop(1, 'rgba(0, 242, 254, 0)');
    }

    ctx.fillStyle = glowGrad;
    ctx.beginPath();
    ctx.arc(centerX, centerY, dynamicRadius * 1.8, 0, Math.PI * 2);
    ctx.fill();

    // Central Sphere
    const sphereGrad = ctx.createRadialGradient(
      centerX - dynamicRadius * 0.3, 
      centerY - dynamicRadius * 0.3, 
      2, 
      centerX, 
      centerY, 
      dynamicRadius
    );
    sphereGrad.addColorStop(0, '#ffffff');
    if (currentOrbState === 'listening') {
      sphereGrad.addColorStop(0.4, '#00ff88');
      sphereGrad.addColorStop(1, '#004d26');
    } else if (currentOrbState === 'thinking') {
      sphereGrad.addColorStop(0.4, '#c084fc');
      sphereGrad.addColorStop(1, '#2e0854');
    } else {
      sphereGrad.addColorStop(0.4, '#00f2fe');
      sphereGrad.addColorStop(1, '#0a2540');
    }

    ctx.fillStyle = sphereGrad;
    ctx.beginPath();
    ctx.arc(centerX, centerY, dynamicRadius, 0, Math.PI * 2);
    ctx.fill();

    // Orbiting particles
    particles.forEach(p => {
      p.x += p.speedX;
      p.y += p.speedY;

      const px = centerX + p.x;
      const py = centerY + p.y;

      ctx.fillStyle = currentOrbState === 'listening' ? '#00ff88' : '#00f2fe';
      ctx.beginPath();
      ctx.arc(px, py, p.size, 0, Math.PI * 2);
      ctx.fill();
    });

    // Animate equalizer spectrum bar
    if (spectrumBar) {
      const cols = spectrumBar.children;
      for (let i = 0; i < cols.length; i++) {
        let heightPct = 15;
        if (currentOrbState === 'speaking') {
          heightPct = Math.sin(pulseAngle * 3 + i) * 45 + 50;
        } else if (currentOrbState === 'listening') {
          heightPct = Math.sin(pulseAngle * 2 + i * 1.5) * 35 + 40;
        }
        cols[i].style.height = `${Math.max(12, heightPct)}%`;
      }
    }

    requestAnimationFrame(drawOrb);
  }

  drawOrb();

  // ============================================================
  // 2. ORB STATE SYNCHRONIZATION
  // ============================================================
  function setOrbState(state, message) {
    currentOrbState = state;
    orbStatusBadge.className = `orb-status-badge ${state}`;

    if (state === 'ready') {
      badgeText.textContent = 'Ready • Ask or Speak';
      micBtn.classList.remove('recording');
    } else if (state === 'listening') {
      badgeText.textContent = 'Listening... Speak now';
      micBtn.classList.add('recording');
    } else if (state === 'thinking') {
      badgeText.textContent = message || 'Thinking... Retrieving OS metrics';
      micBtn.classList.remove('recording');
    } else if (state === 'speaking') {
      badgeText.textContent = 'Speaking response aloud...';
      micBtn.classList.remove('recording');
    }
  }

  // ============================================================
  // 3. DYNAMIC UI PANEL RENDERING
  // ============================================================
  function renderDynamicPanel(panel) {
    if (!panel) return;

    dynamicPanelsContainer.innerHTML = '';
    const card = document.createElement('div');
    card.className = 'dynamic-panel-card';

    if (panel.type === 'cpu_panel') {
      const d = panel.data || {};
      const usage = d.overall_usage_percent !== undefined ? d.overall_usage_percent : 0;
      const coresPhys = d.physical_cores || 8;
      const coresLogi = d.logical_cores || 16;
      const freq = d.current_frequency_mhz ? `${d.current_frequency_mhz} MHz` : 'Dynamic';
      const status = panel.status || 'Normal';
      const perCore = d.per_core_usage_percent || [];

      let coreBarsHtml = '';
      if (perCore.length > 0) {
        coreBarsHtml = `
          <div style="font-size:11.5px; color:var(--text-secondary); margin-top:10px;">Per-Core Utilization:</div>
          <div class="core-bars-container">
            ${perCore.map(c => `
              <div class="core-bar-item" title="${c}%">
                <div class="core-bar-fill" style="height: ${c}%;"></div>
              </div>
            `).join('')}
          </div>
        `;
      }

      card.innerHTML = `
        <div class="panel-header">
          <div class="panel-title-area">
            <svg viewBox="0 0 24 24" width="20" height="20" stroke="#00f2fe" fill="none" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="2"></rect><rect x="9" y="9" width="6" height="6"></rect><line x1="9" y1="1" x2="9" y2="4"></line><line x1="15" y1="1" x2="15" y2="4"></line><line x1="9" y1="20" x2="9" y2="23"></line><line x1="15" y1="20" x2="15" y2="23"></line><line x1="20" y1="9" x2="23" y2="9"></line><line x1="20" y1="14" x2="23" y2="14"></line><line x1="1" y1="9" x2="4" y2="9"></line><line x1="1" y1="14" x2="4" y2="14"></line></svg>
            <h3 class="panel-title">${panel.title || 'CPU Performance Overview'}</h3>
          </div>
          <span class="panel-status-tag">${status}</span>
        </div>

        <div class="panel-body-grid">
          <div class="panel-gauge-box">
            <div class="big-gauge-circle">
              <svg viewBox="0 0 36 36">
                <path class="circle-bg" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
                <path class="circle-fill" stroke-dasharray="${usage}, 100" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
              </svg>
              <div class="big-gauge-val">${usage}%</div>
            </div>
            <span style="font-size:11px; color:var(--text-secondary); margin-top:6px;">Current Load</span>
          </div>

          <div class="panel-details-list">
            <div class="detail-row"><span>Processor Cores:</span> <strong>${coresPhys} Phys / ${coresLogi} Logical</strong></div>
            <div class="detail-row"><span>Clock Speed:</span> <strong>${freq}</strong></div>
            <div class="detail-row"><span>Operating Status:</span> <strong>${status} Range</strong></div>
            ${coreBarsHtml}
          </div>
        </div>

        ${d.recommendation ? `
          <div class="panel-recommendation">
            💡 <strong>Insight:</strong> ${d.recommendation}
          </div>
        ` : ''}
      `;
    } else if (panel.type === 'memory_panel') {
      const d = panel.data || {};
      const usage = d.usage_percent || 0;
      card.innerHTML = `
        <div class="panel-header">
          <div class="panel-title-area">
            <h3 class="panel-title">${panel.title || 'Memory / RAM Overview'}</h3>
          </div>
          <span class="panel-status-tag">${panel.status || 'Active'}</span>
        </div>
        <div class="panel-body-grid">
          <div class="panel-gauge-box">
            <div class="big-gauge-circle">
              <svg viewBox="0 0 36 36">
                <path class="circle-bg" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
                <path class="circle-fill cyan" stroke-dasharray="${usage}, 100" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"/>
              </svg>
              <div class="big-gauge-val">${usage}%</div>
            </div>
          </div>
          <div class="panel-details-list">
            <div class="detail-row"><span>Total RAM:</span> <strong>${d.total_gb} GB</strong></div>
            <div class="detail-row"><span>Used RAM:</span> <strong>${d.used_gb} GB</strong></div>
            <div class="detail-row"><span>Available:</span> <strong>${d.available_gb} GB</strong></div>
            <div class="detail-row"><span>Pressure:</span> <strong>${d.pressure || 'Normal'}</strong></div>
          </div>
        </div>
      `;
    } else if (panel.type === 'process_panel') {
      const d = panel.data || {};
      const topCpu = d.top_cpu || [];
      card.innerHTML = `
        <div class="panel-header">
          <div class="panel-title-area">
            <h3 class="panel-title">Top Process Resource Consumers</h3>
          </div>
          <span class="panel-status-tag">Live</span>
        </div>
        <div class="apps-list">
          ${topCpu.slice(0, 4).map(p => `
            <div class="app-row">
              <div class="app-icon-label">
                <span class="app-bullet vs-code">●</span>
                <span class="app-name">${p.name} (PID: ${p.pid})</span>
                <span class="app-mem">${p.cpu_percent}% CPU</span>
              </div>
              <div class="app-bar"><div class="app-fill" style="width: ${Math.min(100, p.cpu_percent * 2)}%;"></div></div>
            </div>
          `).join('')}
        </div>
      `;
    } else {
      card.innerHTML = `
        <div class="panel-header">
          <h3 class="panel-title">${panel.title || 'System Information'}</h3>
          <span class="panel-status-tag">Info</span>
        </div>
        <pre style="font-family:var(--font-mono); font-size:12px; color:var(--neon-cyan); overflow:auto;">${JSON.stringify(panel.data, null, 2)}</pre>
      `;
    }

    dynamicPanelsContainer.appendChild(card);
    card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  // ============================================================
  // 4. CHAT HISTORY STREAM
  // ============================================================
  function appendChatMessage(sender, text) {
    const bubble = document.createElement('div');
    bubble.className = `chat-bubble ${sender}`;
    bubble.textContent = text;
    chatStream.appendChild(bubble);
    bubble.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }

  // ============================================================
  // 5. TWO-WAY VOICE & COMMAND PIPELINE CALL
  // ============================================================
  async function submitCommand(queryText) {
    if (!queryText || !queryText.trim()) return;

    appendChatMessage('user', queryText);
    commandInput.value = '';

    setOrbState('thinking', 'Retrieving live OS telemetry...');

    try {
      const response = await fetch('/api/command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: queryText,
          speak_aloud: true
        })
      });

      const data = await response.json();

      if (data.response) {
        setOrbState('speaking');
        appendChatMessage('assistant', data.response);

        if (data.dynamic_panel) {
          renderDynamicPanel(data.dynamic_panel);
        }

        // Return orb to ready once speech is completed
        setTimeout(() => {
          setOrbState('ready');
        }, Math.min(8000, Math.max(2500, data.response.length * 60)));
      } else {
        setOrbState('ready');
      }

    } catch (err) {
      console.error('Error submitting command:', err);
      appendChatMessage('assistant', 'Sorry, an error occurred while connecting to IntelliOS backend.');
      setOrbState('ready');
    }
  }

  // Handle Send Button & Enter Key
  sendBtn.addEventListener('click', () => {
    submitCommand(commandInput.value);
  });

  commandInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      submitCommand(commandInput.value);
    }
  });

  // ============================================================
  // 6. MICROPHONE RECORDING & SHERPA-ONNX WHISPER INTEGRATION
  // ============================================================
  async function toggleMicrophone() {
    if (isRecording) {
      stopRecording();
    } else {
      startRecording();
    }
  }

  micBtn.addEventListener('click', toggleMicrophone);

  async function startRecording() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
      const source = audioContext.createMediaStreamSource(stream);

      // Simple WAV audio recorder
      const bufferSize = 4096;
      const scriptNode = audioContext.createScriptProcessor(bufferSize, 1, 1);
      const leftChannelData = [];

      scriptNode.onaudioprocess = (e) => {
        if (!isRecording) return;
        const input = e.inputBuffer.getChannelData(0);
        leftChannelData.push(new Float32Array(input));
      };

      source.connect(scriptNode);
      scriptNode.connect(audioContext.destination);

      isRecording = true;
      setOrbState('listening');

      mediaRecorder = {
        stop: () => {
          source.disconnect();
          scriptNode.disconnect();
          stream.getTracks().forEach(t => t.stop());

          // Merge buffers and encode to 16kHz mono WAV
          const totalLength = leftChannelData.reduce((acc, curr) => acc + curr.length, 0);
          const merged = new Float32Array(totalLength);
          let offset = 0;
          for (let chunk of leftChannelData) {
            merged.set(chunk, offset);
            offset += chunk.length;
          }

          const wavBlob = encodeWAV(merged, 16000);
          sendAudioToBackend(wavBlob);
        }
      };

    } catch (err) {
      console.warn('Browser mic access failed or fallback:', err);
      // Fallback: If browser permissions are gated, prompt user with speech simulation
      const fallbackQuery = prompt("Microphone access unavailable in current context. Enter voice query (e.g. 'What is my CPU usage?'):", "What is my CPU usage?");
      if (fallbackQuery) {
        submitCommand(fallbackQuery);
      }
    }
  }

  function stopRecording() {
    if (mediaRecorder && isRecording) {
      isRecording = false;
      setOrbState('thinking', 'Transcribing speech with Whisper STT...');
      mediaRecorder.stop();
    }
  }

  async function sendAudioToBackend(wavBlob) {
    try {
      const arrayBuffer = await wavBlob.arrayBuffer();
      const response = await fetch('/api/voice/process_audio', {
        method: 'POST',
        headers: { 'Content-Type': 'audio/wav' },
        body: arrayBuffer
      });

      const data = await response.json();

      if (data.user_input) {
        appendChatMessage('user', `🎤 "${data.user_input}"`);
      }

      if (data.response) {
        setOrbState('speaking');
        appendChatMessage('assistant', data.response);

        if (data.dynamic_panel) {
          renderDynamicPanel(data.dynamic_panel);
        }

        setTimeout(() => {
          setOrbState('ready');
        }, Math.min(8000, Math.max(2500, data.response.length * 60)));
      } else {
        setOrbState('ready');
      }

    } catch (err) {
      console.error('Error sending audio to backend:', err);
      appendChatMessage('assistant', 'Error transcribing speech with Whisper model.');
      setOrbState('ready');
    }
  }

  function encodeWAV(samples, sampleRate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);

    // RIFF chunk
    writeString(view, 0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(view, 8, 'WAVE');
    // fmt subchunk
    writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true); // block align
    view.setUint16(34, 16, true); // bits per sample
    // data subchunk
    writeString(view, 36, 'data');
    view.setUint32(40, samples.length * 2, true);

    // Write samples (int16)
    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      let s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
      offset += 2;
    }

    return new Blob([view], { type: 'audio/wav' });
  }

  function writeString(view, offset, string) {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }

  // ============================================================
  // 7. REAL-TIME SIDEBAR TELEMETRY UPDATES
  // ============================================================
  async function fetchLiveMetrics() {
    try {
      const response = await fetch('/api/metrics');
      if (!response.ok) return;
      const data = await response.json();

      if (data.success) {
        // CPU
        cpuGaugeVal.textContent = `${data.cpu_percent}%`;
        cpuCircleFill.setAttribute('stroke-dasharray', `${data.cpu_percent}, 100`);

        // RAM
        ramGaugeVal.textContent = `${data.ram_percent}%`;
        ramCircleFill.setAttribute('stroke-dasharray', `${data.ram_percent}, 100`);
        if (insightRam && data.ram_available_gb !== undefined) {
          insightRam.textContent = `${data.ram_available_gb} GB memory is available.`;
        }

        // Disk
        diskGaugeVal.textContent = `${data.disk_percent}%`;
        diskCircleFill.setAttribute('stroke-dasharray', `${data.disk_percent}, 100`);

        // Insight Health
        if (insightHealth) {
          if (data.cpu_percent < 75 && data.ram_percent < 85) {
            insightHealth.textContent = 'Your laptop is running smoothly!';
          } else {
            insightHealth.textContent = 'High resource usage detected.';
          }
        }

        // Top Apps
        if (data.top_apps && data.top_apps.length > 0 && topAppsList) {
          topAppsList.innerHTML = data.top_apps.map((app, idx) => {
            const bulletClass = idx === 0 ? 'google-chrome' : (idx === 1 ? 'vs-code' : 'discord');
            const pct = Math.min(100, Math.round((app.memory_mb / 1000) * 80));
            return `
              <div class="app-row">
                <div class="app-icon-label">
                  <span class="app-bullet ${bulletClass}">●</span>
                  <span class="app-name">${app.name}</span>
                </div>
                <span class="app-mem">${app.memory_mb} MB</span>
                <div class="app-bar"><div class="app-fill" style="width: ${pct}%;"></div></div>
              </div>
            `;
          }).join('');
        }
      }
    } catch (e) {
      // Ignore background telemetry errors
    }
  }

  // Update telemetry every 2.5s
  setInterval(fetchLiveMetrics, 2500);
  fetchLiveMetrics();

});
