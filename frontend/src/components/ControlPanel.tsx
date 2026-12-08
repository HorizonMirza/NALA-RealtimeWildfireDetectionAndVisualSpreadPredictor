import { useRef, useState } from 'react';
import type { FeedMode, LiveVideoSource, UploadedMedia } from '../types/nala';
import type { TranslationStrings } from '../i18n/translations';
import { ModelArchitectureSlot } from './slots/ModelArchitectureSlot';
import { DetectionParametersSlot } from './slots/DetectionParametersSlot';

interface ControlPanelProps {
  t: TranslationStrings;
  feedMode: FeedMode;
  onFeedModeChange: (mode: FeedMode) => void;
  liveSource: LiveVideoSource;
  onLiveSourceChange: (source: LiveVideoSource) => void;
  uploadedMedia: UploadedMedia | null;
  onFileSelected: (file: File) => void;
  isPatrolling: boolean;
  onTogglePatrol: () => void;
  isExportingVideo: boolean;
  onDownloadVideo: () => void;
  onDownloadLog: () => void;
  weightsPath: string;
  onWeightsPathChange: (path: string) => void;
  confidenceThreshold: number;
  onConfidenceChange: (v: number) => void;
  iouThreshold: number;
  onIouChange: (v: number) => void;
  spreadWindowFrames: number;
  onSpreadWindowChange: (v: number) => void;
  windAlpha: number;
  onWindAlphaChange: (v: number) => void;
  className?: string;
}

export function ControlPanel({
  t,
  feedMode,
  onFeedModeChange,
  liveSource,
  onLiveSourceChange,
  uploadedMedia,
  onFileSelected,
  isPatrolling,
  onTogglePatrol,
  isExportingVideo,
  onDownloadVideo,
  onDownloadLog,
  weightsPath,
  onWeightsPathChange,
  confidenceThreshold,
  onConfidenceChange,
  iouThreshold,
  onIouChange,
  spreadWindowFrames,
  onSpreadWindowChange,
  windAlpha,
  onWindAlphaChange,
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
      className={`${className} comic-panel bg-bg-card p-2.5 flex flex-col justify-between gap-2 min-h-0 h-full overflow-hidden`}
    >
      <div className="flex flex-col gap-2 min-h-0">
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

        {/* Mode-Specific Source Section */}
        {feedMode === 'live' ? (
          <section className="flex flex-col gap-1">
            <label
              htmlFor="video-source-select"
              className="font-headline text-title-md uppercase tracking-wide leading-none"
            >
              {t.videoSource}
            </label>
            <select
              id="video-source-select"
              value={liveSource}
              onChange={(e) => onLiveSourceChange(e.target.value as LiveVideoSource)}
              className="w-full bg-bg-paper border-[3px] border-ink-black px-2 py-1.5 font-mono text-[11px] font-bold uppercase cursor-pointer outline-none"
            >
              <option value="drone-sim">Drone Feed (Sim)</option>
              <option value="webcam-0">Webcam (0)</option>
              <option value="rtsp-stream">RTSP Stream</option>
            </select>
          </section>
        ) : (
          <section className="flex flex-col gap-1">
            <span className="font-headline text-title-md uppercase tracking-wide leading-none">
              {t.uploadTitle}
            </span>
            <label
              htmlFor="drone-file-input"
              id="upload-dropzone"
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
                onChange={(e) => handleFiles(e.target.files)}
              />
            </label>
          </section>
        )}

        {/* Model Weights Path */}
        <ModelArchitectureSlot
          t={t}
          weightsPath={weightsPath}
          onWeightsPathChange={onWeightsPathChange}
        />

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
        />
      </div>

      {/* Mode-Specific Primary Actions */}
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
              className="comic-shadow w-full bg-pop-blue text-on-pop-blue py-2 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60 disabled:cursor-wait"
            >
              <span className="material-symbols-outlined text-base shrink-0" aria-hidden="true">
                {isExportingVideo ? 'hourglass_top' : 'download'}
              </span>
              <span>{isExportingVideo ? t.exporting : t.downloadTrackedVideo}</span>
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
