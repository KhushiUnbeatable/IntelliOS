import { useEffect, useRef, useState } from 'react';

const REFRESH_INTERVAL_MS = 5000;

export function useSystemStatus() {
  const [backendStatus, setBackendStatus] = useState('connecting');
  const [metrics, setMetrics] = useState(null);
  const [metricsError, setMetricsError] = useState('');
  const previousNetworkRef = useRef(null);

  useEffect(() => {
    let active = true;
    let timeoutId;

    const refresh = async () => {
      try {
        const statusResponse = await fetch('/api/status', { cache: 'no-store' });
        if (!statusResponse.ok) {
          throw new Error(`Backend status request failed (${statusResponse.status}).`);
        }

        const status = await statusResponse.json();
        if (status.status !== 'online') {
          throw new Error('IntelliOS backend is not online.');
        }

        if (active) {
          setBackendStatus('online');
        }
      } catch {
        if (active) {
          setBackendStatus('offline');
          setMetrics(null);
          setMetricsError('');
          previousNetworkRef.current = null;
        }

        if (active) {
          timeoutId = setTimeout(refresh, REFRESH_INTERVAL_MS);
        }
        return;
      }

      try {
        const metricsResponse = await fetch('/api/metrics', { cache: 'no-store' });
        if (!metricsResponse.ok) {
          throw new Error(`Metrics request failed (${metricsResponse.status}).`);
        }

        const currentMetrics = await metricsResponse.json();
        if (currentMetrics.success !== true) {
          throw new Error(currentMetrics.error || 'System metrics are unavailable.');
        }

        const now = performance.now();
        const previous = previousNetworkRef.current;
        const elapsedSeconds = previous ? (now - previous.timestamp) / 1000 : 0;
        const networkUploadBytesPerSecond = elapsedSeconds > 0
          ? Math.max(0, (currentMetrics.net_bytes_sent - previous.bytesSent) / elapsedSeconds)
          : 0;
        const networkDownloadBytesPerSecond = elapsedSeconds > 0
          ? Math.max(0, (currentMetrics.net_bytes_recv - previous.bytesReceived) / elapsedSeconds)
          : 0;

        previousNetworkRef.current = {
          timestamp: now,
          bytesSent: currentMetrics.net_bytes_sent,
          bytesReceived: currentMetrics.net_bytes_recv,
        };

        if (active) {
          setMetrics({
            ...currentMetrics,
            network_upload_bytes_per_second: networkUploadBytesPerSecond,
            network_download_bytes_per_second: networkDownloadBytesPerSecond,
          });
          setMetricsError('');
        }
      } catch (error) {
        if (active) {
          setMetricsError(error.message || 'Live system metrics are unavailable.');
        }
      }

      if (active) {
        timeoutId = setTimeout(refresh, REFRESH_INTERVAL_MS);
      }
    };

    refresh();
    return () => {
      active = false;
      clearTimeout(timeoutId);
    };
  }, []);

  return { backendStatus, metrics, metricsError };
}
