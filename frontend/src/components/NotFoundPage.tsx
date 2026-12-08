import { playUiSfx } from '../utils/soundEffects';
import type { TranslationStrings } from '../i18n/translations';

interface NotFoundPageProps {
  onGoHome: () => void;
  t?: TranslationStrings;
}

export function NotFoundPage({ onGoHome, t }: NotFoundPageProps) {
  const handleBack = () => {
    playUiSfx();
    onGoHome();
  };

  return (
    <div className="force-light-modal fixed inset-0 z-50 flex items-center justify-center p-gutter-md bg-[#FAF5E8]">
      {/* Full-Screen Pop-Art Sunburst Background */}
      <img
        src="/demo-bg/bg-1.svg"
        alt=""
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 w-screen h-screen object-cover select-none"
      />

      {/* Action Tilt 404 Comic Card */}
      <div className="relative z-10 max-w-xl w-full pt-8 px-2 sm:px-0">
        <div className="absolute inset-0 top-8 mx-2 sm:mx-0 bg-pop-yellow border-[3px] border-[#111111] translate-x-2.5 translate-y-2.5 sm:translate-x-3 sm:translate-y-3 -rotate-1" />
        <div className="relative comic-panel bg-[#FFFFFF] text-[#111111] p-5 sm:p-gutter-xl flex flex-col items-center text-center gap-gutter-md -rotate-1">
          <div className="-mt-14 bg-pop-red border-[3px] border-[#111111] comic-badge px-8 py-2 rotate-1">
            <h1 className="font-display text-[64px] text-pop-yellow nala-title-3d uppercase leading-none tracking-widest">
              404
            </h1>
          </div>

          <div className="bg-pop-yellow border-[3px] border-[#111111] px-gutter-md py-gutter-xs comic-badge">
            <p className="font-body text-label-sm sm:text-label-lg text-[#111111] uppercase font-bold">
              {t?.notFoundTitle ?? 'SIGNAL LOST! PAGE NOT FOUND'}
            </p>
          </div>

          <p className="font-body text-body-md text-[#111111] max-w-md">
            {t?.notFoundDesc ??
              'The page you are looking for was not found on NALA radar. Return to the main page to start monitoring.'}
          </p>

          <div className="pt-gutter-xs rotate-1">
            <button
              type="button"
              onClick={handleBack}
              className="comic-shadow btn-yellow-flash relative z-10 bg-pop-red text-on-pop-red px-8 py-3 font-headline text-headline-lg uppercase tracking-wider flex items-center justify-center gap-gutter-sm cursor-pointer"
            >
              <span className="btn-pop-badge pointer-events-none opacity-0 scale-50 transition-all duration-150 absolute -top-4 -right-5 bg-pop-red text-pop-yellow border-[3px] border-[#111111] px-2 py-0.5 font-headline text-label-lg tracking-wider shadow-[2px_2px_0px_#111111]">
                GO!
              </span>
              <span className="material-symbols-outlined" aria-hidden="true">
                home
              </span>
              <span>{t?.backToNala ?? 'BACK TO NALA!'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
