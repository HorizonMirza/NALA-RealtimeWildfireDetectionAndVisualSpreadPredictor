interface HeaderBannerProps {
  isPatrolling: boolean;
  isMockMode: boolean;
  onOpenBriefing: () => void;
}

export function HeaderBanner({
  isPatrolling,
  isMockMode,
  onOpenBriefing,
}: HeaderBannerProps) {
  return (
    <header className="shrink-0 halftone-red comic-panel px-gutter-md py-2 md:px-gutter-lg flex flex-wrap lg:flex-nowrap items-center justify-between gap-2">
      {/* Left Badges */}
      <div className="flex flex-wrap items-center justify-center lg:justify-start gap-gutter-sm">
        <span
          role="status"
          className="comic-badge inline-flex items-center gap-gutter-xs bg-pop-yellow text-on-pop-yellow px-gutter-md py-gutter-xs rounded-full font-body text-label-sm uppercase font-bold"
        >
          <span
            className={`inline-block w-2.5 h-2.5 rounded-full border-2 border-ink-black ${
              isPatrolling ? 'bg-pop-red animate-pulse' : 'bg-ink-black'
            }`}
            aria-hidden="true"
          />
          <span>{isPatrolling ? 'STATUS: ACTIVE!' : 'STATUS: STANDBY'}</span>
        </span>

        <span
          role="status"
          className="comic-badge inline-flex items-center gap-gutter-xs bg-bg-card text-ink-black px-gutter-md py-gutter-xs rounded-full font-body text-label-sm uppercase font-bold"
        >
          <span>OP: MIRZA</span>
        </span>

        <button
          id="open-briefing-btn"
          type="button"
          onClick={onOpenBriefing}
          className="comic-badge comic-btn-press inline-flex items-center gap-gutter-xs bg-pop-blue text-on-pop-blue px-gutter-md py-gutter-xs rounded-full font-body text-label-sm uppercase font-bold cursor-pointer hover:-translate-y-0.5"
        >
          <span className="material-symbols-outlined text-label-sm" aria-hidden="true">
            menu_book
          </span>
          <span>BRIEFING</span>
        </button>
      </div>

      {/* Center: Illustrated Drone Icon + 3D Extruded Comic Title "NALA" */}
      <div className="flex items-center gap-gutter-md">
        <div
          className="bg-pop-yellow border-[3px] border-ink-black p-gutter-xs rounded-sm comic-badge shrink-0"
          aria-hidden="true"
        >
          <svg
            width="36"
            height="36"
            viewBox="0 0 64 64"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <line x1="14" y1="18" x2="26" y2="30" stroke="#111111" strokeWidth="4" strokeLinecap="round" />
            <line x1="50" y1="18" x2="38" y2="30" stroke="#111111" strokeWidth="4" strokeLinecap="round" />
            <line x1="14" y1="46" x2="26" y2="34" stroke="#111111" strokeWidth="4" strokeLinecap="round" />
            <line x1="50" y1="46" x2="38" y2="34" stroke="#111111" strokeWidth="4" strokeLinecap="round" />
            <ellipse cx="14" cy="16" rx="10" ry="3.5" fill="#FFFFFF" stroke="#111111" strokeWidth="3" />
            <ellipse cx="50" cy="16" rx="10" ry="3.5" fill="#FFFFFF" stroke="#111111" strokeWidth="3" />
            <ellipse cx="14" cy="48" rx="10" ry="3.5" fill="#FFFFFF" stroke="#111111" strokeWidth="3" />
            <ellipse cx="50" cy="48" rx="10" ry="3.5" fill="#FFFFFF" stroke="#111111" strokeWidth="3" />
            <rect x="23" y="24" width="18" height="16" rx="3" fill="#2563EB" stroke="#111111" strokeWidth="3.5" />
            <circle cx="32" cy="32" r="4.5" fill="#FACC15" stroke="#111111" strokeWidth="2.5" />
          </svg>
        </div>
        <div className="text-center lg:text-left">
          <h1 className="font-display text-display-lg-mobile lg:text-display-lg text-pop-yellow nala-title-3d leading-none tracking-wider">
            NALA
          </h1>
          <p className="font-body text-label-sm text-on-pop-red uppercase font-bold tracking-wider comic-text-outline">
            EARLY WILDFIRE &amp; SMOKE DETECTION SYSTEM
          </p>
        </div>
      </div>

      {/* Right Badges */}
      <div className="flex flex-wrap items-center justify-center lg:justify-end gap-gutter-sm">
        <span
          role="status"
          className="comic-badge inline-flex items-center gap-gutter-xs bg-bg-card text-ink-black px-gutter-md py-gutter-xs rounded-sm font-mono text-mono-sm uppercase"
        >
          <span>DRONE PATROL 04</span>
        </span>

        <span
          role="status"
          className="comic-badge inline-flex items-center gap-gutter-xs bg-pop-yellow text-on-pop-yellow px-gutter-md py-gutter-xs rounded-sm font-mono text-mono-sm uppercase"
        >
          <span
            className="inline-block w-2.5 h-2.5 rounded-full bg-pop-red border-2 border-ink-black animate-pulse"
            aria-hidden="true"
          />
          <span>{isMockMode ? 'LIVE TELEMETRY (SIM)' : 'LIVE TELEMETRY'}</span>
        </span>
      </div>
    </header>
  );
}
