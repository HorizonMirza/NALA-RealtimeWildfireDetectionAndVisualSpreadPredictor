import type { DetectionParametersSlotProps } from '../../types/nala';
import type { TranslationStrings } from '../../i18n/translations';

interface Props extends DetectionParametersSlotProps {
  t?: TranslationStrings;
  onResetDefaults?: () => void;
}

/**
 * Modular slot for the 4 mandatory detection & spread prediction parameters:
 * Confidence Threshold, IoU Threshold, Spread Window (Frames), and Wind Alpha.
 */
export function DetectionParametersSlot({
  confidenceThreshold = 0.25,
  iouThreshold = 0.45,
  spreadWindowFrames = 30,
  windAlpha = 0.7,
  onConfidenceChange,
  onIouChange,
  onSpreadWindowChange,
  onWindAlphaChange,
  onResetDefaults,
  t,
}: Props) {
  return (
    <section
      aria-label="Detection Parameters"
      className="border-[3px] border-ink-black bg-bg-paper p-2 short:p-1.5 rounded-sm flex flex-col gap-2 short:gap-1"
    >
      <h3 className="font-headline text-title-md uppercase tracking-wide leading-none">
        {t?.settings ?? 'SETTINGS'}
      </h3>

      <div className="flex flex-col gap-3 short:gap-1.5 bg-bg-card border-2 border-ink-black p-2.5 short:p-2">
        {/* 1. Confidence Threshold */}
        <label className="flex flex-col gap-1.5 short:gap-0.5">
          <div className="flex items-center justify-between font-mono text-[10px] font-bold uppercase">
            <span>{t?.confidence ?? 'Confidence'}</span>
            <span className="bg-pop-yellow text-on-pop-yellow border border-ink-black px-1.5 py-0.5 tabular-nums leading-none">
              {confidenceThreshold.toFixed(2)}
            </span>
          </div>
          <input
            type="range"
            min={0.05}
            max={0.95}
            step={0.05}
            value={confidenceThreshold}
            onChange={(e) => onConfidenceChange?.(parseFloat(e.target.value))}
            className="w-full accent-pop-red cursor-pointer h-1.5 mt-0.5"
          />
        </label>

        {/* 2. IoU Threshold */}
        <label className="flex flex-col gap-1.5 short:gap-0.5">
          <div className="flex items-center justify-between font-mono text-[10px] font-bold uppercase">
            <span>{t?.iouThreshold ?? 'IoU Threshold'}</span>
            <span className="bg-pop-yellow text-on-pop-yellow border border-ink-black px-1.5 py-0.5 tabular-nums leading-none">
              {iouThreshold.toFixed(2)}
            </span>
          </div>
          <input
            type="range"
            min={0.1}
            max={0.95}
            step={0.05}
            value={iouThreshold}
            onChange={(e) => onIouChange?.(parseFloat(e.target.value))}
            className="w-full accent-pop-red cursor-pointer h-1.5 mt-0.5"
          />
        </label>

        {/* 3. Spread Window (Frames) */}
        <label className="flex flex-col gap-1.5 short:gap-0.5">
          <div className="flex items-center justify-between font-mono text-[10px] font-bold uppercase">
            <span>{t?.spreadWindow ?? 'Spread Window'}</span>
            <span className="bg-pop-yellow text-on-pop-yellow border border-ink-black px-1.5 py-0.5 tabular-nums leading-none">
              {spreadWindowFrames}f
            </span>
          </div>
          <input
            type="range"
            min={5}
            max={120}
            step={5}
            value={spreadWindowFrames}
            onChange={(e) => onSpreadWindowChange?.(parseInt(e.target.value, 10))}
            className="w-full accent-pop-blue cursor-pointer h-1.5 mt-0.5"
          />
        </label>

        {/* 4. Fire vs. Smoke Wind Weight (Alpha) */}
        <label className="flex flex-col gap-1.5 short:gap-0.5">
          <div className="flex items-center justify-between font-mono text-[10px] font-bold uppercase">
            <span>{t?.windWeight ?? 'Wind Weight (α)'}</span>
            <span className="bg-pop-yellow text-on-pop-yellow border border-ink-black px-1.5 py-0.5 tabular-nums leading-none">
              {windAlpha.toFixed(2)}
            </span>
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={windAlpha}
            onChange={(e) => onWindAlphaChange?.(parseFloat(e.target.value))}
            className="w-full accent-pop-blue cursor-pointer h-1.5 mt-0.5"
          />
        </label>

        {/* D1: Full-Width Reset Default Button Inside Box */}
        {onResetDefaults && (
          <button
            id="reset-settings-btn"
            type="button"
            onClick={onResetDefaults}
            title={t?.resetDefaultTooltip ?? 'Reset to default settings (0.25 / 0.45 / 30F / 0.70)'}
            className="mt-0.5 w-full border-2 border-ink-black bg-bg-paper hover:bg-pop-yellow text-ink-black hover:text-on-pop-yellow py-1.5 px-2 font-mono text-[10px] font-bold uppercase leading-none flex items-center justify-center gap-1 cursor-pointer transition-colors duration-snap shadow-[2px_2px_0px_#111111] active:translate-x-[2px] active:translate-y-[2px] active:shadow-none"
          >
            <span aria-hidden="true">↺</span>
            <span>{t?.resetDefault ?? 'RESET DEFAULT'}</span>
          </button>
        )}
      </div>
    </section>
  );
}
