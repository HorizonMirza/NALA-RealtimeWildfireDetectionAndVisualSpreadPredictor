import { useState } from 'react';
import type { FlightInfo } from '../../types/nala';
import type { TranslationStrings } from '../../i18n/translations';

interface Props {
  t: TranslationStrings;
  value: FlightInfo;
  onChange: (next: FlightInfo) => void;
}

type Field = keyof FlightInfo;

const LIMITS: Record<Field, { min: number; max: number }> = {
  headingDeg: { min: 0, max: 360 },
  altitudeMeters: { min: 0, max: 10000 },
  lat: { min: -90, max: 90 },
  lon: { min: -180, max: 180 },
};

/**
 * Optional flight data typed in by the operator. Nothing is assumed: empty fields stay out of
 * exports, and directions stay relative to the screen until a camera heading is given.
 */
export function FlightInfoSlot({ t, value, onChange }: Props) {
  const [invalid, setInvalid] = useState<Partial<Record<Field, boolean>>>({});

  const handleInput = (field: Field, input: HTMLInputElement) => {
    const { min, max } = LIMITS[field];
    const parsed = input.valueAsNumber;
    const ok = Number.isFinite(parsed) && parsed >= min && parsed <= max;
    setInvalid((prev) => ({ ...prev, [field]: !ok && (input.value !== '' || input.validity.badInput) }));
    onChange({ ...value, [field]: ok ? parsed : null });
  };

  const fields: Array<{ field: Field; label: string; placeholder: string }> = [
    { field: 'headingDeg', label: t.heading, placeholder: '0-360°' },
    { field: 'altitudeMeters', label: t.altitude, placeholder: 'm' },
    { field: 'lat', label: 'Lat', placeholder: '-90..90' },
    { field: 'lon', label: 'Lon', placeholder: '-180..180' },
  ];

  return (
    <section
      aria-label={t.flightInfo}
      className="border-[3px] border-ink-black bg-bg-paper p-2 rounded-sm flex flex-col gap-1.5"
    >
      <h3 className="font-headline text-title-md uppercase tracking-wide leading-none">
        {t.flightInfo}
      </h3>
      <div className="grid grid-cols-2 gap-1.5">
        {fields.map(({ field, label, placeholder }) => (
          <label
            key={field}
            title={field === 'headingDeg' ? t.headingTooltip : undefined}
            className="flex flex-col gap-0.5 font-mono text-[10px] font-bold uppercase min-w-0"
          >
            <span>{label}</span>
            <input
              id={`flight-${field}`}
              type="number"
              inputMode="decimal"
              {...LIMITS[field]}
              step="any"
              placeholder={placeholder}
              defaultValue={value[field] ?? ''}
              aria-invalid={invalid[field] ? true : undefined}
              onChange={(e) => handleInput(field, e.currentTarget)}
              className={`w-full border-2 border-ink-black px-1.5 py-1 font-mono text-[11px] tabular-nums text-[#111111] placeholder:text-[#111111]/45 ${
                invalid[field] ? 'bg-pop-yellow' : 'bg-[#FFFFFF]'
              }`}
            />
          </label>
        ))}
      </div>
    </section>
  );
}
