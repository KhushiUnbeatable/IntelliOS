import React from 'react';
import { Volume2, X } from 'lucide-react';

export default function SpeechResponseToast({ response, onDismiss }) {
  if (!response) return null;

  return (
    <div className="speech-response-toast">
      <div className="toast-icon-box">
        <Volume2 size={20} className="toast-speaker-icon" />
      </div>
      <div className="toast-text-content">
        <div className="toast-header">IntelliOS</div>
        <p className="toast-body">{response}</p>
      </div>
      <button className="toast-close-btn" onClick={onDismiss} title="Dismiss">
        <X size={15} />
      </button>
    </div>
  );
}
