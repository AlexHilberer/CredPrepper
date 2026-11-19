import { useEffect, useId, useState } from 'react';
import logo from './previsionzLogoData.js';

const SLOW_MS = 15_000;
const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/**
 * Full-screen loading screen with the animated Previsionz logo: shown while the app starts, kept until `ready`
 * is true and the intro animation has had its time (`minDuration`), then faded out and gone.
 * The logo is as wide as the screen allows and never taller than about half of it (phones in landscape).
 */
export default function PrevisionzLoader({
  ready,
  minDuration = 2000,
  maxDuration = 65_000,
  exitDuration = 700,
  logoWidth = 'min(80vw, 480px, 80vh)',
}) {
  const [phase, setPhase] = useState('show'); // show -> exit -> gone
  const [isSlow, setIsSlow] = useState(false);
  const [minElapsed, setMinElapsed] = useState(false);
  const [timedOut, setTimedOut] = useState(false);
  const [exitMs] = useState(() => (prefersReducedMotion() ? 150 : exitDuration));

  // unique ids so several instances / SSR never clash
  const uid = useId().replace(/:/g, '');
  const id = name => `${name}-${uid}`;

  // 2. minimum display time (shortened for reduced motion) + safety cap
  useEffect(() => {
    const min = setTimeout(
      () => setMinElapsed(true),
      prefersReducedMotion() ? Math.min(minDuration, 400) : minDuration,
    );
    const max = setTimeout(() => setTimedOut(true), maxDuration);
    const slow = setTimeout(() => setIsSlow(true), SLOW_MS);
    return () => {
      clearTimeout(min);
      clearTimeout(max);
      clearTimeout(slow);
    };
  }, [minDuration, maxDuration]);

  // 3. start exit once ready
  useEffect(() => {
    if (phase === 'show' && ((ready && minElapsed) || timedOut)) setPhase('exit');
  }, [phase, ready, minElapsed, timedOut]);

  // 4. unmount after the fade-out
  useEffect(() => {
    if (phase !== 'exit') return;
    const t = setTimeout(() => setPhase('gone'), exitMs);
    return () => clearTimeout(t);
  }, [phase, exitMs]);

  // lock page scroll while visible
  useEffect(() => {
    if (phase === 'gone') return;
    const prev = document.documentElement.style.overflow;
    document.documentElement.style.overflow = 'hidden';
    return () => {
      document.documentElement.style.overflow = prev;
    };
  }, [phase === 'gone']);

  if (phase === 'gone') return null;

  const { width: W, height: H, gradients, brainBox, wordBox } = logo;

  return (
    <div
      className={`pzl-overlay${phase === 'exit' ? ' pzl-exit' : ''}`}
      style={{ '--pzl-exit': `${exitMs}ms`, '--pzl-tag-light': logo.tagColor }}
      role="status"
      aria-live="polite"
      aria-label="Loading CertPrepper"
    >
      <svg
        className="pzl-logo"
        style={{ width: logoWidth }}
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label="Previsionz - Data Driven Decisions"
      >
        <defs>
          {Object.entries(gradients).map(([name, g]) => (
            <linearGradient
              key={name}
              id={id(name)}
              gradientUnits="userSpaceOnUse"
              x1={g.x1}
              y1={g.y1}
              x2={g.x2}
              y2={g.y2}
            >
              {g.stops.map(([offset, color]) => (
                <stop key={offset} offset={offset} stopColor={color} />
              ))}
            </linearGradient>
          ))}
          <linearGradient id={id('gScan')} x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#d8f6ff" stopOpacity="0" />
            <stop offset=".5" stopColor="#d8f6ff" stopOpacity=".85" />
            <stop offset="1" stopColor="#d8f6ff" stopOpacity="0" />
          </linearGradient>
          <linearGradient id={id('gSheen')} x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#fff" stopOpacity="0" />
            <stop offset=".5" stopColor="#fff" stopOpacity=".5" />
            <stop offset="1" stopColor="#fff" stopOpacity="0" />
          </linearGradient>
          <clipPath id={id('brainClip')}>
            {logo.brain.map((d, i) => (
              <path key={i} d={d} />
            ))}
          </clipPath>
          <clipPath id={id('wordClip')}>
            {logo.word.map((d, i) => (
              <path key={i} d={d} />
            ))}
          </clipPath>
        </defs>

        {/* eye */}
        <g className="pzl-eye">
          <path
            className="pzl-lid"
            pathLength="1"
            d={logo.lidUpper}
            fill={`url(#${id('gUp')})`}
            stroke={`url(#${id('gUp')})`}
          />
          <path
            className="pzl-lid pzl-lid-lo"
            pathLength="1"
            d={logo.lidLower}
            fill={`url(#${id('gLo')})`}
            stroke={`url(#${id('gLo')})`}
          />
        </g>

        {/* brain: circuit traces pop in centre-out */}
        <g fill={`url(#${id('gBrain')})`}>
          {logo.brain.map((d, i) => (
            <path key={i} className="pzl-bp" d={d} style={{ '--i': i, '--t': ((i * 0.37) % 1).toFixed(2) }} />
          ))}
        </g>
        <g clipPath={`url(#${id('brainClip')})`}>
          <rect
            className="pzl-scan"
            x={brainBox.x}
            y={brainBox.y}
            width="50"
            height={brainBox.h}
            fill={`url(#${id('gScan')})`}
            style={{ '--travel': `${brainBox.travel}px` }}
          />
        </g>

        {/* wordmark */}
        <g fill={`url(#${id('gWord')})`}>
          {logo.word.map((d, i) => (
            <path key={i} className="pzl-ltr" d={d} style={{ '--i': i }} />
          ))}
        </g>
        <g clipPath={`url(#${id('wordClip')})`}>
          <rect
            className="pzl-sheen"
            x="-200"
            y={wordBox.y}
            width="200"
            height={wordBox.h}
            fill={`url(#${id('gSheen')})`}
            style={{ '--travel': `${W + 400}px` }}
          />
        </g>

        {/* tagline */}
        <g className="pzl-tagline">
          {logo.tagline.map((d, i) => (
            <path key={i} className="pzl-tl" d={d} style={{ '--i': i }} />
          ))}
        </g>
      </svg>

      {/* indeterminate progress bar under the logo */}
      <div className="pzl-bar" style={{ width: logoWidth }}>
        <span />
      </div>
      {isSlow && <p className="pzl-note">Waking up the server…</p>}
    </div>
  );
}
