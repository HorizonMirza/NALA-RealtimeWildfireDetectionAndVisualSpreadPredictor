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
      fps,
      resolution,
      coordinates,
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

          {/* Canvas 2D Comic Bounding Box Overlay */}
          <canvas
            ref={overlayCanvasRef}
            aria-label="Wildfire and smoke bounding box overlay"
            className="pointer-events-none absolute inset-0 w-full h-full z-10"
          />
        </div>
      </section>
    );
  }
);
