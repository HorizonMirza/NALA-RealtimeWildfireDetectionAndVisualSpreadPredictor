interface ComicToastProps {
  message: string | null;
  onDismiss: () => void;
}

export function ComicToast({ message, onDismiss }: ComicToastProps) {
  if (!message) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-5 right-5 z-40 max-w-sm comic-panel bg-pop-yellow text-on-pop-yellow px-gutter-md py-gutter-sm flex items-center justify-between gap-gutter-md"
    >
      <span className="font-mono text-mono-sm uppercase font-bold">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="border-2 border-ink-black bg-bg-card text-ink-black w-6 h-6 flex items-center justify-center cursor-pointer shrink-0"
      >
        <span className="material-symbols-outlined text-label-sm" aria-hidden="true">
          close
        </span>
      </button>
    </div>
  );
}
