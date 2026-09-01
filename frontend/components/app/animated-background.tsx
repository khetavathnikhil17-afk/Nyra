'use client';

import { memo, useCallback, useEffect, useRef } from 'react';

// --- Types -------------------------------------------------------------------

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  alpha: number;
  alphaDir: number;
  color: string;
}

interface HudPanel {
  x: number;
  y: number;
  w: number;
  h: number;
  alpha: number;
  side: 'left' | 'right';
  rows: number;
  cols: number;
}

// --- Constants ----------------------------------------------------------------

const PARTICLE_COUNT = 90;
const HUD_PANEL_COUNT = 8;
const PARTICLE_COLORS = ['rgba(31, 213, 249,', 'rgba(0, 120, 255,', 'rgba(100, 180, 255,'];

// --- Helpers ------------------------------------------------------------------

function randomBetween(a: number, b: number) {
  return a + Math.random() * (b - a);
}

function pickColor() {
  return PARTICLE_COLORS[Math.floor(Math.random() * PARTICLE_COLORS.length)];
}

function createParticle(w: number, h: number): Particle {
  return {
    x: randomBetween(0, w),
    y: randomBetween(0, h),
    vx: randomBetween(-0.12, 0.12),
    vy: randomBetween(-0.18, -0.04),
    radius: randomBetween(0.8, 2.5),
    alpha: randomBetween(0.1, 0.7),
    alphaDir: Math.random() > 0.5 ? 1 : -1,
    color: pickColor(),
  };
}

function createHudPanels(w: number, h: number): HudPanel[] {
  const panels: HudPanel[] = [];
  const panelH = h / (HUD_PANEL_COUNT / 2);

  for (let i = 0; i < HUD_PANEL_COUNT / 2; i++) {
    panels.push({
      x: randomBetween(0.02, 0.06) * w,
      y: panelH * i + randomBetween(4, 12),
      w: randomBetween(0.11, 0.17) * w,
      h: panelH * 0.82,
      alpha: randomBetween(0.06, 0.16),
      side: 'left',
      rows: Math.floor(randomBetween(3, 7)),
      cols: Math.floor(randomBetween(2, 5)),
    });
    panels.push({
      x: w - randomBetween(0.23, 0.29) * w,
      y: panelH * i + randomBetween(4, 12),
      w: randomBetween(0.11, 0.17) * w,
      h: panelH * 0.82,
      alpha: randomBetween(0.06, 0.16),
      side: 'right',
      rows: Math.floor(randomBetween(3, 7)),
      cols: Math.floor(randomBetween(2, 5)),
    });
  }
  return panels;
}

// --- Component ----------------------------------------------------------------

