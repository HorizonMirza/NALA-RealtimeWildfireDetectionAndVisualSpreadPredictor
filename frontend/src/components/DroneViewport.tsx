import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type {
  DetectionBox,
  DroneCoordinates,
  FeedMode,
  RiskLevel,
  UploadedMedia,
} from '../types/nala';
import { triggerBrowserDownload } from '../services/nalaApi';

export interface DroneViewportHandle {
  exportAnnotatedMedia: () => Promise<'webm' | 'png'>;
}

interface DroneViewportProps {
  feedMode: FeedMode;
  uploadedMedia: UploadedMedia | null;
  webcamEnabled: boolean;
  onWebcamError: (reason: string) => void;
  detections: DetectionBox[];
  riskLevel: RiskLevel;
  fps: number;
  resolution: string;
  coordinates: DroneCoordinates;
  onCoordinatesChange: (next: DroneCoordinates) => void;
  className?: string;
}

function drawComicDetections(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  detections: DetectionBox[]
) {
  for (const det of detections) {
    const x = Math.round(det.bbox.x * width);
    const y = Math.round(det.bbox.y * height);
    const w = Math.round(det.bbox.width * width);
    const h = Math.round(det.bbox.height * height);

    const isFire = det.classType === 'fire';
    const boxColor = isFire ? '#D93829' : '#FACC15';
    const textColor = isFire ? '#FFFFFF' : '#111111';
    const pct = Math.round(det.confidence * 100);
    const labelText = det.tag
      ? `ID: ${det.id} ${det.label} [${pct}%] // ${det.tag}`
      : `ID: ${det.id} ${det.label} [${pct}%]`;

    // Outer ink border
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 7;
    ctx.strokeRect(x, y, w, h);

    // Colored comic frame
    ctx.strokeStyle = boxColor;
    ctx.lineWidth = 3.5;
    ctx.strokeRect(x, y, w, h);

    // Label banner at top-left of box
    ctx.font = '700 11px "JetBrains Mono", monospace';
    const metrics = ctx.measureText(labelText);
    const padX = 8;
    const tagH = 22;
    const tagW = Math.min(metrics.width + padX * 2, Math.max(w, 120));

    // Hard offset shadow for label
    ctx.fillStyle = '#111111';
    ctx.fillRect(x + 2, y + 2, tagW, tagH);

    // Label background
    ctx.fillStyle = boxColor;
    ctx.fillRect(x, y, tagW, tagH);

    // Label ink border
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 2.5;
    ctx.strokeRect(x, y, tagW, tagH);

    // Label text
    ctx.fillStyle = textColor;
    ctx.textBaseline = 'middle';
    ctx.fillText(labelText, x + padX, y + tagH / 2 + 0.5, tagW - padX * 1.5);
  }
}

