import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type {
  DetectionBox,
  DroneCoordinates,
  FeedMode,
  RiskLevel,
  UploadedMedia,
  WindVector,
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
  wind: WindVector;
  spreadWindowFrames: number;
  windAlpha: number;
  className?: string;
}

function drawComicDetections(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  detections: DetectionBox[],
  wind: WindVector,
  spreadWindowFrames: number,
  windAlpha: number
) {
  // Convert compass degrees (0 = N/up, 90 = E/right) to canvas radians
  const rad = ((wind.degrees - 90) * Math.PI) / 180;
  const baseReach = Math.min(width, height) * (0.14 + (wind.speedKmh / 45) * 0.14);
  const windowFactor = 0.75 + (spreadWindowFrames / 120) * 0.5;
  const alphaFactor = 0.8 + windAlpha * 0.4;
  const arrowLen = Math.min(Math.min(width, height) * 0.34, baseReach * windowFactor * alphaFactor);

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

    // For FIRE detections, draw predicted spread cone + directional arrow first
    if (isFire) {
      const cx = x + w / 2;
      const cy = y + h / 2;
      const spreadHalfAngle = 0.34; // ~19.5 deg cone half-angle
      const tipX = cx + Math.cos(rad) * arrowLen;
      const tipY = cy + Math.sin(rad) * arrowLen;

      // 1. Predicted Fire Spread Cone
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, arrowLen * 1.08, rad - spreadHalfAngle, rad + spreadHalfAngle);
      ctx.closePath();
      ctx.fillStyle = 'rgba(217, 56, 41, 0.24)';
      ctx.fill();
      ctx.setLineDash([8, 5]);
      ctx.strokeStyle = '#FACC15';
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.restore();

      // 2. Bold Pop-Art Vector Arrow (Ink Outline + Yellow Shaft)
      ctx.save();
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(tipX, tipY);
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 9;
      ctx.stroke();

      ctx.strokeStyle = '#FACC15';
      ctx.lineWidth = 4.5;
      ctx.stroke();

      // Arrowhead
      const headLen = 18;
      const a1 = rad + Math.PI * 0.82;
      const a2 = rad - Math.PI * 0.82;
      ctx.beginPath();
      ctx.moveTo(tipX, tipY);
      ctx.lineTo(tipX + Math.cos(a1) * headLen, tipY + Math.sin(a1) * headLen);
      ctx.lineTo(tipX + Math.cos(a2) * headLen, tipY + Math.sin(a2) * headLen);
      ctx.closePath();
      ctx.fillStyle = '#D93829';
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 2.5;
      ctx.stroke();

      // Origin hotspot dot
      ctx.beginPath();
      ctx.arc(cx, cy, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = '#FACC15';
      ctx.fill();
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 2.5;
      ctx.stroke();

      // Spread Prediction Label at Arrow Tip
      const spreadTag = `SPREAD → ${wind.directionLabel} (${wind.speedKmh} KM/H)`;
      ctx.font = '700 10px "JetBrains Mono", monospace';
      const tagW = ctx.measureText(spreadTag).width + 14;
      const tagH = 20;
      const clampedX = Math.max(8, Math.min(width - tagW - 8, tipX - tagW / 2));
      const clampedY = Math.max(8, Math.min(height - tagH - 8, tipY - tagH - 10));

      ctx.fillStyle = '#111111';
      ctx.fillRect(clampedX + 2, clampedY + 2, tagW, tagH);
      ctx.fillStyle = '#FACC15';
      ctx.fillRect(clampedX, clampedY, tagW, tagH);
      ctx.strokeStyle = '#111111';
      ctx.lineWidth = 2;
      ctx.strokeRect(clampedX, clampedY, tagW, tagH);
      ctx.fillStyle = '#111111';
      ctx.textBaseline = 'middle';
      ctx.fillText(spreadTag, clampedX + 7, clampedY + tagH / 2 + 0.5);
      ctx.restore();
    }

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
      fps,
      resolution,
      coordinates,
      wind,
      spreadWindowFrames,
      windAlpha,
      className = 'md:col-span-2 lg:col-span-6',
    },
    ref
  ) {
    const containerRef = useRef<HTMLDivElement | null>(null);
    const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
    const imgRef = useRef<HTMLImageElement | null>(null);
    const videoRef = useRef<HTMLVideoElement | null>(null);
    const webcamVideoRef = useRef<HTMLVideoElement | null>(null);
    const [webcamStream, setWebcamStream] = useState<MediaStream | null>(null);
    const webcamActive = feedMode === 'live' && webcamEnabled && webcamStream !== null;

    // Manage browser Webcam stream when enabled in Live Stream mode
    useEffect(() => {
      let activeStream: MediaStream | null = null;
      let cancelled = false;

      if (feedMode === 'live' && webcamEnabled) {
        if (!navigator.mediaDevices?.getUserMedia) {
          onWebcamError('Webcam API not available.');
          setWebcamStream(null);
          return;
        }
        navigator.mediaDevices
          .getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false })
          .then((stream) => {
            if (cancelled) {
              stream.getTracks().forEach((t) => t.stop());
              return;
            }
            activeStream = stream;
            setWebcamStream(stream);
          })
          .catch(() => {
            if (!cancelled) {
              setWebcamStream(null);
              onWebcamError('Camera permission unavailable.');
            }
          });
      } else {
        setWebcamStream(null);
      }

      return () => {
        cancelled = true;
        if (activeStream) {
          activeStream.getTracks().forEach((t) => t.stop());
        }
      };
    }, [feedMode, webcamEnabled, onWebcamError]);

    // Attach MediaStream to <video> AFTER it is mounted in the DOM
    useEffect(() => {
      const videoEl = webcamVideoRef.current;
      if (!videoEl) return;
      if (webcamStream) {
        videoEl.srcObject = webcamStream;
        videoEl.play().catch(() => {});
      } else {
        videoEl.srcObject = null;
      }
    }, [webcamStream, webcamActive]);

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
        drawComicDetections(
          ctx,
          rect.width,
          rect.height,
          detections,
          wind,
          spreadWindowFrames,
          windAlpha
        );
      };

      render();
      const observer = new ResizeObserver(render);
      observer.observe(container);
      return () => observer.disconnect();
    }, [detections, wind, spreadWindowFrames, windAlpha]);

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

          drawComicDetections(ctx, width, height, detections, wind, spreadWindowFrames, windAlpha);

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

    const showingUploadedVideo = feedMode === 'offline' && uploadedMedia?.type === 'video';
    const showingUploadedImage = feedMode === 'offline' && uploadedMedia?.type === 'image';
    const imageSrc = showingUploadedImage ? uploadedMedia.url : '/assets/aerial-forest.jpg';

    return (
      <section className={`${className} comic-panel bg-bg-card p-2.5 flex flex-col gap-2 min-h-0 h-full overflow-hidden`}>
        {/* Clean Top Viewport Bar */}
        <div className="flex items-center justify-between gap-2 shrink-0">
          <span className="bg-pop-red text-on-pop-red border-[3px] border-ink-black px-2.5 py-0.5 font-body text-[11px] uppercase font-bold">
            {feedMode === 'offline' && uploadedMedia
              ? `OFFLINE // ${uploadedMedia.name.slice(0, 28).toUpperCase()}`
              : webcamActive
                ? 'LIVE STREAM // WEBCAM (0)'
                : 'LIVE STREAM // DRONE FEED'}
          </span>
          <span className="bg-bg-paper text-ink-black border-[3px] border-ink-black px-2.5 py-0.5 font-mono text-[11px] font-bold tabular-nums">
            {resolution} | {fps} FPS
          </span>
        </div>

        {/* Clean Video/Image Frame with Canvas 2D Bounding Box Overlay Only */}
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
              alt="Aerial drone surveillance view showing wildfire and smoke detections"
              className="w-full h-full object-cover block select-none"
            />
          )}

          {/* Canvas 2D Comic Bounding Box + Spread Vector Overlay */}
          <canvas
            ref={overlayCanvasRef}
            aria-label="Wildfire and smoke bounding box and spread predictor overlay"
            className="pointer-events-none absolute inset-0 w-full h-full z-10"
          />

          {/* Compact Pop-Art Fire Spread Direction Sensor Compass (Bottom-Right) */}
          {detections.some((d) => d.classType === 'fire') && (
            <div className="pointer-events-none absolute bottom-3 right-3 z-20 comic-badge bg-[#FFFFFF] text-[#111111] px-2.5 py-1.5 flex items-center gap-2">
              <svg
                width="44"
                height="44"
                viewBox="0 0 72 72"
                fill="none"
                className="shrink-0"
                aria-label={`Predicted fire spread direction ${wind.directionLabel}`}
              >
                <circle cx="36" cy="36" r="32" fill="#FAF5E8" stroke="#111111" strokeWidth="3.5" />
                <circle
                  cx="36"
                  cy="36"
                  r="23"
                  fill="#FFFFFF"
                  stroke="#111111"
                  strokeWidth="2"
                  strokeDasharray="3 3"
                />
                <text x="36" y="13" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">N</text>
                <text x="61" y="39" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">E</text>
                <text x="36" y="64" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">S</text>
                <text x="11" y="39" textAnchor="middle" fill="#111111" fontFamily="JetBrains Mono, monospace" fontSize="9" fontWeight="700">W</text>
                <g
                  style={{
                    transform: `rotate(${wind.degrees}deg)`,
                    transformOrigin: '36px 36px',
                    transition: 'transform 450ms ease-out',
                  }}
                >
                  <polygon points="36,12 42,36 30,36" fill="#D93829" stroke="#111111" strokeWidth="2.2" />
                  <polygon points="36,60 42,36 30,36" fill="#FACC15" stroke="#111111" strokeWidth="2.2" />
                </g>
                <circle cx="36" cy="36" r="4" fill="#111111" />
              </svg>
              <div className="flex flex-col leading-tight">
                <span className="font-mono text-[9px] font-bold uppercase text-[#111111]/75">
                  NEXT SPREAD
                </span>
                <span className="font-headline text-headline-md text-[#D93829] uppercase leading-none">
                  {wind.directionLabel} {wind.speedKmh} KM/H
                </span>
                <span className="font-mono text-[9px] font-bold uppercase text-[#111111]">
                  {wind.degrees}° // {wind.spreadRisk}
                </span>
              </div>
            </div>
          )}
        </div>
      </section>
    );
  }
);
