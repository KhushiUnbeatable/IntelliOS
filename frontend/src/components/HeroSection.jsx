import React from 'react';

function formatRate(bytesPerSecond) {
  if (!Number.isFinite(bytesPerSecond)) {
    return '—';
  }
  if (bytesPerSecond < 1024) {
    return `${Math.round(bytesPerSecond)} B/s`;
  }
  return `${(bytesPerSecond / 1024).toFixed(1)} KB/s`;
}

export default function HeroSection({ backendStatus = 'connecting', metrics, metricsError = '' }) {
  return (
    <div className="hero-section">
      <div className="neon-light-bar"></div>
      <div className="hero-text-content">
        <h2 className="hero-title">Hello!</h2>
        <h2 className="hero-subtitle">
          I'm <span className="hero-highlight">IntelliOS.</span>
        </h2>
        <p className="hero-description">
          Your intelligent desktop companion.
          <br />
          Ask me anything about your PC...
        </p>
        <div className={`system-metrics-strip ${backendStatus}`}>
          {backendStatus !== 'online' ? (
            <span className="metrics-connection-message">
              {backendStatus === 'offline' ? 'Backend offline — start backend/server.py' : 'Connecting to IntelliOS...'}
            </span>
          ) : metrics ? (
            <>
              <span><b>CPU</b> {metrics.cpu_percent}%</span>
              <span><b>RAM</b> {metrics.ram_percent}%</span>
              <span><b>DISK</b> {metrics.disk_percent}%</span>
              <span
                title={`Upload ${formatRate(metrics.network_upload_bytes_per_second)} · Download ${formatRate(metrics.network_download_bytes_per_second)}`}
              >
                <b>NET</b> ↑{formatRate(metrics.network_upload_bytes_per_second)} ↓{formatRate(metrics.network_download_bytes_per_second)}
              </span>
              {metricsError && <span className="metrics-error">{metricsError}</span>}
            </>
          ) : (
            <span className="metrics-connection-message">{metricsError || 'Loading live system metrics...'}</span>
          )}
        </div>
      </div>
    </div>
  );
}
