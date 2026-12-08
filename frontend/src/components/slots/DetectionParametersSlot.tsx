import type { DetectionParametersSlotProps } from '../../types/nala';

/**
 * Modular slot for future Confidence & IoU threshold sliders.
 * Plug in live parameter bindings once inference backend is connected.
 */
export function DetectionParametersSlot({
  confidenceThreshold,
  iouThreshold,
  onConfidenceChange,
  onIouChange,
}: DetectionParametersSlotProps) {
  const isInteractive = Boolean(onConfidenceChange && onIouChange);

  return (
    <section
      aria-label="Detection Parameters Slot"
      className="border-[3px] border-ink-black bg-bg-paper p-2 rounded-sm flex flex-col gap-1.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-gutter-xs">
        <h3 className="font-headline text-title-md uppercase tracking-wide">DETECTION PARAMETERS</h3>
        <span className="bg-bg-card text-ink-black border-2 border-ink-black px-gutter-xs py-0.5 font-mono text-mono-sm uppercase">
          {isInteractive ? 'LIVE' : 'SLOT'}
        </span>
      </div>

      {isInteractive ? (
        <div className="flex flex-col gap-gutter-sm bg-bg-card border-2 border-ink-black p-gutter-sm">
          <label className="flex flex-col gap-1 font-mono text-mono-sm">
            <span>CONFIDENCE: {Math.round((confidenceThreshold ?? 0.5) * 100)}%</span>
            <input
              type="range"
              min={0.1}
              max={0.95}
              step={0.05}
              value={confidenceThreshold ?? 0.5}
              onChange={(e) => onConfidenceChange?.(parseFloat(e.target.value))}
              className="accent-pop-red"
            />
          </label>
          <label className="flex flex-col gap-1 font-mono text-mono-sm">
            <span>IOU: {Math.round((iouThreshold ?? 0.45) * 100)}%</span>
            <input
              type="range"
              min={0.1}
              max={0.95}
              step={0.05}
              value={iouThreshold ?? 0.45}
              onChange={(e) => onIouChange?.(parseFloat(e.target.value))}
              className="accent-pop-blue"
            />
          </label>
        </div>
      ) : (
        <div className="border-2 border-dashed border-ink-black bg-bg-card px-2 py-1.5 text-center">
          <p className="font-mono text-[11px] uppercase leading-tight">CONFIDENCE &amp; IOU SLIDERS</p>
          <p className="font-mono text-[9px] text-ink-black/70 uppercase">
            MODULAR PARAMETER SLOT
          </p>
        </div>
      )}
    </section>
  );
}
