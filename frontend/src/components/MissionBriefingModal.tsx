import { useEffect, useState } from 'react';
import type { TranslationStrings } from '../i18n/translations';

interface MissionBriefingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onButtonSound?: () => void;
  t?: TranslationStrings;
}

const ZOOM_BLAST_DURATION_MS = 1050;

export function MissionBriefingModal({
  isOpen,
  onClose,
  onButtonSound,
  t,
}: MissionBriefingModalProps) {
  const [isExiting, setIsExiting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setIsExiting(false);
    }
  }, [isOpen]);

  const handleStartMonitoring = () => {
    if (isExiting) return;
    onButtonSound?.();
    setIsExiting(true);
    window.setTimeout(() => {
      onClose();
      setIsExiting(false);
    }, ZOOM_BLAST_DURATION_MS);
  };

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        handleStartMonitoring();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isExiting]);

  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="modal-briefing-title"
      className={`force-light-modal fixed inset-0 z-50 flex items-center justify-center p-gutter-md ${
        isExiting ? 'pointer-events-none bg-transparent' : 'bg-[#FAF5E8]'
      }`}
    >
      {/* Full-Screen Pop-Art Sunburst Background (Edge-to-Edge) */}
      <img
        src="/assets/sunburst-bg.svg"
        alt=""
        aria-hidden="true"
        className={`pointer-events-none fixed inset-0 w-screen h-screen object-cover select-none ${
          isExiting ? 'tr-zoom-blast-bg' : ''
        }`}
      />

      {/* Final Front Form: Action Tilt Pop-Art Card (Always Light Mode, Responsive) */}
      <div
        className={`relative z-10 max-w-2xl w-full pt-8 px-2 sm:px-0 ${
          isExiting ? 'tr-zoom-blast-card' : ''
        }`}
      >
        <div className="absolute inset-0 top-8 mx-2 sm:mx-0 bg-pop-yellow border-[3px] border-[#111111] translate-x-2.5 translate-y-2.5 sm:translate-x-3 sm:translate-y-3 -rotate-1" />
        <div className="relative comic-panel bg-[#FFFFFF] text-[#111111] p-5 sm:p-gutter-xl flex flex-col items-center text-center gap-gutter-md -rotate-1">
          <div className="-mt-12 sm:-mt-14 bg-pop-red border-[3px] border-[#111111] comic-badge px-6 sm:px-8 py-1.5 sm:py-2 rotate-1">
            <h2
              id="modal-briefing-title"
              className="font-display text-display-xl-mobile sm:text-display-xl text-pop-yellow nala-title-3d uppercase leading-none tracking-widest"
            >
              NALA
            </h2>
          </div>

          <div className="bg-pop-yellow border-[3px] border-[#111111] px-3 sm:px-gutter-md py-gutter-xs comic-badge max-w-full">
            <p className="font-body text-[11px] sm:text-label-lg text-[#111111] uppercase font-bold sm:whitespace-nowrap">
              {t?.subtitle ?? 'Realtime Wildfire Detection And Visual Spread Predictor'}
            </p>
          </div>

          <p className="font-body text-[13px] sm:text-body-md text-[#111111] max-w-lg">
            {t?.coverDesc ??
              'Early Wildfire and Smoke Detection from Drone Aerial Imagery Using Object Detection Architectures'}
          </p>

          <div className="pt-gutter-xs rotate-1">
            <button
              id="enter-mission-btn"
              type="button"
              onClick={handleStartMonitoring}
              className="comic-shadow btn-yellow-flash relative z-10 bg-pop-red text-on-pop-red px-6 py-3 sm:px-10 sm:py-4 font-headline text-headline-lg sm:text-display-lg-mobile uppercase tracking-wider flex items-center justify-center gap-gutter-sm cursor-pointer"
            >
              <span className="btn-pop-badge pointer-events-none opacity-0 scale-50 transition-all duration-150 absolute -top-4 -right-5 bg-pop-red text-pop-yellow border-[3px] border-[#111111] px-2 py-0.5 font-headline text-label-lg tracking-wider shadow-[2px_2px_0px_#111111]">
                {t?.goBadge ?? 'GO!'}
              </span>
              <span className="material-symbols-outlined" aria-hidden="true">
                rocket_launch
              </span>
              <span>{t?.startMonitoring ?? 'START MONITORING!'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
