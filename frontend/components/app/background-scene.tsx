'use client';

import { memo, useEffect, useRef } from 'react';
import styles from './background-scene.module.css';

// ─── Stars — tiny dots, each with unique duration ──────────────────────
const STARS = [
  { id: 0, x: 8, y: 12, size: 1, dur: 6.2, delay: 0 },
  { id: 1, x: 22, y: 8, size: 1.5, dur: 7.8, delay: -2.1 },
  { id: 2, x: 35, y: 18, size: 1, dur: 5.4, delay: -4.3 },
  { id: 3, x: 48, y: 5, size: 1, dur: 8.1, delay: -1.5 },
  { id: 4, x: 62, y: 14, size: 1.5, dur: 6.7, delay: -5.2 },
  { id: 5, x: 75, y: 9, size: 1, dur: 7.3, delay: -3.1 },
  { id: 6, x: 88, y: 16, size: 1, dur: 5.9, delay: -0.7 },
  { id: 7, x: 15, y: 32, size: 1, dur: 8.4, delay: -2.8 },
  { id: 8, x: 42, y: 28, size: 1.5, dur: 6.1, delay: -4.9 },
  { id: 9, x: 68, y: 25, size: 1, dur: 7.6, delay: -1.2 },
  { id: 10, x: 85, y: 35, size: 1, dur: 5.7, delay: -3.6 },
  { id: 11, x: 5, y: 55, size: 1, dur: 6.9, delay: -0.4 },
  { id: 12, x: 30, y: 48, size: 1.5, dur: 8.2, delay: -5.7 },
  { id: 13, x: 55, y: 42, size: 1, dur: 5.5, delay: -2.3 },
  { id: 14, x: 78, y: 52, size: 1, dur: 7.1, delay: -4.1 },
  { id: 15, x: 92, y: 45, size: 1.5, dur: 6.4, delay: -0.9 },
  { id: 16, x: 12, y: 72, size: 1, dur: 7.9, delay: -3.4 },
  { id: 17, x: 38, y: 68, size: 1, dur: 5.8, delay: -5.1 },
  { id: 18, x: 58, y: 75, size: 1.5, dur: 8.5, delay: -1.7 },
  { id: 19, x: 82, y: 70, size: 1, dur: 6.6, delay: -2.5 },
  { id: 20, x: 25, y: 88, size: 1, dur: 7.4, delay: -4.6 },
  { id: 21, x: 50, y: 92, size: 1.5, dur: 5.3, delay: -0.2 },
  { id: 22, x: 72, y: 85, size: 1, dur: 8.0, delay: -3.8 },
  { id: 23, x: 95, y: 90, size: 1, dur: 6.3, delay: -1.4 },
] as const;

function WaveParticlesCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId: number;
    let t = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = window.innerWidth * dpr;
      canvas.height = window.innerHeight * dpr;
      ctx.scale(dpr, dpr);
    };

    resize();
    window.addEventListener('resize', resize, { passive: true });

    const waves = [
      {
        yBase: 0.58,
        amp1: 22,
        freq1: 0.0035,
        amp2: 10,
        freq2: 0.007,
        speed: 0.012,
        alpha: 0.35,
        color: '#38bdf8',
      },
      {
        yBase: 0.65,
        amp1: 32,
        freq1: 0.0028,
        amp2: 15,
        freq2: 0.005,
        speed: 0.009,
        alpha: 0.28,
        color: '#5090ff',
      },
      {
        yBase: 0.72,
        amp1: 25,
        freq1: 0.0042,
        amp2: 12,
        freq2: 0.008,
        speed: 0.015,
        alpha: 0.42,
        color: '#3b82f6',
      },
      {
        yBase: 0.79,
        amp1: 38,
        freq1: 0.0022,
        amp2: 18,
        freq2: 0.004,
        speed: 0.008,
        alpha: 0.32,
        color: '#60a5fa',
      },
      {
        yBase: 0.86,
        amp1: 20,
        freq1: 0.0038,
        amp2: 8,
        freq2: 0.006,
        speed: 0.011,
        alpha: 0.22,
        color: '#818cf8',
      },
    ];

    const render = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      ctx.clearRect(0, 0, w, h);

      t += 0.015;

      waves.forEach((wave) => {
        const baseCenterY = h * wave.yBase;

        ctx.beginPath();
        const step = 6;
        for (let x = 0; x <= w; x += step) {
          const y =
            baseCenterY +
            Math.sin(x * wave.freq1 + t * wave.speed) * wave.amp1 +
            Math.cos(x * wave.freq2 - t * wave.speed * 0.7) * wave.amp2;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = wave.color;
        ctx.globalAlpha = wave.alpha * 0.4;
        ctx.lineWidth = 0.75;
        ctx.stroke();

        // Draw particle dots along the wave line
        const dotStep = 16;
        for (let x = 0; x <= w; x += dotStep) {
          const y =
            baseCenterY +
            Math.sin(x * wave.freq1 + t * wave.speed) * wave.amp1 +
            Math.cos(x * wave.freq2 - t * wave.speed * 0.7) * wave.amp2;

          ctx.beginPath();
          const isGlowingNode = x % 32 === 0;
          const dotRadius = isGlowingNode ? 1.5 : 0.75;
          ctx.arc(x, y, dotRadius, 0, Math.PI * 2);
          ctx.fillStyle = wave.color;
          ctx.globalAlpha = isGlowingNode ? wave.alpha * 0.95 : wave.alpha * 0.55;
          ctx.fill();
        }
      });

      animId = requestAnimationFrame(render);
    };

    render();

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', resize);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        pointerEvents: 'none',
        zIndex: 1,
      }}
    />
  );
}

export const BackgroundScene = memo(function BackgroundScene() {
  return (
    <div className={styles.scene} aria-hidden="true" role="presentation">
      <div className={styles.gradient} />
      <div className={styles.vignette} />
      <div className={styles.noise} />
      <div className={styles.fog} />
      <WaveParticlesCanvas />
      <div className={styles.stars}>
        {STARS.map((s) => (
          <div
            key={s.id}
            className={styles.star}
            style={{
              left: `${s.x}%`,
              top: `${s.y}%`,
              width: `${s.size}px`,
              height: `${s.size}px`,
              animationDuration: `${s.dur}s`,
              animationDelay: `${s.delay}s`,
            }}
          />
        ))}
      </div>
    </div>
  );
});
