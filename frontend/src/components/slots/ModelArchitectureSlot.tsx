import type { ModelArchitectureSlotProps } from '../../types/nala';

/**
 * Modular slot for future ML Model Architecture selector (e.g., YOLOv8, YOLOv11, RT-DETR).
 * Plug in trained model options once training is complete.
 */
export function ModelArchitectureSlot({
  selectedModel,
  availableModels,
  onSelectModel,
}: ModelArchitectureSlotProps) {
  const hasModels = availableModels && availableModels.length > 0;

  return (
    <section
      aria-label="Model Architecture Slot"
      className="border-[3px] border-ink-black bg-bg-paper p-2 rounded-sm flex flex-col gap-1.5"
    >
      <div className="flex items-center justify-between gap-gutter-xs">
        <h3 className="font-headline text-title-md uppercase tracking-wide">MODEL ARCHITECTURE</h3>
        <span className="bg-pop-yellow text-on-pop-yellow border-2 border-ink-black px-gutter-xs py-0.5 font-mono text-mono-sm uppercase">
          {hasModels ? 'READY' : 'SLOT'}
        </span>
      </div>

      {hasModels ? (
        <div className="grid grid-cols-2 gap-gutter-xs">
          {availableModels.map((model) => {
            const active = model === selectedModel;
            return (
              <button
                key={model}
                type="button"
                onClick={() => onSelectModel?.(model)}
                className={`border-2 border-ink-black px-gutter-sm py-gutter-xs font-mono text-mono-sm uppercase cursor-pointer comic-btn-press ${
                  active ? 'bg-pop-red text-on-pop-red' : 'bg-bg-card text-ink-black'
                }`}
              >
                {model}
              </button>
            );
          })}
        </div>
      ) : (
        <div className="border-2 border-dashed border-ink-black bg-bg-card px-2 py-1.5 text-center">
          <p className="font-mono text-[11px] uppercase leading-tight">MODULAR MODEL SELECTOR</p>
          <p className="font-mono text-[9px] text-ink-black/70 uppercase">
            AWAITING TRAINED WEIGHTS
          </p>
        </div>
      )}
    </section>
  );
}
