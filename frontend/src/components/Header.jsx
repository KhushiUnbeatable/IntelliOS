import React from 'react';

export default function Header({ status = 'Ready' }) {
  return (
    <header className="top-header">
      <div className="brand-header">
        <div className="delta-logo-container">
          <svg viewBox="0 0 40 40" className="delta-logo-svg">
            <defs>
              <linearGradient id="deltaGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#c084fc" />
                <stop offset="50%" stopColor="#38bdf8" />
                <stop offset="100%" stopColor="#00f2fe" />
              </linearGradient>
            </defs>
            <polygon
              points="20,4 36,34 4,34"
              fill="none"
              stroke="url(#deltaGrad)"
              strokeWidth="3.2"
              strokeLinejoin="round"
            />
            <polygon
              points="20,13 30,31 10,31"
              fill="rgba(0, 242, 254, 0.2)"
              stroke="#00f2fe"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
          </svg>
        </div>
        <div className="brand-titles">
          <h1 className="brand-name">INTELLIOS</h1>
          <span className="brand-sub">Your Intelligent Desktop Companion</span>
        </div>
      </div>

      <div className="header-right-controls">
        <div className={`status-pill ${status.toLowerCase()}`}>
          <span className="status-dot"></span>
          <span className="status-label">{status}</span>
        </div>

        <div className="window-controls">
          <span className="win-btn" title="Minimize">─</span>
          <span className="win-btn" title="Maximize">▢</span>
          <span className="win-btn close" title="Close">✕</span>
        </div>
      </div>
    </header>
  );
}
