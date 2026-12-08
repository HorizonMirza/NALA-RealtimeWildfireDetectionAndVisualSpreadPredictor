import { useRef, useState } from 'react';
import type { FeedMode, UploadedMedia } from '../types/nala';
import { ModelArchitectureSlot } from './slots/ModelArchitectureSlot';
import { DetectionParametersSlot } from './slots/DetectionParametersSlot';

interface ControlPanelProps {
  feedMode: FeedMode;
  onFeedModeChange: (mode: FeedMode) => void;
  uploadedMedia: UploadedMedia | null;
  onFileSelected: (file: File) => void;
  isPatrolling: boolean;
  onTogglePatrol: () => void;
  isExportingVideo: boolean;
  onDownloadVideo: () => void;
  onDownloadLog: () => void;
  webcamEnabled: boolean;
  onToggleWebcam: () => void;
  className?: string;
  orientation?: 'vertical' | 'horizontal';
}

export function ControlPanel({
  feedMode,
  onFeedModeChange,
  uploadedMedia,
  onFileSelected,
  isPatrolling,
  onTogglePatrol,
  isExportingVideo,
  onDownloadVideo,
  onDownloadLog,
  webcamEnabled,
  onToggleWebcam,
  className = '',
  orientation = 'vertical',
}: ControlPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    onFileSelected(file);
  };

  const fileInputNode = (
    <input
      ref={fileInputRef}
      id="drone-file-input"
      type="file"
      accept="video/*,image/*"
      className="sr-only"
      onChange={(e) => handleFiles(e.target.files)}
    />
  );

  if (orientation === 'horizontal') {
    return (
      <aside
        className={`${className} comic-panel bg-bg-card p-2.5 flex items-stretch gap-2.5 min-h-0 h-full overflow-hidden`}
      >
        {/* Col 1: Mode + Upload */}
        <div className="flex flex-col justify-between gap-1.5 w-60 shrink-0">
          <div className="bg-pop-yellow text-on-pop-yellow border-[3px] border-ink-black px-2 py-1 comic-badge text-center">
            <h2 className="font-headline text-headline-md uppercase tracking-wider leading-none">
              CONTROL PANEL!
            </h2>
          </div>

          <div className="grid grid-cols-2 border-[3px] border-ink-black rounded-sm overflow-hidden">
            <button
              id="mode-live-btn"
              type="button"
              onClick={() => onFeedModeChange('live')}
              className={`py-1 px-1.5 font-body text-[11px] uppercase font-bold border-r-[3px] border-ink-black cursor-pointer ${
                feedMode === 'live'
                  ? 'bg-pop-red text-on-pop-red'
                  : 'bg-bg-paper text-ink-black hover:bg-pop-yellow/40'
              }`}
            >
              LIVE STREAM
            </button>
            <button
              id="mode-offline-btn"
              type="button"
              onClick={() => onFeedModeChange('offline')}
              className={`py-1 px-1.5 font-body text-[11px] uppercase font-bold cursor-pointer ${
                feedMode === 'offline'
                  ? 'bg-pop-red text-on-pop-red'
                  : 'bg-bg-paper text-ink-black hover:bg-pop-yellow/40'
              }`}
            >
              OFFLINE UPLOAD
            </button>
          </div>

          <div className="flex gap-1.5">
            {feedMode === 'live' && (
              <button
                type="button"
                onClick={onToggleWebcam}
                className={`flex-1 border-[3px] border-ink-black px-2 py-1 font-mono text-[10px] uppercase flex items-center justify-center gap-1 cursor-pointer ${
                  webcamEnabled ? 'bg-pop-yellow text-on-pop-yellow' : 'bg-bg-paper text-ink-black'
                }`}
              >
                <span className="material-symbols-outlined text-sm" aria-hidden="true">
                  {webcamEnabled ? 'videocam' : 'videocam_off'}
                </span>
                <span>{webcamEnabled ? 'WEBCAM ON' : 'WEBCAM'}</span>
              </button>
            )}
            <label
              htmlFor="drone-file-input"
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
              className={`flex-1 border-[3px] border-dashed border-ink-black px-2 py-1 flex items-center justify-center gap-1 cursor-pointer font-mono text-[10px] uppercase ${
                isDragging ? 'bg-pop-yellow' : 'bg-bg-paper hover:bg-pop-yellow'
              }`}
            >
              <span className="material-symbols-outlined text-sm" aria-hidden="true">
                cloud_upload
              </span>
              <span className="truncate">{uploadedMedia ? uploadedMedia.name : 'UPLOAD'}</span>
              {fileInputNode}
            </label>
          </div>
        </div>

        {/* Col 2: Modular ML Slots */}
        <div className="flex-1 grid grid-cols-2 gap-2 min-w-0 items-center">
          <ModelArchitectureSlot />
          <DetectionParametersSlot />
        </div>

        {/* Col 3: Action Buttons */}
        <div className="flex flex-col justify-between gap-1.5 w-52 shrink-0">
          <button
            id="start-patrol-btn"
            type="button"
            onClick={onTogglePatrol}
            className={`comic-shadow w-full py-1.5 px-2 font-headline text-headline-md uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer ${
              isPatrolling ? 'bg-pop-yellow text-on-pop-yellow' : 'bg-pop-red text-on-pop-red'
            }`}
          >
            <span>{isPatrolling ? 'PATROL ACTIVE!' : 'START PATROL!'}</span>
          </button>
          <button
            id="download-video-btn"
            type="button"
            disabled={isExportingVideo}
            onClick={onDownloadVideo}
            className="comic-shadow w-full bg-pop-blue text-on-pop-blue py-1.5 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1 cursor-pointer disabled:opacity-60"
          >
            <span className="material-symbols-outlined text-sm" aria-hidden="true">
              {isExportingVideo ? 'hourglass_top' : 'videocam'}
            </span>
            <span>{isExportingVideo ? 'RECORDING...' : 'TRACKED VIDEO'}</span>
          </button>
          <button
            id="download-log-btn"
            type="button"
            onClick={onDownloadLog}
            className="comic-shadow w-full bg-pop-blue-dark text-on-pop-blue-dark py-1.5 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1 cursor-pointer"
          >
            <span className="material-symbols-outlined text-sm" aria-hidden="true">
              description
            </span>
            <span>DOWNLOAD LOG</span>
          </button>
        </div>
      </aside>
    );
  }

  return (
    <aside
      className={`${className} comic-panel bg-bg-card p-2.5 flex flex-col justify-between gap-2 min-h-0 h-full overflow-hidden`}
    >
      <div className="flex flex-col gap-2 min-h-0">
        {/* Yellow Comic Header Badge */}
        <div className="bg-pop-yellow text-on-pop-yellow border-[3px] border-ink-black px-2 py-1 comic-badge text-center shrink-0">
          <h2 className="font-headline text-headline-md uppercase tracking-wider leading-none">
            CONTROL PANEL!
          </h2>
        </div>

        {/* Input Mode Toggle Switch */}
        <section className="flex flex-col gap-1.5">
          <span className="font-body text-[11px] uppercase font-bold leading-none">
            INPUT FEED MODE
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
              LIVE STREAM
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
              OFFLINE UPLOAD
            </button>
          </div>

          {/* Live Stream Webcam Toggle */}
          {feedMode === 'live' && (
            <button
              type="button"
              onClick={onToggleWebcam}
              className={`border-[3px] border-ink-black px-2 py-1 font-mono text-[11px] uppercase flex items-center justify-center gap-1.5 cursor-pointer comic-btn-press ${
                webcamEnabled
                  ? 'bg-pop-yellow text-on-pop-yellow'
                  : 'bg-bg-paper text-ink-black hover:bg-pop-yellow/50'
              }`}
            >
              <span className="material-symbols-outlined text-sm" aria-hidden="true">
                {webcamEnabled ? 'videocam' : 'videocam_off'}
              </span>
              <span>{webcamEnabled ? 'WEBCAM FEED: ON' : 'ENABLE WEBCAM FEED'}</span>
            </button>
          )}

          {/* Dashed-border Drag & Drop Upload Box */}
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
            className={`border-[3px] border-dashed border-ink-black px-2 py-2 rounded-sm flex flex-col items-center justify-center text-center gap-0.5 cursor-pointer transition-colors duration-snap ${
              isDragging ? 'bg-pop-yellow' : 'bg-bg-paper hover:bg-pop-yellow'
            }`}
          >
            <span className="material-symbols-outlined text-headline-md" aria-hidden="true">
              cloud_upload
            </span>
            <span className="font-body text-[11px] uppercase font-bold leading-tight">
              UPLOAD DRONE VIDEO / IMAGE
            </span>
            <span id="upload-status-text" className="font-mono text-[10px] break-all line-clamp-1">
              {uploadedMedia ? `LOADED: ${uploadedMedia.name.toUpperCase()}` : 'MP4, MOV, JPG READY'}
            </span>
            {fileInputNode}
          </label>
        </section>

        {/* Modular Placeholder Slots */}
        <ModelArchitectureSlot />
        <DetectionParametersSlot />
      </div>

      {/* Three Stacked Comic Action Buttons */}
      <div className="flex flex-col gap-1.5 shrink-0">
        <button
          id="start-patrol-btn"
          type="button"
          onClick={onTogglePatrol}
          className={`comic-shadow relative w-full py-2 px-3 font-headline text-headline-md uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer ${
            isPatrolling ? 'bg-pop-yellow text-on-pop-yellow' : 'bg-pop-red text-on-pop-red'
          }`}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M12 1L14.8 7.5L21.8 6.2L17.2 11.7L22.5 16.5L15.4 16.8L14.2 23.5L10.5 17.7L4.2 20.4L7.1 13.8L1.5 10.2L8.5 9.2L7.8 2.2L12 1Z"
              fill={isPatrolling ? '#D93829' : '#FACC15'}
              stroke="#111111"
              strokeWidth="2"
            />
          </svg>
          <span id="start-patrol-label">
            {isPatrolling ? 'PATROL ACTIVE!' : 'START PATROL!'}
          </span>
        </button>

        <button
          id="download-video-btn"
          type="button"
          disabled={isExportingVideo}
          onClick={onDownloadVideo}
          className="comic-shadow w-full bg-pop-blue text-on-pop-blue py-1.5 px-2 font-body text-[11px] uppercase font-bold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-60 disabled:cursor-wait"
        >
          <span className="material-symbols-outlined text-base shrink-0" aria-hidden="true">
            {isExportingVideo ? 'hourglass_top' : 'videocam'}
          </span>
          <span>{isExportingVideo ? 'RECORDING CLIP...' : 'DOWNLOAD TRACKED VIDEO'}</span>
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
          <span>DOWNLOAD LOG</span>
        </button>
      </div>
    </aside>
  );
}