export const AnimatedBackground = memo(function AnimatedBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rafRef = useRef<number>(0);
  const mouseRef = useRef({ x: 0.5, y: 0.5 });
  const targetMouseRef = useRef({ x: 0.5, y: 0.5 });
  const stateRef = useRef<{
    particles: Particle[];
    panels: HudPanel[];
    t: number;
    fadeIn: number;
    prefersReducedMotion: boolean;
  } | null>(null);

  const handleMouseMove = useCallback((e: MouseEvent) => {
    targetMouseRef.current = {
      x: e.clientX / window.innerWidth,
      y: e.clientY / window.innerHeight,
    };
  }, []);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas || !stateRef.current) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const { particles, panels, prefersReducedMotion } = stateRef.current;
    const { t } = stateRef.current;
    const w = canvas.width;
    const h = canvas.height;

    const mx = mouseRef.current;
    const tx = targetMouseRef.current;
    mx.x += (tx.x - mx.x) * 0.04;
    mx.y += (tx.y - mx.y) * 0.04;

    const px = (mx.x - 0.5) * 18;
    const py = (mx.y - 0.5) * 10;

    if (stateRef.current.fadeIn < 1) {
      stateRef.current.fadeIn = Math.min(1, stateRef.current.fadeIn + 0.008);
    }
    const fade = stateRef.current.fadeIn;

    ctx.clearRect(0, 0, w, h);

    // 1. Deep navy base gradient
    const bg = ctx.createRadialGradient(w * 0.5, h * 0.5, 0, w * 0.5, h * 0.5, w * 0.85);
    bg.addColorStop(0, `rgba(4, 15, 45, ${0.97 * fade})`);
    bg.addColorStop(0.45, `rgba(2, 8, 28, ${0.98 * fade})`);
    bg.addColorStop(1, `rgba(0, 3, 12, ${1 * fade})`);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    // 2. Centre bloom
    const bloomPulse = Math.sin(t * 0.0008) * 0.08 + 1;
    const bloom = ctx.createRadialGradient(
      w * 0.5 + px * 0.3,
      h * 0.52 + py * 0.3,
      0,
      w * 0.5 + px * 0.3,
      h * 0.52 + py * 0.3,
      w * 0.38 * bloomPulse
    );
    bloom.addColorStop(0, `rgba(60, 160, 255, ${0.13 * fade})`);
    bloom.addColorStop(0.3, `rgba(20, 80, 200, ${0.09 * fade})`);
    bloom.addColorStop(0.7, `rgba(10, 40, 120, ${0.05 * fade})`);
    bloom.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = bloom;
    ctx.fillRect(0, 0, w, h);

    // 3. Perspective floor grid
    if (!prefersReducedMotion) {
      ctx.save();
      ctx.globalAlpha = 0.055 * fade;
      ctx.strokeStyle = 'rgba(31, 140, 255, 1)';
      ctx.lineWidth = 0.6;

      const vanishX = w * 0.5 + px * 0.5;
      const vanishY = h * 0.54 + py * 0.3;
      const floorY = h * 0.88;
      const gridCols = 22;
      const gridRows = 14;
      const floorW = w * 1.4;
      const floorLeft = (w - floorW) / 2;

      for (let r = 0; r <= gridRows; r++) {
        const ratio = r / gridRows;
        const easedRatio = ratio * ratio;
        const lx0 = floorLeft + (vanishX - floorLeft) * (1 - easedRatio);
        const rx0 = floorLeft + floorW - (floorLeft + floorW - vanishX) * (1 - easedRatio);
        const ly = vanishY + (floorY - vanishY) * easedRatio;
        ctx.beginPath();
        ctx.moveTo(lx0, ly);
        ctx.lineTo(rx0, ly);
        ctx.stroke();
      }

      for (let c = 0; c <= gridCols; c++) {
        const t0 = c / gridCols;
        const startX = floorLeft + t0 * floorW;
        ctx.beginPath();
        ctx.moveTo(vanishX, vanishY);
        ctx.lineTo(startX, floorY);
        ctx.stroke();
      }
      ctx.restore();
    }

    // 4. Side HUD panels
    ctx.save();
    ctx.globalAlpha = fade;
    for (const panel of panels) {
      const ox = panel.side === 'left' ? -px * 0.5 : px * 0.5;
      const oy = -py * 0.3;
      const x = panel.x + ox;
      const y = panel.y + oy;
      const { w: pw, h: ph, alpha, rows, cols } = panel;

      ctx.shadowBlur = 8;
      ctx.shadowColor = 'rgba(31, 150, 255, 0.5)';
      ctx.strokeStyle = `rgba(31, 180, 255, ${alpha * 2.2})`;
      ctx.lineWidth = 0.8;
      ctx.strokeRect(x, y, pw, ph);
      ctx.shadowBlur = 0;

      ctx.strokeStyle = `rgba(31, 140, 255, ${alpha * 1.4})`;
      ctx.lineWidth = 0.4;
      for (let r = 1; r < rows; r++) {
        const ly = y + (ph / rows) * r;
        ctx.beginPath();
        ctx.moveTo(x, ly);
        ctx.lineTo(x + pw, ly);
        ctx.stroke();
      }
      for (let c = 1; c < cols; c++) {
        const lx = x + (pw / cols) * c;
        ctx.beginPath();
        ctx.moveTo(lx, y);
        ctx.lineTo(lx, y + ph);
        ctx.stroke();
      }

      ctx.fillStyle = `rgba(60, 180, 255, ${alpha * 1.8})`;
      const barW = pw * 0.55;
      for (let r = 0; r < rows; r++) {
        const bh = randomBetween(0.15, 0.6) * ((ph / rows) * 0.5);
        const bx = x + pw * 0.08;
        const by = y + (ph / rows) * r + (ph / rows) * 0.6;
        ctx.fillRect(bx, by, barW * randomBetween(0.3, 1), bh);
      }
    }
    ctx.restore();

    // 5. Edge glow columns
    const edgeGlowPulse = Math.sin(t * 0.0012) * 0.5 + 0.5;
    for (const side of ['left', 'right'] as const) {
      const gx = side === 'left' ? w * 0.18 : w * 0.82;
      const edgeG = ctx.createLinearGradient(gx - w * 0.12, 0, gx + w * 0.12, 0);
      edgeG.addColorStop(0, 'rgba(0,0,0,0)');
      edgeG.addColorStop(0.5, `rgba(0, 100, 255, ${(0.12 + edgeGlowPulse * 0.06) * fade})`);
      edgeG.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = edgeG;
      ctx.fillRect(gx - w * 0.12, 0, w * 0.24, h);
    }

    // 6. Floating particles
    if (!prefersReducedMotion) {
      for (const p of particles) {
        p.x += p.vx;
        p.y += p.vy;
        p.alpha += p.alphaDir * 0.003;
        if (p.alpha > 0.8 || p.alpha < 0.05) p.alphaDir *= -1;
        if (p.y < -10) {
          p.y = h + 5;
          p.x = randomBetween(0, w);
        }
        if (p.x < -10 || p.x > w + 10) {
          p.x = randomBetween(0, w);
        }

        const grd = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.radius * 3.5);
        grd.addColorStop(0, `${p.color} ${p.alpha * fade})`);
        grd.addColorStop(1, `${p.color} 0)`);
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius * 3.5, 0, Math.PI * 2);
        ctx.fillStyle = grd;
        ctx.fill();

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius * 0.6, 0, Math.PI * 2);
        ctx.fillStyle = `${p.color} ${Math.min(1, p.alpha * 1.6) * fade})`;
        ctx.fill();
      }
    }

    // 7. Cinematic vignette
    const vignette = ctx.createRadialGradient(
      w * 0.5,
      h * 0.5,
      h * 0.2,
      w * 0.5,
      h * 0.5,
      w * 0.75
    );
    vignette.addColorStop(0, 'rgba(0,0,0,0)');
    vignette.addColorStop(0.6, 'rgba(0,0,0,0)');
    vignette.addColorStop(1, `rgba(0,0,0,${0.72 * fade})`);
    ctx.fillStyle = vignette;
    ctx.fillRect(0, 0, w, h);

    // 8. Scanlines
    ctx.globalAlpha = 0.018 * fade;
    ctx.fillStyle = 'rgba(0,0,0,1)';
    for (let scanY = 0; scanY < h; scanY += 3) {
      ctx.fillRect(0, scanY, w, 1);
    }
    ctx.globalAlpha = 1;

    stateRef.current.t += 1;
    rafRef.current = requestAnimationFrame(draw);
  }, []);

  const resize = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = window.innerWidth * dpr;
    canvas.height = window.innerHeight * dpr;
    canvas.style.width = `${window.innerWidth}px`;
    canvas.style.height = `${window.innerHeight}px`;
    const ctx = canvas.getContext('2d');
    if (ctx) ctx.scale(dpr, dpr);

    if (stateRef.current) {
      stateRef.current.particles = Array.from({ length: PARTICLE_COUNT }, () =>
        createParticle(window.innerWidth, window.innerHeight)
      );
      stateRef.current.panels = createHudPanels(window.innerWidth, window.innerHeight);
    }
  }, []);

  useEffect(() => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    stateRef.current = {
      particles: Array.from({ length: PARTICLE_COUNT }, () =>
        createParticle(window.innerWidth, window.innerHeight)
      ),
      panels: createHudPanels(window.innerWidth, window.innerHeight),
      t: 0,
      fadeIn: 0,
      prefersReducedMotion,
    };

    resize();
    rafRef.current = requestAnimationFrame(draw);
    window.addEventListener('resize', resize, { passive: true });
    window.addEventListener('mousemove', handleMouseMove, { passive: true });

    return () => {
      cancelAnimationFrame(rafRef.current);
      window.removeEventListener('resize', resize);
      window.removeEventListener('mousemove', handleMouseMove);
    };
  }, [draw, resize, handleMouseMove]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      style={{
        position: 'fixed',
        inset: 0,
        width: '100%',
        height: '100%',
        zIndex: 0,
        display: 'block',
        pointerEvents: 'none',
        userSelect: 'none',
      }}
    />
  );
});
