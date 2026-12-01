import React from 'react';
import { Cpu, Gauge, FolderSearch, HardDrive, ChevronRight } from 'lucide-react';

export default function FeatureCards({
  onSelectCard,
  onOpenStorage,
  disabled = false,
}) {
  const cards = [
    {
      id: 'system_info',
      title: 'System Info',
      subtitle: 'Know your PC specs',
      query: 'System information',
      icon: Cpu,
      accent: 'cyan',
    },
    {
      id: 'performance',
      title: 'Performance',
      subtitle: 'Check performance',
      query: 'What is my CPU usage?',
      icon: Gauge,
      accent: 'purple',
    },
    {
      id: 'find_files',
      title: 'Find Files',
      subtitle: 'Locate names and metadata only',
      query: 'Find my resume PDF.',
      icon: FolderSearch,
      accent: 'teal',
    },
    {
      id: 'storage',
      title: 'Storage',
      subtitle: 'Analyze disk usage',
      query: 'Show my disk usage',
      icon: HardDrive,
      accent: 'amber',
    },
  ];

  return (
    <div className="feature-cards-container">
      <div className="feature-cards-header">
        <span className="star-icon">★</span>
        <span className="header-text">Try these commands:</span>
      </div>

      <div className="cards-grid">
        {cards.map((card) => {
          const IconComponent = card.icon;
          return (
            <button
              key={card.id}
              className={`feature-card card-${card.accent}`}
              onClick={() => {
                if (disabled || card.blocked) return;
                if (card.id === 'storage' && onOpenStorage) {
                  onOpenStorage('storage_overview');
                } else {
                  onSelectCard(card.query);
                }
              }}
              disabled={disabled || card.blocked}
              title={card.blocked ? 'File search is disabled by the backend safety policy.' : `Click to ask: "${card.query}"`}
              aria-label={card.blocked ? `${card.title}, blocked by safety policy` : `${card.title}, ${card.subtitle}`}
            >
              <div className="card-icon-box">
                <IconComponent size={22} className="card-icon" />
              </div>
              <div className="card-text-group">
                <h3 className="card-title">{card.title}</h3>
                <span className="card-subtitle">{card.subtitle}</span>
              </div>
              <div className="card-arrow-box">
                <ChevronRight size={16} className="card-arrow" />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
