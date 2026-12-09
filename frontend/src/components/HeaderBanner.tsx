import { useState } from 'react';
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
  const [isLaunching, setIsLaunching] = useState(false);

  const handleMascotClick = () => {
    if (isLaunching) return;
    setIsLaunching(true);
    window.setTimeout(() => {
      onOpenBriefing();
      setIsLaunching(false);
    }, 480);
  };

  return (
    <header className="relative z-20 overflow-visible shrink-0 bg-pop-red comic-panel px-2.5 sm:px-4 py-1.5 grid grid-cols-[auto_1fr_auto] sm:grid-cols-[1fr_auto_1fr] items-center gap-2">
      {/* Left: Flying Breakout NALA Mascot Logo (MS1 Jet Boost Takeoff -> /welcome) */}
      <div className="flex items-center justify-start overflow-visible">
        <button
          id="open-briefing-btn"
          type="button"
          onClick={handleMascotClick}
          title={t.logoTooltip}
          className={`nala-mascot-ms1 relative z-30 -my-2 sm:-my-4 lg:-my-5 -ml-1 bg-transparent border-0 p-0 cursor-pointer flex items-center ${
            isLaunching ? 'ms1-launching' : ''
          }`}
        >
          <img
            src="/assets/nala-logo.png"
            alt="Nala Logo"
            className="nala-drone-float h-11 sm:h-14 lg:h-[76px] w-auto object-contain block select-none drop-shadow-[3px_5px_0px_#111111]"
          />
          <span className="ms1-home-pill pointer-events-none hidden sm:inline-block opacity-0 translate-y-1 scale-90 transition-all duration-150 absolute left-14 lg:left-[78px] -top-1 bg-[#FFFFFF] text-[#111111] border-2 border-[#111111] shadow-[2px_2px_0px_#111111] px-2 py-0.5 font-mono text-[10px] font-bold uppercase whitespace-nowrap">
            HOME!
          </span>
        </button>
      </div>

      {/* Center: NALA + Subtitle */}
      <div className="text-center min-w-0 px-1">
        <h1 className="font-display text-[26px] sm:text-display-lg-mobile lg:text-display-lg text-pop-yellow nala-title-3d leading-none tracking-wider">
          NALA
        </h1>
        <p className="font-body text-[8.5px] sm:text-[10px] lg:text-[11px] text-on-pop-red uppercase font-bold tracking-wide sm:tracking-wider comic-text-outline leading-tight line-clamp-2 sm:line-clamp-none">
          {t.subtitle}
        </p>
      </div>

      {/* Right: 3 Matching Square Buttons — Fixed Light Colors + Pop-Art Hover Lift */}
      <div className="flex items-center justify-end gap-1 sm:gap-2">
        {/* 1. Music Speaker / Muted Speaker Toggle (Default Muted, No Click SFX) */}
        <button
          id="toggle-music-btn"
          type="button"
          data-no-sfx="true"
          onClick={onToggleMusic}
          title={musicEnabled ? t.musicOn : t.musicOff}
          aria-label={musicEnabled ? t.musicOn : t.musicOff}
          className={`comic-badge comic-btn-press w-8 h-8 sm:w-9 sm:h-9 flex items-center justify-center cursor-pointer transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
            musicEnabled
              ? 'bg-[#FACC15] text-[#111111]'
              : 'bg-[#FFFFFF] text-[#111111]'
          }`}
        >
          <span className="material-symbols-outlined text-[15px] sm:text-title-md text-[#111111]" aria-hidden="true">
            {musicEnabled ? 'volume_up' : 'volume_off'}
          </span>
        </button>

        {/* 2. Dark Mode (Moon) / Light Mode (Sun) Toggle (Light = White, Dark = Yellow) */}
        <button
          id="toggle-theme-btn"
          type="button"
          onClick={onToggleDarkMode}
          title={darkMode ? t.switchToLight : t.switchToDark}
          aria-label={darkMode ? t.switchToLight : t.switchToDark}
          className={`comic-badge comic-btn-press w-8 h-8 sm:w-9 sm:h-9 flex items-center justify-center cursor-pointer transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
            darkMode
              ? 'bg-[#FACC15] text-[#111111]'
              : 'bg-[#FFFFFF] text-[#111111]'
          }`}
        >
          <span className="material-symbols-outlined text-[15px] sm:text-title-md text-[#111111]" aria-hidden="true">
            {darkMode ? 'light_mode' : 'dark_mode'}
          </span>
        </button>

        {/* 3. Single Square Language Toggle Button (ID / EN) */}
        <button
          id="toggle-lang-btn"
          type="button"
          onClick={onToggleLang}
          title={t.switchLangTooltip}
          aria-label={t.switchLangTooltip}
          className={`comic-badge comic-btn-press w-8 h-8 sm:w-9 sm:h-9 flex items-center justify-center cursor-pointer font-mono text-[11px] sm:text-[12px] font-bold uppercase transition-all duration-snap hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[5px_5px_0px_#111111] ${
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
