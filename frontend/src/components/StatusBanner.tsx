import type { TranslationStrings } from '../i18n/translations';

interface Props {
  t: TranslationStrings;
  message: string;
  /** Errors can be closed; connection states disappear on their own */
  onDismiss?: () => void;
}

/** Comic caption across the top of the viewport that tells the operator what went wrong. */
export function StatusBanner({ t, message, onDismiss }: Props) {
  return (
    <div
      id="status-banner"
      role={onDismiss ? 'alert' : 'status'}
      className={`absolute top-2.5 inset-x-2.5 z-30 border-[3px] border-[#111111] shadow-[4px_4px_0px_#111111] px-3 py-2 flex items-center justify-between gap-3 ${
        onDismiss ? 'bg-pop-red text-on-pop-red' : 'bg-pop-yellow text-on-pop-yellow'
      }`}
    >
      <span className="font-body text-[12px] font-bold uppercase leading-tight">{message}</span>
      {onDismiss && (
        <button
          id="status-banner-close"
          type="button"
          onClick={onDismiss}
          aria-label={t.closeNotice}
          title={t.closeNotice}
          className="shrink-0 bg-[#FFFFFF] text-[#111111] border-2 border-[#111111] w-6 h-6 font-mono text-[12px] font-bold leading-none cursor-pointer hover:bg-pop-yellow"
        >
          X
        </button>
      )}
    </div>
  );
}