export const DroneViewport = forwardRef<DroneViewportHandle, DroneViewportProps>(
  function DroneViewport(
    {
      feedMode,
      uploadedMedia,
      webcamEnabled,
      onWebcamError,
      detections,
      riskLevel,
      fps,
      resolution,
      coordinates,
      onCoordinatesChange,
      className = 'md:col-span-2 lg:col-span-6',
    },
    ref
  ) {
    const containerRef = useRef<HTMLDivElement | null>(null);
    const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
    const imgRef = useRef<HTMLImageElement | null>(null);
    const videoRef = useRef<HTMLVideoElement | null>(null);
    const webcamVideoRef = useRef<HTMLVideoElement | null>(null);
    const [webcamActive, setWebcamActive] = useState(false);

    // Inline editable telemetry state
    const [editingAlt, setEditingAlt] = useState(false);
    const [altDraft, setAltDraft] = useState(String(coordinates.altitudeMeters));
    const [editingCoords, setEditingCoords] = useState(false);
    const [coordsDraft, setCoordsDraft] = useState(
      `${coordinates.lat.toFixed(4)}, ${coordinates.lon.toFixed(4)}`
    );

    useEffect(() => {
      if (!editingAlt) setAltDraft(String(coordinates.altitudeMeters));
    }, [coordinates.altitudeMeters, editingAlt]);

    useEffect(() => {
      if (!editingCoords) {
        setCoordsDraft(`${coordinates.lat.toFixed(4)}, ${coordinates.lon.toFixed(4)}`);
      }
    }, [coordinates.lat, coordinates.lon, editingCoords]);

    // Manage browser Webcam stream when enabled in Live Stream mode
    useEffect(() => {
      let activeStream: MediaStream | null = null;
      let cancelled = false;

      if (feedMode === 'live' && webcamEnabled) {
        if (!navigator.mediaDevices?.getUserMedia) {
          onWebcamError('Webcam API not available — falling back to simulated drone feed.');
          setWebcamActive(false);
          return;
        }
        navigator.mediaDevices
          .getUserMedia({ video: { width: 1280, height: 720 }, audio: false })
          .then((stream) => {
            if (cancelled) {
              stream.getTracks().forEach((t) => t.stop());
              return;
            }
            activeStream = stream;
            if (webcamVideoRef.current) {
              webcamVideoRef.current.srcObject = stream;
              webcamVideoRef.current.play().catch(() => {});
            }
            setWebcamActive(true);
          })
          .catch(() => {
            if (!cancelled) {
              setWebcamActive(false);
              onWebcamError('Camera permission unavailable — using simulated drone feed.');
            }
          });
      } else {
        setWebcamActive(false);
      }

      return () => {
        cancelled = true;
        if (activeStream) {
          activeStream.getTracks().forEach((t) => t.stop());
        }
      };
    }, [feedMode, webcamEnabled, onWebcamError]);

    // Sync Canvas 2D overlay with container dimensions & redraw detections
    useEffect(() => {
      const container = containerRef.current;
      const canvas = overlayCanvasRef.current;
      if (!container || !canvas) return;

      const render = () => {
        const rect = container.getBoundingClientRect();
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.max(1, Math.floor(rect.width * dpr));
        canvas.height = Math.max(1, Math.floor(rect.height * dpr));
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, rect.width, rect.height);
        drawComicDetections(ctx, rect.width, rect.height, detections);
      };

      render();
      const observer = new ResizeObserver(render);
      observer.observe(container);
      return () => observer.disconnect();
    }, [detections]);

    // Export annotated WebM clip (or PNG fallback) directly from composite canvas
    useImperativeHandle(ref, () => ({
      exportAnnotatedMedia: async () => {
        const width = 960;
        const height = 540;
        const exportCanvas = document.createElement('canvas');
        exportCanvas.width = width;
        exportCanvas.height = height;
        const ctx = exportCanvas.getContext('2d');
        if (!ctx) throw new Error('Canvas 2D context unavailable');

        const drawFrame = () => {
          ctx.fillStyle = '#111111';
          ctx.fillRect(0, 0, width, height);

          if (feedMode === 'live' && webcamActive && webcamVideoRef.current) {
            ctx.drawImage(webcamVideoRef.current, 0, 0, width, height);
          } else if (feedMode === 'offline' && uploadedMedia?.type === 'video' && videoRef.current) {
            ctx.drawImage(videoRef.current, 0, 0, width, height);
          } else if (imgRef.current && imgRef.current.complete && imgRef.current.naturalWidth > 0) {
            ctx.drawImage(imgRef.current, 0, 0, width, height);
          }

          drawComicDetections(ctx, width, height, detections);

          // Watermark telemetry stamp
          ctx.fillStyle = '#FAF5E8';
          ctx.fillRect(14, height - 38, 330, 26);
          ctx.strokeStyle = '#111111';
          ctx.lineWidth = 2.5;
          ctx.strokeRect(14, height - 38, 330, 26);
          ctx.fillStyle = '#111111';
          ctx.font = '700 11px "JetBrains Mono", monospace';
          ctx.textBaseline = 'middle';
          ctx.fillText(
            `NALA // ALT ${coordinates.altitudeMeters}m | ${coordinates.lat.toFixed(4)}, ${coordinates.lon.toFixed(4)}`,
            22,
            height - 25
          );
        };

        drawFrame();

        // Try MediaRecorder WebM capture (2.5s annotated clip)
        if (typeof MediaRecorder !== 'undefined' && typeof exportCanvas.captureStream === 'function') {
          const mimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9')
            ? 'video/webm;codecs=vp9'
            : MediaRecorder.isTypeSupported('video/webm')
              ? 'video/webm'
              : '';

          if (mimeType) {
            return new Promise<'webm'>((resolve, reject) => {
              const stream = exportCanvas.captureStream(24);
              const recorder = new MediaRecorder(stream, { mimeType });
              const chunks: BlobPart[] = [];

              recorder.ondataavailable = (e) => {
                if (e.data.size > 0) chunks.push(e.data);
              };
              recorder.onerror = () => reject(new Error('MediaRecorder failed'));
              recorder.onstop = () => {
                const blob = new Blob(chunks, { type: mimeType });
                triggerBrowserDownload(blob, `nala-tracked-patrol-${Date.now()}.webm`);
                resolve('webm');
              };

              let frameTimer = 0;
              const pump = () => {
                drawFrame();
                frameTimer = window.requestAnimationFrame(pump);
              };
              pump();

              recorder.start();
              window.setTimeout(() => {
                window.cancelAnimationFrame(frameTimer);
                if (recorder.state !== 'inactive') recorder.stop();
              }, 2200);
            });
          }
        }

        // Fallback: Annotated PNG snapshot
        const blob = await new Promise<Blob | null>((resolve) =>
          exportCanvas.toBlob(resolve, 'image/png')
        );
        if (!blob) throw new Error('Snapshot export failed');
        triggerBrowserDownload(blob, `nala-tracked-frame-${Date.now()}.png`);
        return 'png';
      },
    }));

    const hasSmoke = detections.some((d) => d.classType === 'smoke');
    const showingUploadedVideo = feedMode === 'offline' && uploadedMedia?.type === 'video';
    const imageSrc =
      feedMode === 'offline' && uploadedMedia?.type === 'image'
        ? uploadedMedia.url
        : '/assets/aerial-forest.jpg';

    const commitAltitude = () => {
      const parsed = parseInt(altDraft.replace(/[^0-9-]/g, ''), 10);
      if (!Number.isNaN(parsed) && parsed >= 0 && parsed <= 5000) {
        onCoordinatesChange({ ...coordinates, altitudeMeters: parsed });
      }
      setEditingAlt(false);
    };

    const commitCoordinates = () => {
      const parts = coordsDraft.split(/[,\s|]+/).filter(Boolean);
      if (parts.length >= 2) {
        const lat = parseFloat(parts[0]);
        const lon = parseFloat(parts[1]);
        if (!Number.isNaN(lat) && !Number.isNaN(lon)) {
          onCoordinatesChange({ ...coordinates, lat, lon });
        }
      }
      setEditingCoords(false);
    };

    return (
      <section className={`${className} comic-panel bg-bg-card p-2.5 flex flex-col gap-2 min-h-0 h-full overflow-hidden`}>
        {/* Top Viewport Bar */}
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <span className="bg-pop-red text-on-pop-red border-[3px] border-ink-black px-gutter-sm py-gutter-xs font-body text-label-sm uppercase font-bold">
              {feedMode === 'offline' && uploadedMedia
                ? `OFFLINE // ${uploadedMedia.name.slice(0, 22).toUpperCase()}`
                : webcamActive
                  ? 'CAM-04 // LIVE WEBCAM'
                  : 'CAM-04 // THERMAL OPTICAL'}
            </span>
          </div>
          <span className="bg-bg-paper text-ink-black border-[3px] border-ink-black px-gutter-sm py-gutter-xs font-mono text-mono-sm tabular-nums">
            FPS: {fps} | {resolution}
          </span>
        </div>

        {/* Aerial Drone Footage Frame with Comic Tactical Overlays */}
        <div
          ref={containerRef}
          className="relative w-full min-h-0 flex-1 border-[3px] border-ink-black overflow-hidden bg-ink-black"
        >
          {/* Base Media Layer */}
          {feedMode === 'live' && webcamActive ? (
            <video
              ref={webcamVideoRef}
              autoPlay
              muted
              playsInline
              className="w-full h-full object-cover block"
            />
          ) : showingUploadedVideo ? (
            <video
              ref={videoRef}
              src={uploadedMedia.url}
              autoPlay
              loop
              muted
              controls
              playsInline
              className="w-full h-full object-cover block"
            />
          ) : (
            <img
              ref={imgRef}
              src={imageSrc}
              alt="Aerial drone surveillance view of forest canopy showing wildfire hotspot and rising smoke plume"
              className="w-full h-full object-cover block select-none"
            />
          )}

          {/* Canvas 2D Comic Bounding Box Overlay */}
          <canvas
            ref={overlayCanvasRef}
            aria-label="Wildfire and smoke bounding box overlay"
            className="pointer-events-none absolute inset-0 w-full h-full z-10"
          />

          {/* Tactical Corner Brackets */}
          <div className="pointer-events-none absolute inset-3 z-10">
            <div className="absolute top-0 left-0 w-7 h-7 border-t-4 border-l-4 border-pop-yellow" />
            <div className="absolute top-0 right-0 w-7 h-7 border-t-4 border-r-4 border-pop-yellow" />
            <div className="absolute bottom-0 left-0 w-7 h-7 border-b-4 border-l-4 border-pop-yellow" />
            <div className="absolute bottom-0 right-0 w-7 h-7 border-b-4 border-r-4 border-pop-yellow" />
          </div>

          {/* Center Crosshair HUD */}
          <div
            className="pointer-events-none absolute inset-0 flex items-center justify-center z-10"
            aria-hidden="true"
          >
            <svg width="68" height="68" viewBox="0 0 68 68" fill="none">
              <circle
                cx="34"
                cy="34"
                r="20"
                stroke="#FACC15"
                strokeWidth="2.5"
                strokeDasharray="6 4"
              />
              <line x1="34" y1="4" x2="34" y2="18" stroke="#FACC15" strokeWidth="2.5" />
              <line x1="34" y1="50" x2="34" y2="64" stroke="#FACC15" strokeWidth="2.5" />
              <line x1="4" y1="34" x2="18" y2="34" stroke="#FACC15" strokeWidth="2.5" />
              <line x1="50" y1="34" x2="64" y2="34" stroke="#FACC15" strokeWidth="2.5" />
              <circle cx="34" cy="34" r="3" fill="#D93829" stroke="#111111" strokeWidth="1.5" />
            </svg>
          </div>

          {/* Dynamic Comic Speech Bubble: SMOKE DETECTED! (Top-Left) */}
          {hasSmoke && (
            <div className="speech-bubble absolute top-4 left-4 bg-bg-card text-ink-black px-gutter-md py-gutter-xs z-20">
              <span className="font-headline text-headline-md uppercase tracking-wide">
                SMOKE DETECTED!
              </span>
            </div>
          )}

          {/* Inline-Editable HUD Telemetry Tag: ALTITUDE (Top-Right) */}
          <div className="absolute top-4 right-4 bg-bg-paper text-ink-black border-[3px] border-ink-black comic-badge px-gutter-sm py-gutter-xs z-20">
            {editingAlt ? (
              <div className="flex items-center gap-1 font-mono text-mono-sm uppercase">
                <span>ALTITUDE:</span>
                <input
                  type="text"
                  autoFocus
                  value={altDraft}
                  onChange={(e) => setAltDraft(e.target.value)}
                  onBlur={commitAltitude}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') commitAltitude();
                    if (e.key === 'Escape') setEditingAlt(false);
                  }}
                  aria-label="Edit altitude in meters"
                  className="w-14 bg-bg-card border-2 border-ink-black px-1 font-mono text-mono-sm outline-none"
                />
                <span>m</span>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setEditingAlt(true)}
                title="Click to edit altitude"
                className="font-mono text-mono-sm uppercase cursor-text flex items-center gap-1"
              >
                <span>ALTITUDE: {coordinates.altitudeMeters}m</span>
                <span className="material-symbols-outlined text-[13px] opacity-60" aria-hidden="true">
                  edit
                </span>
              </button>
            )}
          </div>

          {/* Inline-Editable HUD Telemetry Tag: LAT / LON (Bottom-Left) */}
          <div className="absolute bottom-16 left-3 md:bottom-4 md:left-4 bg-bg-paper text-ink-black border-[3px] border-ink-black comic-badge px-gutter-sm py-gutter-xs z-20">
            {editingCoords ? (
              <input
                type="text"
                autoFocus
                value={coordsDraft}
                onChange={(e) => setCoordsDraft(e.target.value)}
                onBlur={commitCoordinates}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') commitCoordinates();
                  if (e.key === 'Escape') setEditingCoords(false);
                }}
                aria-label="Edit GPS latitude and longitude"
                className="w-48 bg-bg-card border-2 border-ink-black px-1 font-mono text-mono-sm outline-none tabular-nums"
              />
            ) : (
              <button
                type="button"
                onClick={() => setEditingCoords(true)}
                title="Click to edit coordinates (lat, lon)"
                className="font-mono text-mono-sm uppercase tabular-nums cursor-text flex items-center gap-1"
              >
                <span>
                  LAT: {coordinates.lat.toFixed(4)} | LON: {coordinates.lon.toFixed(4)}
                </span>
                <span className="material-symbols-outlined text-[13px] opacity-60" aria-hidden="true">
                  edit
                </span>
              </button>
            )}
          </div>

          {/* Dynamic Jagged Red Starburst Badge: ALERT! EXTREME RISK! (Bottom-Right) */}
          <div className="absolute bottom-3 right-3 z-20 flex items-center justify-center">
            <div
              className={`relative border-[3px] border-ink-black comic-badge px-gutter-md py-gutter-sm -rotate-2 ${
                riskLevel === 'EXTREME'
                  ? 'bg-pop-red text-on-pop-red'
                  : 'bg-pop-yellow text-on-pop-yellow'
              }`}
            >
              <span
                className={`font-headline text-headline-md uppercase tracking-wider ${
                  riskLevel === 'EXTREME' ? 'comic-text-outline' : ''
                }`}
              >
                ALERT! {riskLevel} RISK!
              </span>
            </div>
          </div>
        </div>
      </section>
    );
  }
);
