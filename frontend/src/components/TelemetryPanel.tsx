import { useEffect, useRef } from 'react';
import type { FeedMode, TelemetryLogEvent, WindVector } from '../types/nala';
import type { TranslationStrings } from '../i18n/translations';
import { directionText, type Orientation } from '../utils/direction';

interface TelemetryPanelProps {
  t: TranslationStrings;
  feedMode: FeedMode;
  fps: number;
  activeDetections: number;
  expandingHotspots: number;
  totalEvents: number;
  wind: WindVector;
  orientation: Orientation;
  isStreaming: boolean;
  logs: TelemetryLogEvent[];
  onExportCsv: () => void;
  className?: string;
}

export function TelemetryPanel({
  t,
  feedMode,
  fps,
  activeDetections,
  expandingHotspots,
  totalEvents,
  wind,
  orientation,
  isStreaming,
  logs,
  onExportCsv,
  className = '',
}: TelemetryPanelProps) {
  const tableScrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (tableScrollRef.current) {
      tableScrollRef.current.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [logs.length]);

  const riskLabel =
    wind.spreadRisk === 'EXTREME'
      ? t.riskExtreme
      : wind.spreadRisk === 'HIGH'
        ? t.riskHigh
        : wind.spreadRisk === 'MODERATE'
          ? t.riskModerate
          : t.riskLow;

  const windDisplay = isStreaming && wind.known !== false
    ? `${directionText(wind.degrees, orientation, t)} ${wind.speedKmh} km/h`
    : t.unknown;

  return (
    <aside className={`${className} flex flex-col gap-2 lg:min-h-0 lg:h-full lg:overflow-hidden`}>
      {/* Mode-Aware Metrics */}
      {feedMode === 'live' ? (
        <div className="grid grid-cols-2 gap-2 shrink-0">
          <article className="comic-panel bg-bg-card text-ink-black px-2.5 py-2">
            <p className="font-mono text-[10px] uppercase font-bold">{t.liveFps}</p>
            <p className="font-display text-display-lg-mobile leading-none tabular-nums mt-0.5">
              {isStreaming ? fps.toFixed(1) : '0.0'}
            </p>
          </article>

          <article className="comic-panel bg-pop-blue text-on-pop-blue px-2.5 py-2">
            <p className="font-mono text-[10px] uppercase font-bold">{t.activeDetections}</p>
            <p className="font-display text-display-lg-mobile leading-none tabular-nums comic-text-outline mt-0.5">
              {isStreaming ? activeDetections : 0}
            </p>
          </article>

          <article className="comic-panel bg-pop-yellow text-on-pop-yellow px-2.5 py-2">
            <p className="font-mono text-[10px] uppercase font-bold">{t.expandingHotspots}</p>
            <p
              id="hotspot-count"
              className="font-display text-display-lg-mobile leading-none tabular-nums mt-0.5"
            >
              {isStreaming ? expandingHotspots : 0}
            </p>
          </article>

          <article className="comic-panel bg-bg-card text-ink-black px-2.5 py-2">
            <p className="font-mono text-[10px] uppercase font-bold">{t.inferredWind}</p>
            <p
              className={`font-headline uppercase leading-tight mt-0.5 ${
                windDisplay.length > 12 ? 'text-title-md' : 'text-headline-md'
              }`}
            >
              {windDisplay}
            </p>
          </article>
        </div>
      ) : (
        <div className="flex flex-col gap-2 shrink-0">
          <div className="grid grid-cols-2 gap-2">
            <article className="comic-panel bg-pop-blue text-on-pop-blue px-2 py-2">
              <p className="font-mono text-[9.5px] uppercase font-bold whitespace-nowrap tracking-tight">
                {t.totalLoggedEvents}
              </p>
              <p
                id="total-events-count"
                className="font-display text-display-lg-mobile leading-none tabular-nums comic-text-outline mt-0.5"
              >
                {totalEvents}
              </p>
            </article>

            <article className="comic-panel bg-pop-yellow text-on-pop-yellow px-2 py-2">
              <p className="font-mono text-[9.5px] uppercase font-bold whitespace-nowrap tracking-tight">
                {t.expandingHotspots}
              </p>
              <p
                id="hotspot-count"
                className="font-display text-display-lg-mobile leading-none tabular-nums mt-0.5"
              >
                {expandingHotspots}
              </p>
            </article>
          </div>

          <article className="comic-panel bg-bg-card text-ink-black px-2.5 py-2 flex items-center justify-between">
            <div>
              <p className="font-mono text-[10px] uppercase font-bold">{t.latestInferredWind}</p>
              <p className="font-headline text-headline-md uppercase leading-tight">
                {windDisplay}
              </p>
            </div>
            <span className="bg-pop-yellow text-on-pop-yellow border-2 border-ink-black px-2 py-0.5 font-mono text-[10px] font-bold uppercase">
              {isStreaming && wind.known !== false ? riskLabel : '-'}
            </span>
          </article>
        </div>
      )}

      {/* Structured Detection Log Table */}
      <article className="comic-panel bg-bg-card text-ink-black flex flex-col flex-1 min-h-[220px] max-h-[280px] lg:min-h-0 lg:max-h-none overflow-hidden">
        <header className="bg-pop-yellow text-on-pop-yellow border-b-[3px] border-ink-black px-2.5 py-1.5 flex items-center justify-between gap-2 shrink-0">
          <h3 className="font-headline text-headline-md uppercase tracking-wide leading-none">
            {t.eventLogTable}
          </h3>
          <button
            type="button"
            onClick={onExportCsv}
            title={t.exportCsvTooltip}
            className="bg-[#FFFFFF] text-[#111111] border-2 border-[#111111] px-2 py-0.5 font-mono text-[10px] font-bold uppercase cursor-pointer hover:bg-pop-blue hover:text-on-pop-blue transition-colors duration-snap"
          >
            XLS
          </button>
        </header>

        <div ref={tableScrollRef} className="comic-scroll flex-1 min-h-0 overflow-y-auto">
          <table className="w-full border-collapse font-mono text-[10px] tabular-nums">
            <thead className="sticky top-0 bg-bg-paper border-b-2 border-ink-black z-10">
              <tr className="text-left uppercase">
                <th className="py-1 px-1.5 border-r border-ink-black/30">{t.colSec}</th>
                <th className="py-1 px-1.5 border-r border-ink-black/30">{t.colFrame}</th>
                <th className="py-1 px-1.5 border-r border-ink-black/30">{t.colId}</th>
                <th className="py-1 px-1.5">{t.colClass}</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((entry, idx) => {
                const classLabel =
                  entry.severity === 'fire'
                    ? t.classFire
                    : entry.severity === 'smoke'
                      ? t.classSmoke
                      : t.classSystem;
                const badgeClass =
                  entry.severity === 'fire'
                    ? 'bg-pop-red text-on-pop-red'
                    : entry.severity === 'smoke'
                      ? 'bg-pop-yellow text-on-pop-yellow'
                      : 'bg-bg-paper text-ink-black';

                return (
                  <tr
                    key={entry.id}
                    className="border-b border-ink-black/25 last:border-b-0 hover:bg-bg-paper/60"
                  >
                    <td className="py-1 px-1.5 border-r border-ink-black/20">
                      {(entry.timestampSec ?? idx * 0.5).toFixed(2)}
                    </td>
                    <td className="py-1 px-1.5 border-r border-ink-black/20">
                      {entry.frameId ?? idx}
                    </td>
                    <td className="py-1 px-1.5 border-r border-ink-black/20">
                      {entry.trackId ?? '-'}
                    </td>
                    <td className="py-1 px-1.5">
                      <span
                        className={`inline-block border border-ink-black px-1.5 py-0.2 font-bold uppercase ${badgeClass}`}
                      >
                        {classLabel}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </article>
    </aside>
  );
}
