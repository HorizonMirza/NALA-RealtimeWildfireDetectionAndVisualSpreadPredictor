import type { ModelArchitectureSlotProps } from '../../types/nala';
import type { TranslationStrings } from '../../i18n/translations';

interface Props extends ModelArchitectureSlotProps {
  t?: TranslationStrings;
}

/**
 * Modular slot for ML Model Weights Path / Architecture selection.
 */
export function ModelArchitectureSlot({
  weightsPath = 'backend/models/best.pt',
  onWeightsPathChange,
  t,
}: Props) {
  return (
    <section
      aria-label="Model Weights Path"
      className="border-[3px] border-ink-black bg-bg-paper p-2 rounded-sm flex flex-col gap-1"
    >
      <label
        htmlFor="model-weights-path"
        className="font-headline text-title-md uppercase tracking-wide leading-none"
      >
        {t?.modelWeightsPath ?? 'MODEL WEIGHTS PATH'}
      </label>
      <input
        id="model-weights-path"
        type="text"
        value={weightsPath}
        onChange={(e) => onWeightsPathChange?.(e.target.value)}
        placeholder="backend/models/best.pt"
        className="w-full bg-bg-card border-2 border-ink-black px-2 py-1 font-mono text-[11px] text-ink-black outline-none focus:bg-pop-yellow/25"
      />
    </section>
  );
}
