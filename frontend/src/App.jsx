import React from 'react';
import Header from './components/Header.jsx';
import HeroSection from './components/HeroSection.jsx';
import HologramAvatar from './components/HologramAvatar.jsx';
import VoiceVisualizer from './components/VoiceVisualizer.jsx';
import FeatureCards from './components/FeatureCards.jsx';
import InteractionDock from './components/InteractionDock.jsx';
import DynamicPanelModal from './components/DynamicPanelModal.jsx';
import SpeechResponseToast from './components/SpeechResponseToast.jsx';
import { useVoiceAssistant } from './hooks/useVoiceAssistant.js';
import { useSystemStatus } from './hooks/useSystemStatus.js';

export default function App() {
  const { backendStatus, metrics, metricsError } = useSystemStatus();
  const {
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
  } = useVoiceAssistant();

  const busy = state === 'THINKING' || state === 'SPEAKING';
  const status = `${state.charAt(0)}${state.slice(1).toLowerCase()}`;

  return (
    <div className={`intellios-app ${state.toLowerCase()}`}>
      {/* Top Header */}
      <Header status={status} />

      {/* Main Center Canvas */}
      <main className="main-canvas">
        {/* Left Welcome Branding */}
        <HeroSection
          backendStatus={backendStatus}
          metrics={metrics}
          metricsError={metricsError}
        />

        {/* Central Holographic Avatar */}
        <HologramAvatar state={state} />

        {/* Right Voice Visualizer Card */}
        <VoiceVisualizer
          state={state}
          audioLevels={audioLevels}
          onToggleRecord={toggleRecording}
        />

        {/* Center-Bottom 4 Feature Cards */}
        <FeatureCards
          onSelectCard={sendCommand}
          onOpenStorage={openStoragePanel}
          disabled={state !== 'READY'}
        />

        {/* Floating Spoken Response Toast */}
        <SpeechResponseToast
          response={speechResponse}
          onDismiss={dismissResponse}
        />
      </main>

      {/* Bottom Interaction Dock */}
      <InteractionDock
        state={state}
        onSendMessage={sendCommand}
        onToggleRecord={toggleRecording}
        disabled={busy}
        canSend={state === 'READY'}
      />

      {/* On-Demand Telemetry Panel Modal */}
      <DynamicPanelModal
        panel={activePanel}
        onClose={closePanel}
        onOpenStorage={openStoragePanel}
        onBrowseFolder={(path) => openStoragePanel('folder_browser', path)}
        onLoadMore={loadMoreFolderItems}
        onLoadHierarchyChildren={loadHierarchyChildren}
        onRefresh={refreshStoragePanel}
      />
    </div>
  );
}
