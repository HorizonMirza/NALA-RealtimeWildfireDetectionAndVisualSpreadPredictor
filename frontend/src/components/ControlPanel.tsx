import { useRef, useState } from 'react';
import type { FeedMode, FlightInfo, UploadedMedia } from '../types/nala';
import type { TranslationStrings } from '../i18n/translations';
import { DetectionParametersSlot } from './slots/DetectionParametersSlot';
import { FlightInfoSlot } from './slots/FlightInfoSlot';

interface ControlPanelProps {
  t: TranslationStrings;
  feedMode: FeedMode;
  onFeedModeChange: (mode: FeedMode) => void;
  uploadedMedia: UploadedMedia | null;
  onFileSelected: (file: File) => void;
  isPatrolling: boolean;
  onTogglePatrol: () => void;
  isExportingVideo: boolean;
  exportProgress: number;
  onDownloadVideo: () => void;
  onDownloadLog: () => void;
  confidenceThreshold: number;
  onConfidenceChange: (v: number) => void;
  iouThreshold: number;
  onIouChange: (v: number) => void;
  spreadWindowFrames: number;
  onSpreadWindowChange: (v: number) => void;
  windAlpha: number;
  flightInfo: FlightInfo;
  onFlightInfoChange: (next: FlightInfo) => void;
  onWindAlphaChange: (v: number) => void;
  onResetSettings: () => void;
  className?: string;
}

