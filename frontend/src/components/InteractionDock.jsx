import React, { useState } from 'react';
import { Mic, Send } from 'lucide-react';
import mascotImg from '../assets/mascot.png';

export default function InteractionDock({
  state = 'READY',
  onSendMessage,
  onToggleRecord,
  disabled = false,
  canSend = true,
}) {
  const [inputText, setInputText] = useState('');
  const isListening = state === 'LISTENING';

  const handleSend = () => {
    if (!inputText.trim() || disabled || !canSend) return;
    onSendMessage(inputText);
    setInputText('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      handleSend();
    }
  };

  return (
    <footer className="interaction-dock">
      {/* Left Mascot & Pill */}
      <div className="dock-left-group">
        <div className="mascot-container" title="IntelliOS Companion Bot">
          <img src={mascotImg} alt="Mascot" className="mascot-img" />
          <div className="mascot-shadow"></div>
        </div>

        <div className="pill-badge voice-or-type">
          <div className="mini-waveform">
            <span></span>
            <span></span>
            <span></span>
          </div>
          <div className="pill-text-stack">
            <span className="pill-main">Voice or Type</span>
            <span className="pill-sub">Your Choice</span>
          </div>
        </div>
      </div>

      {/* Center Input Dock */}
      <div className="dock-center-input-bar">
        <button
          className={`dock-mic-btn ${isListening ? 'recording' : ''}`}
          onClick={onToggleRecord}
          disabled={disabled}
          title={isListening ? 'Stop listening' : 'Speak to IntelliOS'}
        >
          <div className="dock-mic-glow-ring"></div>
          <Mic size={22} className="dock-mic-icon" />
        </button>

        <div className="dock-input-wrapper">
          <input
            type="text"
            className="dock-text-input"
            placeholder="Ask something..."
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={disabled || !canSend}
          />
        </div>

        <button
          className="dock-send-btn"
          onClick={handleSend}
          disabled={disabled || !canSend || !inputText.trim()}
          title="Send command"
        >
          <Send size={18} />
        </button>
      </div>

      {/* Right Brand Badge */}
      <div className="dock-right-group">
        <div className="pill-badge powered-by">
          <svg viewBox="0 0 20 20" width="14" height="14" className="mini-delta">
            <polygon
              points="10,2 18,17 2,17"
              fill="none"
              stroke="#00f2fe"
              strokeWidth="2"
            />
          </svg>
          <span className="powered-text">Powered by <strong>IntelliOS</strong></span>
        </div>
      </div>
    </footer>
  );
}
