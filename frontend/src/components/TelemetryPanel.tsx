import { useEffect, useRef } from 'react';
import type { TelemetryLogEvent, WindVector } from '../types/nala';

interface TelemetryPanelProps {
  activeHotspots: number;
  totalEvents: number;
  wind: WindVector;
  logs: TelemetryLogEvent[];
  onExportCsv: () => void;
  className?: string;
  mode?: 'vertical' | 'horizontal' | 'cards-only' | 'log-only';
}

export function TelemetryPanel({
  activeHotspots,
  totalEvents,
  wind,
  logs,
  onExportCsv,
  className = '',
  mode = 'vertical',
}: TelemetryPanelProps) {
  const listRef = useRef<HTMLUListElement | null>(null);

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [logs.length]);

  const hotspotsCard = (
    <article className="comic-panel halftone-yellow text-on-pop-yellow px-3 py-2 flex items-center justify-between gap-2 shrink-0">
      <div>
        <p className="font-body text-[11px] uppercase font-bold leading-tight">ACTIVE HOTSPOTS</p>
        <p
          id="hotspot-count"
          className="font-display text-display-lg-mobile lg:text-display-lg leading-none tabular-nums"
        >
          {activeHotspots}
        </p>
      </div>
      <svg width="44" height="44" viewBox="0 0 64 64" fill="none" aria-hidden="true" className="shrink-0">
        <path
          d="M32 3L39 17L55 11L47 26L61 34L46 41L52 56L36 49L28 62L23 47L7 51L15 36L2 27L18 22L14 7L28 16L32 3Z"
          fill="#D93829"
          stroke="#111111"
          strokeWidth="3.5"
        />
        <text
          x="32"
          y="38"
          textAnchor="middle"
          fill="#FFFFFF"
          fontFamily="Bangers, sans-serif"
          fontSize="18"
        >
          POW
        </text>
      </svg>
    </article>
  );

  const eventsCard = (
    <article className="comic-panel bg-pop-blue text-on-pop-blue px-3 py-2 flex items-center justify-between gap-2 shrink-0">
      <div>
        <p className="font-body text-[11px] uppercase font-bold leading-tight">TOTAL EVENTS</p>
        <p
          id="total-events-count"
          className="font-display text-display-lg-mobile lg:text-display-lg leading-none tabular-nums comic-text-outline"
        >
          {totalEvents}
        </p>
      </div>
      <span className="material-symbols-outlined text-display-lg-mobile shrink-0" aria-hidden="true">
        analytics
      </span>
    </article>
  );

  const windCard = (
    <article className="comic-panel bg-bg-card text-ink-black px-3 py-2 flex items-center gap-2.5 shrink-0">
      <svg
        width="52"
        height="52"
        viewBox="0 0 72 72"
        fill="none"
        className="shrink-0"
        aria-label={`Compass pointing ${wind.directionLabel} at ${wind.degrees} degrees`}
      >
        <circle cx="36" cy="36" r="32" fill="#FAF5E8" stroke="#111111" strokeWidth="3.5" />
        <circle
          cx="36"
          cy="36"
          r="24"
          fill="#FFFFFF"
          stroke="#111111"
          strokeWidth="2"
          strokeDasharray="3 3"
        />
        <text x="36" y="13" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">N</text>
        <text x="61" y="39" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">E</text>
        <text x="36" y="64" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">S</text>
        <text x="11" y="39" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">W</text>
        <g
          style={{
            transform: `rotate(${wind.degrees}deg)`,
            transformOrigin: '36px 36px',
            transition: 'transform 450ms ease-out',
          }}
        >
          <polygon points="36,14 41,36 31,36" fill="#D93829" stroke="#111111" strokeWidth="2" />
          <polygon points="36,58 41,36 31,36" fill="#2563EB" stroke="#111111" strokeWidth="2" />
        </g>
        <circle cx="36" cy="36" r="4" fill="#FACC15" stroke="#111111" strokeWidth="2" />
      </svg>
      <div className="flex flex-col min-w-0">
        <span className="font-body text-[10px] uppercase font-bold leading-tight">WIND VECTOR</span>
        <p className="font-headline text-headline-md uppercase leading-tight truncate">
          {wind.directionLabel} {wind.speedKmh} km/h
        </p>
        <span
          className={`font-mono text-[10px] uppercase leading-tight ${
            wind.spreadRisk === 'EXTREME' ? 'text-pop-red font-bold' : ''
          }`}
        >
          RISK: {wind.spreadRisk}
        </span>
      </div>
    </article>
  );

  const logCard = (
    <article className="comic-panel bg-bg-card text-ink-black flex flex-col flex-1 min-h-0 overflow-hidden">
      <header className="bg-pop-yellow text-on-pop-yellow border-b-[3px] border-ink-black px-2.5 py-1 flex items-center justify-between gap-2 shrink-0">
        <h3 className="font-headline text-headline-md uppercase tracking-wide leading-none">
          TELEMETRY EVENT LOG
        </h3>
        <button
          type="button"
          onClick={onExportCsv}
          title="Export Telemetry Log as CSV"
          className="bg-bg-card text-ink-black border-2 border-ink-black px-1.5 py-0.5 font-mono text-[10px] uppercase cursor-pointer hover:bg-pop-blue hover:text-on-pop-blue transition-colors duration-snap"
        >
          CSV
        </button>
      </header>
      <ul
        ref={listRef}
        id="telemetry-log-list"
        className="comic-scroll p-2 flex flex-col gap-1.5 flex-1 min-h-0 overflow-y-auto font-mono text-[11px] tabular-nums"
      >
        {logs.map((entry) => {
          const colorClass =
            entry.severity === 'fire'
              ? 'text-pop-red'
              : entry.severity === 'smoke'
                ? 'text-pop-blue'
                : 'text-ink-black';
          return (
            <li
              key={entry.id}
              className="border-b-2 border-ink-black pb-1 last:border-b-0 leading-tight"
            >
              <span className={`${colorClass} font-bold`}>[{entry.timestamp}]</span>{' '}
              <span>{entry.message}</span>
            </li>
          );
        })}
      </ul>
    </article>
  );

  if (mode === 'cards-only') {
    return (
      <div className={`${className} grid grid-cols-3 gap-2.5 shrink-0`}>
        {hotspotsCard}
        {eventsCard}
        {windCard}
      </div>
    );
  }

  if (mode === 'log-only') {
    return <aside className={`${className} flex flex-col min-h-0 h-full`}>{logCard}</aside>;
  }

  if (mode === 'horizontal') {
    return (
      <aside className={`${className} grid grid-cols-12 gap-2.5 min-h-0 h-full`}>
        <div className="col-span-2 flex flex-col justify-center">{hotspotsCard}</div>
        <div className="col-span-2 flex flex-col justify-center">{eventsCard}</div>
        <div className="col-span-3 flex flex-col justify-center">{windCard}</div>
        <div className="col-span-5 flex flex-col min-h-0 h-full">{logCard}</div>
      </aside>
    );
  }

  return (
    <aside className={`${className} flex flex-col gap-2 min-h-0 h-full overflow-hidden`}>
      {hotspotsCard}
      {eventsCard}
      {windCard}
      {logCard}
    </aside>
  );
}