export function ControlPanel({
  t,
  feedMode,
  onFeedModeChange,
  uploadedMedia,
  onFileSelected,
  isPatrolling,
  onTogglePatrol,
  isExportingVideo,
  exportProgress,
  onDownloadVideo,
  onDownloadLog,
  confidenceThreshold,
  onConfidenceChange,
  iouThreshold,
  onIouChange,
  spreadWindowFrames,
  onSpreadWindowChange,
  windAlpha,
  flightInfo,
  onFlightInfoChange,
  onWindAlphaChange,
  onResetSettings,
  className = '',
}: ControlPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    onFileSelected(file);
  };

  return (
    <aside
      className={`${className} comic-panel bg-bg-card p-2.5 flex flex-col justify-between gap-3 lg:gap-2 lg:min-h-0 lg:h-full lg:overflow-hidden`}
    >
      <div className="comic-scroll flex flex-col gap-2 lg:min-h-0 lg:overflow-y-auto">
        {/* Mode Switch */}
        <section className="flex flex-col gap-1">
          <span className="font-headline text-title-md uppercase tracking-wide leading-none">
            {t.mode}
          </span>
          <div className="grid grid-cols-2 border-[3px] border-ink-black rounded-sm overflow-hidden">
            <button
              id="mode-live-btn"
              type="button"
              onClick={() => onFeedModeChange('live')}
              className={`py-1.5 px-1.5 font-body text-[11px] uppercase font-bold border-r-[3px] border-ink-black cursor-pointer transition-colors duration-snap ${
                feedMode === 'live'
                  ? 'bg-pop-red text-on-pop-red'
                  : 'bg-bg-paper text-ink-black hover:bg-pop-yellow/40'
              }`}
            >
              {t.liveStream}
            </button>
            <button
              id="mode-offline-btn"
              type="button"
              onClick={() => onFeedModeChange('offline')}
              className={`py-1.5 px-1.5 font-body text-[11px] uppercase font-bold cursor-pointer transition-colors duration-snap ${
                feedMode === 'offline'
                  ? 'bg-pop-red text-on-pop-red'
                  : 'bg-bg-paper text-ink-black hover:bg-pop-yellow/40'
              }`}
            >
              {t.offlineUpload}
            </button>
          </div>
        </section>

        {/* Offline Upload Dropzone (only shown in Offline mode) */}
        {feedMode === 'offline' && (
          <section className="flex flex-col gap-1">
            <span className="font-headline text-title-md uppercase tracking-wide leading-none">
              {t.uploadTitle}
            </span>
            <label
              htmlFor="drone-file-input"
              id="upload-dropzone"
              data-sfx="true"
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                handleFiles(e.dataTransfer.files);
              }}
              className={`border-[3px] border-dashed border-ink-black px-2 py-2.5 rounded-sm flex flex-col items-center justify-center text-center gap-0.5 cursor-pointer transition-colors duration-snap ${
                isDragging ? 'bg-pop-yellow' : 'bg-bg-paper hover:bg-pop-yellow'
              }`}
            >
              <span className="material-symbols-outlined text-headline-md" aria-hidden="true">
                cloud_upload
              </span>
              <span id="upload-status-text" className="font-mono text-[10px] break-all line-clamp-1">
                {uploadedMedia ? uploadedMedia.name : t.dropHint}
              </span>
              <input
                ref={fileInputRef}
                id="drone-file-input"
                type="file"
                accept="video/*,image/*"
                className="sr-only"
                onChange={(e) => {
                  handleFiles(e.target.files);
                  e.target.value = '';
                }}
              />
            </label>
          </section>
        )}

        {/* 4 Mandatory Sliders */}
        <DetectionParametersSlot
          t={t}
          confidenceThreshold={confidenceThreshold}
          iouThreshold={iouThreshold}
          spreadWindowFrames={spreadWindowFrames}
          windAlpha={windAlpha}
          onConfidenceChange={onConfidenceChange}
          onIouChange={onIouChange}
          onSpreadWindowChange={onSpreadWindowChange}
          onWindAlphaChange={onWindAlphaChange}
          onResetDefaults={onResetSettings}
        />

        <FlightInfoSlot t={t} value={flightInfo} onChange={onFlightInfoChange} />
      </div>

      {/* Mode-Specific Action Buttons */}
      <div className="flex flex-col gap-1.5 shrink-0">
        {feedMode === 'live' ? (
          <button
            id="start-patrol-btn"
            type="button"
            onClick={onTogglePatrol}
            className={`comic-shadow w-full py-2 px-3 font-headline text-headline-md uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer ${
              isPatrolling ? 'bg-pop-yellow text-on-pop-yellow' : 'bg-pop-red text-on-pop-red'
            }`}
          >
            <span className="material-symbols-outlined text-title-md" aria-hidden="true">
              {isPatrolling ? 'stop_circle' : 'play_circle'}
            </span>
            <span id="start-patrol-label">
              {isPatrolling ? t.stopStream : t.startLiveStream}
            </span>
          </button>
        ) : (
          <>
            <button
              id="download-video-btn"
              type="button"
              disabled={isExportingVideo}
              onClick={onDownloadVideo}
              className="relative overflow-hidden comic-shadow w-full bg-pop-blue text-on-pop-blue py-2 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1.5 cursor-pointer disabled:cursor-wait"
            >
              {/* LD1: Pop-Art Striped Yellow Fill Bar while Saving */}
              {isExportingVideo && (
                <div
                  className="absolute inset-y-0 left-0 border-r-2 border-[#111111] transition-all duration-150"
                  style={{
                    width: `${Math.max(4, Math.min(100, exportProgress))}%`,
                    backgroundImage:
                      'repeating-linear-gradient(-45deg, #FACC15, #FACC15 8px, #EAB308 8px, #EAB308 16px)',
                  }}
                />
              )}
              {isExportingVideo ? (
                <span className="relative z-10 inline-flex items-center gap-1.5 bg-[#FFFFFF]/95 text-[#111111] border-2 border-[#111111] px-2 py-0.5 font-mono text-[10px] font-bold leading-none tabular-nums">
                  <span className="material-symbols-outlined text-[14px] animate-spin" aria-hidden="true">
                    progress_activity
                  </span>
                  <span>
                    {t.exporting} {Math.round(exportProgress)}%
                  </span>
                </span>
              ) : (
                <>
                  <span className="material-symbols-outlined text-base shrink-0" aria-hidden="true">
                    download
                  </span>
                  <span>{t.downloadTrackedVideo}</span>
                </>
              )}
            </button>
            <button
              id="download-log-btn"
              type="button"
              onClick={onDownloadLog}
              className="comic-shadow w-full bg-pop-blue-dark text-on-pop-blue-dark py-1.5 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <span className="material-symbols-outlined text-base shrink-0" aria-hidden="true">
                description
              </span>
              <span>{t.downloadLog}</span>
            </button>
          </>
        )}
      </div>
    </aside>
  );
}
