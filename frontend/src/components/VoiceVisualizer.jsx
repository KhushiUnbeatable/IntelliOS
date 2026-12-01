import React from 'react';
import { Mic } from 'lucide-react';

export default function VoiceVisualizer({
  state = 'READY',
  audioLevels = [],
  onToggleRecord,
}) {
  const isListening = state === 'LISTENING';
  const isSpeaking = state === 'SPEAKING';
  const isThinking = state === 'THINKING';

  const barCount = 14;
  const bars = Array.from({ length: barCount }, (_, i) => {
    if (isListening && audioLevels && audioLevels.length > i) {
      const val = audioLevels[i] || 0;
      return Math.max(16, Math.min(100, Math.round((val / 255) * 100)));
    }
    return 18;
  });

  const getStatusText = () => {
    switch (state) {
      case 'LISTENING':
        return 'Listening...';
      case 'THINKING':
        return 'Thinking...';
      case 'SPEAKING':
        return 'Speaking...';
      default:
        return 'Ready';
    }
  };

  return (
    <div className={`voice-visualizer-card state-${state.toLowerCase()}`}>
      <div className="voice-visualizer-inner">
        <button
          className={`voice-mic-circle-btn ${isListening ? 'active' : ''}`}
          onClick={onToggleRecord}
          disabled={isThinking || isSpeaking}
          title={isListening ? 'Stop listening' : 'Start listening'}
          aria-label={isListening ? 'Stop listening' : 'Start listening'}
        >
          <div className="mic-pulse-aura"></div>
          <Mic className="visualizer-mic-icon" size={24} />
        </button>

        <div className="voice-waveform-area">
          <div className="waveform-bars">
            {bars.map((height, idx) => (
              <span
                key={idx}
                className="wave-bar"
                style={{
                  height: `${height}%`,
                  transition: isListening ? 'height 0.08s ease' : 'height 0.2s ease',
                }}
              />
            ))}
          </div>
          <div className="visualizer-status-label">{getStatusText()}</div>
        </div>
      </div>
    </div>
  );
}
