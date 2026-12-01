import { useState, useRef, useEffect, useCallback } from 'react';

function getRequestErrorMessage(error, fallback) {
  if (error instanceof TypeError || error?.message === 'Failed to fetch') {
    return 'Cannot reach IntelliOS backend. Start the server on port 8080 and try again.';
  }
  return error?.message || fallback;
}

export function useVoiceAssistant() {
  const [state, setState] = useState('READY');
  const [activePanel, setActivePanel] = useState(null);
  const [speechResponse, setSpeechResponse] = useState('');
  const [audioLevels, setAudioLevels] = useState(new Array(14).fill(0));
  const [storagePanelError, setStoragePanelError] = useState('');

  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const processorRef = useRef(null);
  const audioChunksRef = useRef([]);
  const animationFrameRef = useRef(null);
  const recordingRef = useRef(false);
  const recordingStartingRef = useRef(false);

  // Helper: Encode Float32 PCM to 16-bit Mono WAV
  const encodeWAV = (samples, sampleRate) => {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);

    const writeString = (offset, string) => {
      for (let i = 0; i < string.length; i++) {
        view.setUint8(offset + i, string.charCodeAt(i));
      }
    };

    writeString(0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(8, 'WAVE');
    writeString(12, 'fmt ');
    view.setUint32(16, 16, true); // Subchunk1Size (16 for PCM)
    view.setUint16(20, 1, true); // AudioFormat (1 for PCM)
    view.setUint16(22, 1, true); // NumChannels (1 = Mono)
    view.setUint32(24, sampleRate, true); // SampleRate
    view.setUint32(28, sampleRate * 2, true); // ByteRate
    view.setUint16(32, 2, true); // BlockAlign
    view.setUint16(34, 16, true); // BitsPerSample
    writeString(36, 'data');
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      let s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }

    return new Blob([view], { type: 'audio/wav' });
  };

  // Real-time audio waveform animation loop connected to microphone AnalyserNode
  const updateWaveform = useCallback(() => {
    if (analyserRef.current && recordingRef.current) {
      const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
      analyserRef.current.getByteFrequencyData(dataArray);

      // Downsample frequency bins to 14 discrete bars
      const step = Math.floor(dataArray.length / 14);
      const levels = [];
      for (let i = 0; i < 14; i++) {
        let sum = 0;
        for (let j = 0; j < step; j++) {
          sum += dataArray[i * step + j] || 0;
        }
        levels.push(Math.round(sum / step));
      }
      setAudioLevels(levels);
      animationFrameRef.current = requestAnimationFrame(updateWaveform);
    }
  }, []);

  const monitorBackendState = useCallback(() => {
    let active = true;
    let reportedFailure = false;
    let timeoutId;

    const poll = async () => {
      try {
        const response = await fetch('/api/orb');
        if (!response.ok) {
          throw new Error(`Orb status request failed (${response.status}).`);
        }

        const data = await response.json();
        const backendState = String(data.orb_state || '').toUpperCase();
        if (active && (backendState === 'THINKING' || backendState === 'SPEAKING')) {
          setState(backendState);
        }
      } catch (error) {
        if (active && !reportedFailure) {
          reportedFailure = true;
          console.error('Could not synchronize assistant state:', error);
        }
      }

      if (active) {
        timeoutId = setTimeout(poll, 180);
      }
    };

    poll();
    return () => {
      active = false;
      clearTimeout(timeoutId);
    };
  }, []);

  const updateBackendOrbState = useCallback(async (nextState) => {
    const response = await fetch('/api/orb/state', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ state: nextState }),
    });

    const data = await response.json();
    if (!response.ok || data.success !== true) {
      throw new Error(data.error || `Orb state update failed (${response.status}).`);
    }
  }, []);

  // Start live microphone capture
  const startRecording = async () => {
    if (recordingStartingRef.current) return;
    recordingStartingRef.current = true;
    setState('THINKING');

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioContextRef.current = audioCtx;

      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.6;
      analyserRef.current = analyser;

      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;
      audioChunksRef.current = [];

      processor.onaudioprocess = (e) => {
        const input = e.inputBuffer.getChannelData(0);
        audioChunksRef.current.push(new Float32Array(input));
      };

      source.connect(analyser);
      analyser.connect(processor);
      processor.connect(audioCtx.destination);

      await updateBackendOrbState('listening');
      recordingRef.current = true;
      setState('LISTENING');
      animationFrameRef.current = requestAnimationFrame(updateWaveform);

    } catch (err) {
      console.error('Microphone access unavailable or blocked:', err);
      recordingRef.current = false;
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
        animationFrameRef.current = null;
      }
      if (processorRef.current) {
        processorRef.current.disconnect();
        processorRef.current = null;
      }
      if (analyserRef.current) {
        analyserRef.current.disconnect();
        analyserRef.current = null;
      }
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
      }
      if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
        audioContextRef.current.close().catch((closeError) => {
          console.error('Could not close the microphone audio context:', closeError);
        });
        audioContextRef.current = null;
      }
      setState('READY');
      updateBackendOrbState('ready').catch((stateError) => {
        console.error('Could not reset backend orb state:', stateError);
      });
      setSpeechResponse(err.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow microphone access and try again.'
        : getRequestErrorMessage(err, 'Could not start microphone.'));
    } finally {
      recordingStartingRef.current = false;
    }
  };

  // Stop recording and send audio to backend
  const stopRecording = async () => {
    if (state !== 'LISTENING') return;

    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }

    recordingRef.current = false;
    if (processorRef.current) processorRef.current.disconnect();
    processorRef.current = null;
    if (analyserRef.current) analyserRef.current.disconnect();
    analyserRef.current = null;
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }

    setState('THINKING');

    const totalLen = audioChunksRef.current.reduce((acc, c) => acc + c.length, 0);
    const audioContext = audioContextRef.current;
    const sampleRate = audioContext ? audioContext.sampleRate : 16000;
    audioContextRef.current = null;
    setAudioLevels(new Array(14).fill(0));
    const stopMonitoring = monitorBackendState();

    try {
      if (audioContext && audioContext.state !== 'closed') {
        await audioContext.close();
      }

      if (totalLen === 0) {
        await updateBackendOrbState('ready');
        setState('READY');
        setSpeechResponse('No audio was captured. Hold the microphone button while speaking, then try again.');
        return;
      }

      const merged = new Float32Array(totalLen);
      let offset = 0;
      for (const chunk of audioChunksRef.current) {
        merged.set(chunk, offset);
        offset += chunk.length;
      }

      const wavBlob = encodeWAV(merged, sampleRate);
      const buffer = await wavBlob.arrayBuffer();
      const res = await fetch('/api/voice/process_audio', {
        method: 'POST',
        headers: { 'Content-Type': 'audio/wav' },
        body: buffer,
      });

      const data = await res.json();
      if (!res.ok || (data.success === false && data.error)) {
        throw new Error(data.error || `Voice request failed (${res.status}).`);
      }
      handleBackendResponse(data);

    } catch (err) {
      console.error('Error in speech transcription:', err);
      updateBackendOrbState('ready').catch((stateError) => {
        console.error('Could not reset backend orb state:', stateError);
      });
      setState('READY');
      setSpeechResponse(getRequestErrorMessage(err, 'Could not transcribe audio. Please try again.'));
    } finally {
      stopMonitoring();
    }
  };

  const toggleRecording = () => {
    if (state === 'LISTENING') {
      stopRecording();
    } else if (state === 'READY') {
      startRecording();
    }
  };

  // Submit text command
  const sendCommand = async (queryText) => {
    if (!queryText || !queryText.trim() || state !== 'READY') return;

    setState('THINKING');
    const stopMonitoring = monitorBackendState();
    try {
      const res = await fetch('/api/command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: queryText.trim(),
          speak_aloud: true,
        }),
      });

      const data = await res.json();
      if (!res.ok || (data.success === false && data.error)) {
        throw new Error(data.error || `Command request failed (${res.status}).`);
      }
      handleBackendResponse(data);

    } catch (err) {
      console.error('Command submission error:', err);
      setState('READY');
      setSpeechResponse(getRequestErrorMessage(err, 'Error connecting to backend command service.'));
    } finally {
      stopMonitoring();
    }
  };

  // Process unified backend response
  const handleBackendResponse = (data) => {
    if (data.response) {
      setSpeechResponse(data.response);
      if (data.dynamic_panel) {
        setActivePanel(data.dynamic_panel);
      }
    }
    setState('READY');
  };

  const openStoragePanel = useCallback(async (panelType, folderPath = '', options = {}) => {
    setStoragePanelError('');

    const loadingPanel = {
      type: 'storage_loading',
      title: 'Loading Storage Analysis',
      status: 'Loading',
      data: { panelType },
    };
    setActivePanel(loadingPanel);

    try {
      let endpoint = '';
      let title = 'Storage Analysis';
      let outputPanelType = panelType;
      let data;

      if (panelType === 'storage_overview' || panelType === 'drive_details') {
        endpoint = '/api/storage/overview';
        title = panelType === 'storage_overview'
          ? 'Storage Overview'
          : 'Drive Details';
      } else if (panelType === 'applications') {
        endpoint = '/api/storage/applications';
        title = 'Installed Applications';
      } else if (panelType === 'games') {
        endpoint = '/api/storage/games';
        title = 'Installed Games';
      } else if (panelType === 'recommendations') {
        if (folderPath) {
          endpoint = `/api/storage/report?path=${encodeURIComponent(folderPath)}`;
          title = 'Folder Storage Report';
          outputPanelType = 'storage_report';
        } else {
          endpoint = '/api/storage/recommendations';
          title = 'Storage Recommendations';
        }
      } else if (panelType === 'folder_browser' || panelType === 'folder_hierarchy') {
        if (!folderPath) {
          throw new Error('Choose a drive or folder before browsing.');
        }
        const query = new URLSearchParams({
          path: folderPath,
          limit: String(options.limit || 50),
          offset: String(options.offset || 0),
        });
        if (panelType === 'folder_hierarchy') {
          query.set('folders_only', 'true');
          title = 'Folder Hierarchy';
        } else {
          title = 'Folder Explorer';
        }
        endpoint = `/api/filesystem/browse?${query.toString()}`;
      } else if (folderPath) {
        const encodedPath = encodeURIComponent(folderPath);
        if (panelType === 'duplicates') {
          endpoint = `/api/filesystem/duplicates?path=${encodedPath}&max_files=5000`;
          title = 'Duplicate Files';
        } else if (panelType === 'largest_files' || panelType === 'largest_folders') {
          endpoint = `/api/filesystem/ranking?path=${encodedPath}&limit=20&max_items=10000`;
          title = panelType === 'largest_files'
            ? 'Largest Files'
            : 'Largest Folders';
        } else if (panelType === 'file_analysis') {
          endpoint = `/api/filesystem/info?path=${encodedPath}`;
          title = 'File and Folder Analysis';
        } else {
          throw new Error('Unknown storage panel request.');
        }
      } else {
        throw new Error('Choose an explicit folder before requesting folder-based storage analysis.');
      }

      const response = await fetch(endpoint);
      data = await response.json();
      if (!response.ok || data.success === false) {
        throw new Error(data.error || `Storage request failed (${response.status}).`);
      }

      setActivePanel({
        type: `${outputPanelType}_panel`,
        title,
        status: data.limit_reached || data.partial ? 'Partial' : 'Verified',
        data,
      });
    } catch (error) {
      const message = getRequestErrorMessage(error, 'Storage analysis is unavailable.');
      setStoragePanelError(message);
      setActivePanel({
        type: 'storage_error',
        title: 'Storage Analysis Error',
        status: 'Error',
        data: { error: message },
      });
    }
  }, []);

  const loadMoreFolderItems = useCallback(async () => {
    if (
      activePanel?.type !== 'folder_browser_panel'
      || activePanel.data?.next_offset == null
    ) {
      return;
    }

    try {
      const query = new URLSearchParams({
        path: activePanel.data.folder_path,
        limit: String(activePanel.data.limit || 50),
        offset: String(activePanel.data.next_offset),
      });
      const response = await fetch(`/api/filesystem/browse?${query.toString()}`);
      const page = await response.json();
      if (!response.ok || page.success === false) {
        throw new Error(page.error || `Folder request failed (${response.status}).`);
      }

      setActivePanel((current) => {
        if (current?.type !== 'folder_browser_panel') return current;
        const items = [...(current.data.items || []), ...(page.items || [])];
        return {
          ...current,
          status: page.limit_reached ? 'Partial' : 'Verified',
          data: {
            ...page,
            items,
            files: items.filter((item) => item.type === 'file'),
            folders: items.filter((item) => item.type === 'folder'),
            file_count: items.filter((item) => item.type === 'file').length,
            folder_count: items.filter((item) => item.type === 'folder').length,
          },
        };
      });
    } catch (error) {
      const message = getRequestErrorMessage(error, 'Unable to load more folder entries.');
      setStoragePanelError(message);
      setActivePanel((current) => current ? {
        ...current,
        data: { ...current.data, pagination_error: message },
      } : current);
    }
  }, [activePanel]);

  const loadHierarchyChildren = useCallback(async (folderPath, offset = 0) => {
    const query = new URLSearchParams({
      path: folderPath,
      limit: '100',
      offset: String(offset),
      folders_only: 'true',
    });
    const response = await fetch(`/api/filesystem/browse?${query.toString()}`);
    const data = await response.json();
    if (!response.ok || data.success === false) {
      throw new Error(data.error || `Folder request failed (${response.status}).`);
    }
    return data;
  }, []);

  const refreshStoragePanel = useCallback(() => {
    if (!activePanel) return;
    const panelTypes = {
      storage_overview_panel: 'storage_overview',
      drive_details_panel: 'drive_details',
      applications_panel: 'applications',
      games_panel: 'games',
      recommendations_panel: 'recommendations',
      largest_files_panel: 'largest_files',
      largest_folders_panel: 'largest_folders',
      duplicates_panel: 'duplicates',
      file_analysis_panel: 'file_analysis',
      folder_browser_panel: 'folder_browser',
      folder_hierarchy_panel: 'folder_hierarchy',
      storage_report_panel: 'recommendations',
    };
    const panelType = panelTypes[activePanel.type];
    if (panelType) {
      openStoragePanel(panelType, activePanel.data?.folder_path || '');
    }
  }, [activePanel, openStoragePanel]);

  const closePanel = () => {
    setActivePanel(null);
  };

  const dismissResponse = () => {
    setSpeechResponse('');
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (animationFrameRef.current) cancelAnimationFrame(animationFrameRef.current);
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      }
      if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
        audioContextRef.current.close();
      }
    };
  }, []);

  return {
    state,
    activePanel,
    speechResponse,
    audioLevels,
    sendCommand,
    toggleRecording,
    closePanel,
    dismissResponse,
    openStoragePanel,
    loadMoreFolderItems,
    loadHierarchyChildren,
    refreshStoragePanel,
    storagePanelError,
  };
}
