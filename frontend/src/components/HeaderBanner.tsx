import type { Language, TranslationStrings } from '../i18n/translations';

interface HeaderBannerProps {
  t: TranslationStrings;
  lang: Language;
  onToggleLang: () => void;
  darkMode: boolean;
  onToggleDarkMode: () => void;
  musicEnabled: boolean;
  onToggleMusic: () => void;
  onOpenBriefing: () => void;
}

export function HeaderBanner({
  t,
  lang,
  onToggleLang,
  darkMode,
  onToggleDarkMode,
  musicEnabled,
  onToggleMusic,
  onOpenBriefing,
}: HeaderBannerProps) {
  return (
    <header className="shrink-0 bg-pop-red comic-panel px-4 py-1.5 grid grid-cols-[1fr_auto_1fr] items-center gap-2">

      {/* Left: NALA Mascot Logo (click opens Cover) */}
      <div className="flex items-center justify-start">
        <button
          id="open-briefing-btn"
          type="button"
          onClick={onOpenBriefing}
          title={t.logoTooltip}
          className="bg-[#FFFFFF] border-[3px] border-[#111111] p-0.5 rounded-sm comic-badge comic-btn-press flex items-center justify-center cursor-pointer shrink-0 transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111]"
        >
          <img
            src="/assets/nala-logo.png"
            alt="NALA Logo"
            className="w-10 h-10 object-contain block select-none"
          />
        </button>
      </div>

      {/* Center: NALA + Subtitle */}
      <div className="text-center">
        <h1 className="font-display text-display-lg-mobile lg:text-display-lg text-pop-yellow nala-title-3d leading-none tracking-wider">
          NALA
        </h1>
        <p className="font-body text-[11px] text-on-pop-red uppercase font-bold tracking-wider comic-text-outline leading-tight">
          {t.subtitle}
        </p>
      </div>

      {/* Right: 3 Matching Square Buttons — Fixed Light Colors + Pop-Art Hover Lift */}
      <div className="flex items-center justify-end gap-2">
        {/* 1. Music Speaker / Muted Speaker Toggle (Default Muted) */}
        <button
          id="toggle-music-btn"
          type="button"
          onClick={onToggleMusic}
          title={musicEnabled ? t.musicOn : t.musicOff}
          aria-label={musicEnabled ? t.musicOn : t.musicOff}
          className={`comic-badge comic-btn-press w-9 h-9 flex items-center justify-center cursor-pointer transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
            musicEnabled
              ? 'bg-[#FACC15] text-[#111111]'
              : 'bg-[#FFFFFF] text-[#111111]'
          }`}
        >
          <span className="material-symbols-outlined text-title-md text-[#111111]" aria-hidden="true">
            {musicEnabled ? 'volume_up' : 'volume_off'}
          </span>
        </button>

        {/* 2. Dark Mode (Moon) / Light Mode (Sun) Toggle (Yellow <-> White) */}
        <button
          id="toggle-theme-btn"
          type="button"
          onClick={onToggleDarkMode}
          title={darkMode ? t.switchToLight : t.switchToDark}
          aria-label={darkMode ? t.switchToLight : t.switchToDark}
          className={`comic-badge comic-btn-press w-9 h-9 flex items-center justify-center cursor-pointer transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
            darkMode
              ? 'bg-[#FACC15] text-[#111111]'
              : 'bg-[#FFFFFF] text-[#111111]'
          }`}
        >
          <span className="material-symbols-outlined text-title-md text-[#111111]" aria-hidden="true">
            {darkMode ? 'light_mode' : 'dark_mode'}
          </span>
        </button>

        {/* 3. Single Square Language Toggle Button (ID / EN) */}
        <button
          id="toggle-lang-btn"
          type="button"
          onClick={onToggleLang}
          title="Switch Language (ID / EN)"
          aria-label="Switch Language"
          className={`comic-badge comic-btn-press w-9 h-9 flex items-center justify-center cursor-pointer font-mono text-[12px] font-bold uppercase transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
            lang === 'id'
              ? 'bg-[#FACC15] text-[#111111]'
              : 'bg-[#FFFFFF] text-[#111111]'
          }`}
        >
          {lang.toUpperCase()}
        </button>
      </div>
    </header>
  );
}
