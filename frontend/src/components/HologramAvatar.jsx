import React, { useEffect, useRef } from 'react';
import avatarImg from '../assets/avatar.png';

export default function HologramAvatar({ state = 'READY' }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let animationId;

    const particles = [];
    const count = 40;
    for (let i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        radius: Math.random() * 1.8 + 0.6,
        alpha: Math.random() * 0.7 + 0.2,
        speedY: (Math.random() - 0.5) * 0.4,
        speedX: (Math.random() - 0.5) * 0.4,
      });
    }

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      particles.forEach((p) => {
        p.x += p.speedX;
        p.y += p.speedY;

        if (p.x < 0) p.x = canvas.width;
        if (p.x > canvas.width) p.x = 0;
        if (p.y < 0) p.y = canvas.height;
        if (p.y > canvas.height) p.y = 0;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fillStyle = state === 'LISTENING' 
          ? `rgba(0, 255, 136, ${p.alpha})`
          : state === 'THINKING'
          ? `rgba(168, 85, 247, ${p.alpha})`
          : `rgba(0, 242, 254, ${p.alpha})`;
        ctx.fill();
      });

      animationId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(animationId);
  }, [state]);

  return (
    <div className={`hologram-avatar-wrapper state-${state.toLowerCase()}`}>
      {/* Particle Canvas */}
      <canvas
        ref={canvasRef}
        width={480}
        height={400}
        className="avatar-particle-canvas"
      />

      {/* Layered Concentric 3D Holographic Perspective Rings */}
      <div className="hologram-rings-container">
        <div className="holo-ring holo-ring-outer"></div>
        <div className="holo-ring holo-ring-middle"></div>
        <div className="holo-ring holo-ring-inner"></div>
        <div className="holo-ring holo-ring-core"></div>
      </div>

      {/* Ambient Radial Backlight */}
      <div className="avatar-ambient-glow"></div>

      {/* Hologram Avatar Image */}
      <div className="avatar-image-frame">
        <img
          src={avatarImg}
          alt="IntelliOS Holographic Assistant"
          className="avatar-portrait"
        />
        {/* Holographic scanlines overlay */}
        <div className="hologram-scanline-overlay"></div>
      </div>

      {/* Floor Dais Glow */}
      <div className="avatar-dais-glow"></div>
    </div>
  );
}
