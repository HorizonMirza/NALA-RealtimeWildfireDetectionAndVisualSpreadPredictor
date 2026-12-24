import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import type {
  DetectionBox,
  FlightInfo,
  FeedMode,
  NoticeKey,
  RiskLevel,
  UploadedMedia,
  SpreadVector,
} from '../types/nala';
import { formatNalaFilename, triggerBrowserDownload } from '../services/nalaApi';
import type { TranslationStrings } from '../i18n/translations';
import { directionText, type Orientation } from '../utils/direction';
import { StatusBanner } from './StatusBanner';

export interface DroneViewportHandle {
  exportAnnotatedMedia: () => Promise<'webm' | 'png'>;
}

interface DroneViewportProps {
  feedMode: FeedMode;
  uploadedMedia: UploadedMedia | null;
  webcamEnabled: boolean;
  onWebcamError: (reason: NoticeKey) => void;
  detections: DetectionBox[];
  riskLevel: RiskLevel;
  fps: number;
  resolution: string;
  flightInfo: FlightInfo;
  orientation: Orientation;
  onMirrorChange: (mirrored: boolean) => void;
  onMediaError: () => void;
  statusMessage: string | null;
  onDismissStatus?: () => void;
  spreadWindowFrames: number;
  onWebcamFrame?: (frameBase64: string) => void;
  t: TranslationStrings;
  className?: string;
}

function drawPillTag(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  bg: string,
  fg: string,
  maxWidth: number,
  withShadow = true
) {
  ctx.font = '700 10.5px "JetBrains Mono", monospace';
  const metrics = ctx.measureText(text);
  const padX = 7;
  const tagH = 20;
  const tagW = Math.min(metrics.width + padX * 2, Math.max(maxWidth, 95));

  if (withShadow) {
    ctx.fillStyle = '#111111';
    ctx.fillRect(x + 2, y + 2, tagW, tagH);
  }
  ctx.fillStyle = bg;
  ctx.fillRect(x, y, tagW, tagH);
  ctx.strokeStyle = '#111111';
  ctx.lineWidth = 2;
  ctx.strokeRect(x, y, tagW, tagH);
  ctx.fillStyle = fg;
  ctx.textBaseline = 'middle';
  ctx.fillText(text, x + padX, y + tagH / 2 + 0.5, tagW - padX * 1.5);
}

function drawSpreadVector(
  ctx: CanvasRenderingContext2D,
  startX: number,
  startY: number,
  rad: number,
  len: number,
  width: number,
  height: number,
  spread: SpreadVector,
  orientation: Orientation,
  t: TranslationStrings
) {
  const tipX = startX + Math.cos(rad) * len;
  const tipY = startY + Math.sin(rad) * len;

  ctx.save();
  // BX3 Spread Cone (clean minimal yellow cone)
  ctx.beginPath();
  ctx.moveTo(startX, startY);
  ctx.arc(startX, startY, len * 1.04, rad - 0.3, rad + 0.3);
  ctx.closePath();
  ctx.fillStyle = 'rgba(250, 204, 21, 0.16)';
  ctx.fill();
  ctx.setLineDash([7, 5]);
  ctx.strokeStyle = '#FACC15';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.setLineDash([]);

  // BX3 Vector Shaft
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(startX, startY);
  ctx.lineTo(tipX, tipY);
  ctx.strokeStyle = '#FACC15';
  ctx.lineWidth = 3;
  ctx.stroke();

  // BX3 Arrowhead
  const headLen = 13;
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
  ctx.lineWidth = 2;
  ctx.stroke();

  // Non-overlapping Spread Tag past the arrow tip
  const spreadLabel = t.spreadLabel;
  const dirLabel = directionText(spread.degrees, orientation, t);
  const spreadTag = `${spreadLabel} → ${dirLabel} (${spread.speedKmh} KM/H)`;
  ctx.font = '700 10px "JetBrains Mono", monospace';
  const tagW = ctx.measureText(spreadTag).width + 14;
  const tagH = 19;
  // Far enough along the arrow that the tag clears the arrowhead at every angle
  const clearance = 8 + (Math.abs(Math.cos(rad)) * tagW + Math.abs(Math.sin(rad)) * tagH) / 2;
  const offsetX = Math.cos(rad) * clearance;
  const offsetY = Math.sin(rad) * clearance;
  const clampedX = Math.max(8, Math.min(width - tagW - 8, tipX + offsetX - tagW / 2));
  const clampedY = Math.max(8, Math.min(height - tagH - 8, tipY + offsetY - tagH / 2));

  drawPillTag(ctx, clampedX, clampedY, spreadTag, '#FACC15', '#111111', tagW, false);
  ctx.restore();
}

interface CoverRect {
  offsetX: number;
  offsetY: number;
  drawW: number;
  drawH: number;
}

function computeCoverRect(
  containerW: number,
  containerH: number,
  mediaW: number,
  mediaH: number
): CoverRect {
  if (mediaW <= 0 || mediaH <= 0 || containerW <= 0 || containerH <= 0) {
    return { offsetX: 0, offsetY: 0, drawW: containerW, drawH: containerH };
  }
  const mediaAspect = mediaW / mediaH;
  const boxAspect = containerW / containerH;
  if (mediaAspect > boxAspect) {
    const drawH = containerH;
    const drawW = containerH * mediaAspect;
    return { offsetX: (containerW - drawW) / 2, offsetY: 0, drawW, drawH };
  }
  const drawW = containerW;
  const drawH = containerW / mediaAspect;
  return { offsetX: 0, offsetY: (containerH - drawH) / 2, drawW, drawH };
}

/** Only what the operator entered; exports never carry made-up positions. */
function flightCaption({ headingDeg, altitudeMeters, lat, lon }: FlightInfo): string {
  const parts: string[] = [];
  if (headingDeg !== null) parts.push(`HDG ${Math.round(headingDeg) % 360}°`);
  if (altitudeMeters !== null) parts.push(`ALT ${altitudeMeters}m`);
  if (lat !== null && lon !== null) parts.push(`${lat.toFixed(4)}, ${lon.toFixed(4)}`);
  return parts.length > 0 ? `NALA // ${parts.join(' | ')}` : 'NALA';
}

function drawComicDetections(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  detections: DetectionBox[],
  spreadWindowFrames: number,
  orientation: Orientation,
  t: TranslationStrings,
  coverRect?: CoverRect
) {
  const rect = coverRect ?? { offsetX: 0, offsetY: 0, drawW: width, drawH: height };
  const minDim = Math.min(width, height);
  const windowFactor = 0.75 + (spreadWindowFrames / 120) * 0.45;

  for (const det of detections) {
    const x = Math.round(rect.offsetX + det.bbox.x * rect.drawW);
    const y = Math.round(rect.offsetY + det.bbox.y * rect.drawH);
    const w = Math.round(det.bbox.width * rect.drawW);
    const h = Math.round(det.bbox.height * rect.drawH);
    const isFire = det.classType === 'fire';
    const boxColor = isFire ? '#D93829' : '#FACC15';
    const textColor = isFire ? '#FFFFFF' : '#111111';
    const pct = Math.round(det.confidence * 100);
    const classLabel = isFire ? (t.classFire) : (t.classSmoke);
    const fullLabel = `ID:${det.id} ${classLabel} [${pct}%]`;
    const labelY = Math.max(4, y - 24);

    // BX5: Soft Heatmap Zone Box
    ctx.fillStyle = isFire ? 'rgba(217, 56, 41, 0.18)' : 'rgba(250, 204, 21, 0.16)';
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#111111';
    ctx.lineWidth = 5;
    ctx.strokeRect(x, y, w, h);
    ctx.strokeStyle = boxColor;
    ctx.lineWidth = 2.5;
    ctx.strokeRect(x, y, w, h);
    drawPillTag(ctx, x, labelY, fullLabel, boxColor, textColor, w);

    // BX3: Clean Fire Spread Vector
    if (isFire && det.spread) {
      const rad = ((det.spread.degrees - 90) * Math.PI) / 180;
      const baseReach = minDim * (0.14 + (det.spread.speedKmh / 45) * 0.12);
      const arrowLen = Math.min(minDim * 0.28, baseReach * windowFactor);
      drawSpreadVector(ctx, x + w / 2, y + h / 2, rad, arrowLen, width, height, det.spread, orientation, t);
    }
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
      flightInfo,
      orientation,
      onMirrorChange,
      onMediaError,
      statusMessage,
      onDismissStatus,
      spreadWindowFrames,
      onWebcamFrame,
      t,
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
    const [facingMode, setFacingMode] = useState<'environment' | 'user'>('environment');
    const [isMirrored, setIsMirrored] = useState<boolean>(false);
    const [mediaDimsVersion, setMediaDimsVersion] = useState(0);
    const webcamActive = feedMode === 'live' && webcamEnabled && webcamStream !== null;

    useEffect(() => {
      let activeStream: MediaStream | null = null;
      let cancelled = false;

      if (feedMode === 'live' && webcamEnabled) {
        if (!navigator.mediaDevices?.getUserMedia) {
          onWebcamError('cameraUnavailable');
          setWebcamStream(null);
          return;
        }
        navigator.mediaDevices
          .getUserMedia({
            video: {
              facingMode: { ideal: facingMode },
              width: { ideal: 1280 },
              height: { ideal: 720 },
            },
            audio: false,
          })
          .then((stream) => {
            if (cancelled) {
              stream.getTracks().forEach((t) => t.stop());
              return;
            }
            activeStream = stream;
            const trackFacing = stream.getVideoTracks()[0]?.getSettings?.().facingMode;
            // Mirror front camera ('user') and desktop webcams (undefined); keep rear camera ('environment') unmirrored
            setIsMirrored(trackFacing !== 'environment');
            setWebcamStream(stream);
          })
          .catch(() => {
            if (!cancelled) {
              setWebcamStream(null);
              onWebcamError('cameraDenied');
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
    }, [feedMode, webcamEnabled, facingMode, onWebcamError]);

    useEffect(() => onMirrorChange(isMirrored), [isMirrored, onMirrorChange]);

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

    const showingUploadedVideo = feedMode === 'offline' && uploadedMedia?.type === 'video';
    const showingUploadedImage = feedMode === 'offline' && uploadedMedia?.type === 'image';
    const hasOfflineMedia = showingUploadedVideo || showingUploadedImage;

    // Capture frames from active webcam OR playing uploaded video for live FastAPI YOLO26s WebSocket inference
    useEffect(() => {
      const activeSource = webcamActive ? 'webcam' : showingUploadedVideo ? 'video' : null;
      if (!activeSource || !onWebcamFrame) return;

      const captureCanvas = document.createElement('canvas');
      const ctx = captureCanvas.getContext('2d');
      if (!ctx) return;

      const sendCurrentFrame = () => {
        const videoEl = activeSource === 'webcam' ? webcamVideoRef.current : videoRef.current;
        if (!videoEl || videoEl.readyState < 2 || videoEl.videoWidth === 0 || videoEl.videoHeight === 0) {
          return;
        }
        const targetW = 640;
        const targetH = Math.max(180, Math.round((videoEl.videoHeight / videoEl.videoWidth) * targetW));
        if (captureCanvas.width !== targetW || captureCanvas.height !== targetH) {
          captureCanvas.width = targetW;
          captureCanvas.height = targetH;
        }
        if (activeSource === 'webcam' && isMirrored) {
          ctx.save();
          ctx.translate(targetW, 0);
          ctx.scale(-1, 1);
          ctx.drawImage(videoEl, 0, 0, targetW, targetH);
          ctx.restore();
        } else {
          ctx.drawImage(videoEl, 0, 0, targetW, targetH);
        }
        const dataUrl = captureCanvas.toDataURL('image/jpeg', 0.72);
        onWebcamFrame(dataUrl);
      };

      const intervalId = window.setInterval(() => {
        const videoEl = activeSource === 'webcam' ? webcamVideoRef.current : videoRef.current;
        if (!videoEl) return;
        if (activeSource === 'video' && (videoEl.paused || videoEl.ended)) return;
        sendCurrentFrame();
      }, 120);

      const videoEl = activeSource === 'video' ? videoRef.current : null;
      if (videoEl) {
        videoEl.addEventListener('loadeddata', sendCurrentFrame);
        videoEl.addEventListener('seeked', sendCurrentFrame);
        videoEl.addEventListener('play', sendCurrentFrame);
      }

      return () => {
        window.clearInterval(intervalId);
        if (videoEl) {
          videoEl.removeEventListener('loadeddata', sendCurrentFrame);
          videoEl.removeEventListener('seeked', sendCurrentFrame);
          videoEl.removeEventListener('play', sendCurrentFrame);
        }
      };
    }, [webcamActive, isMirrored, showingUploadedVideo, uploadedMedia?.url, onWebcamFrame]);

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

        let mediaW = 0;
        let mediaH = 0;
        if (feedMode === 'live' && webcamActive && webcamVideoRef.current) {
          mediaW = webcamVideoRef.current.videoWidth;
          mediaH = webcamVideoRef.current.videoHeight;
        } else if (showingUploadedVideo && videoRef.current) {
          mediaW = videoRef.current.videoWidth;
          mediaH = videoRef.current.videoHeight;
        } else if (showingUploadedImage && imgRef.current) {
          mediaW = imgRef.current.naturalWidth;
          mediaH = imgRef.current.naturalHeight;
        }

        const coverRect = computeCoverRect(rect.width, rect.height, mediaW, mediaH);
        drawComicDetections(
          ctx,
          rect.width,
          rect.height,
          detections,
          spreadWindowFrames,
          orientation,
          t,
          coverRect
        );
      };

      render();
      const observer = new ResizeObserver(render);
      observer.observe(container);
      return () => observer.disconnect();
    }, [
      detections,
      spreadWindowFrames,
      orientation,
      t,
      feedMode,
      webcamActive,
      showingUploadedVideo,
      showingUploadedImage,
      mediaDimsVersion,
    ]);

    useImperativeHandle(ref, () => ({
      exportAnnotatedMedia: async () => {
        const isPhoto = feedMode === 'offline' && uploadedMedia?.type === 'image';
        const isVideo = feedMode === 'offline' && uploadedMedia?.type === 'video';

        let width = 960;
        let height = 540;

        if (isPhoto && imgRef.current && imgRef.current.naturalWidth > 0 && imgRef.current.naturalHeight > 0) {
          const maxW = 1920;
          const scale = Math.min(1, maxW / imgRef.current.naturalWidth);
          width = Math.max(320, Math.round(imgRef.current.naturalWidth * scale));
          height = Math.max(180, Math.round(imgRef.current.naturalHeight * scale));
        } else if (isVideo && videoRef.current && videoRef.current.videoWidth > 0 && videoRef.current.videoHeight > 0) {
          const maxW = 1280;
          const scale = Math.min(1, maxW / videoRef.current.videoWidth);
          width = Math.max(320, Math.round(videoRef.current.videoWidth * scale));
          height = Math.max(180, Math.round(videoRef.current.videoHeight * scale));
        }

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
          } else if (isVideo && videoRef.current) {
            ctx.drawImage(videoRef.current, 0, 0, width, height);
          } else if (imgRef.current && imgRef.current.complete && imgRef.current.naturalWidth > 0) {
            ctx.drawImage(imgRef.current, 0, 0, width, height);
          }

          drawComicDetections(ctx, width, height, detections, spreadWindowFrames, orientation, t);

          ctx.font = '700 11px "JetBrains Mono", monospace';
          ctx.textBaseline = 'middle';
          const caption = flightCaption(flightInfo);
          const captionW = ctx.measureText(caption).width + 16;
          ctx.fillStyle = '#FAF5E8';
          ctx.fillRect(14, height - 38, captionW, 26);
          ctx.strokeStyle = '#111111';
          ctx.lineWidth = 2.5;
          ctx.strokeRect(14, height - 38, captionW, 26);
          ctx.fillStyle = '#111111';
          ctx.fillText(caption, 22, height - 25);
        };

        drawFrame();

        // Photos ALWAYS export directly as high-res PNG with Nala timestamp filename
        if (isPhoto) {
          const blob = await new Promise<Blob | null>((resolve) =>
            exportCanvas.toBlob(resolve, 'image/png')
          );
          if (!blob) throw new Error('Photo export failed');
          triggerBrowserDownload(blob, formatNalaFilename('png'));
          return 'png';
        }

        // Video / Live fallback: record FULL duration in WebM with Nala timestamp filename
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

              let rafId = 0;
              const videoEl = isVideo ? videoRef.current : null;
              const prevLoop = videoEl?.loop ?? true;

              const cleanup = () => {
                window.cancelAnimationFrame(rafId);
                if (videoEl) {
                  videoEl.loop = prevLoop;
                  videoEl.removeEventListener('ended', handleEnded);
                }
              };

              const handleEnded = () => {
                if (recorder.state !== 'inactive') recorder.stop();
              };

              recorder.onerror = () => {
                cleanup();
                reject(new Error('MediaRecorder failed'));
              };
              recorder.onstop = () => {
                cleanup();
                const blob = new Blob(chunks, { type: mimeType });
                triggerBrowserDownload(blob, formatNalaFilename('webm'));
                resolve('webm');
              };

              const tick = () => {
                drawFrame();
                if (recorder.state === 'recording') {
                  rafId = window.requestAnimationFrame(tick);
                }
              };

              recorder.start();
              rafId = window.requestAnimationFrame(tick);

              if (videoEl) {
                videoEl.loop = false;
                videoEl.currentTime = 0;
                videoEl.addEventListener('ended', handleEnded);
                videoEl.play().catch(() => {
                  window.setTimeout(handleEnded, 3000);
                });
              } else {
                window.setTimeout(handleEnded, 3000);
              }
            });
          }
        }

        const blob = await new Promise<Blob | null>((resolve) =>
          exportCanvas.toBlob(resolve, 'image/png')
        );
        if (!blob) throw new Error('Snapshot export failed');
        triggerBrowserDownload(blob, formatNalaFilename('png'));
        return 'png';
      },
    }));

    return (
      <section className={`${className} comic-panel bg-bg-card p-2 sm:p-2.5 flex flex-col lg:min-h-0 lg:h-full overflow-hidden`}>
        <div
          ref={containerRef}
          className="relative w-full aspect-video min-h-[220px] sm:min-h-[340px] lg:aspect-auto lg:min-h-0 lg:flex-1 border-[3px] border-ink-black overflow-hidden bg-ink-black"
        >
          {/* Base Media Layer */}
          {feedMode === 'live' ? (
            webcamActive ? (
              <video
                ref={webcamVideoRef}
                autoPlay
                muted
                playsInline
                onLoadedMetadata={() => setMediaDimsVersion((v) => v + 1)}
                className={`w-full h-full object-cover block ${isMirrored ? '-scale-x-100' : ''}`}
              />
            ) : (
              /* CS4: Sunburst Action Card Standby */
              <div className="relative w-full h-full flex items-center justify-center overflow-hidden bg-[#FAF5E8]">
                <img
                  src="/assets/sunburst-bg.svg"
                  alt=""
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 w-full h-full object-cover opacity-35"
                />
                <div className="relative z-10 comic-panel bg-[#FFFFFF] text-[#111111] px-7 py-5 text-center flex flex-col items-center gap-2">
                  <span className="bg-pop-red text-on-pop-red border-2 border-[#111111] px-3 py-0.5 font-mono text-[10px] font-bold uppercase">
                    {t.liveFeedPaused}
                  </span>
                  <p className="font-headline text-headline-lg uppercase tracking-wider text-[#111111]">
                    {t.cameraReady}
                  </p>
                </div>
              </div>
            )
          ) : !hasOfflineMedia ? (
            /* UP4: Action Tilt Pop-Art Empty Upload Card */
            <div className="relative w-full h-full halftone-bg flex items-center justify-center p-6">
              <div className="relative max-w-md w-full">
                <div className="absolute inset-0 bg-pop-yellow border-[3px] border-[#111111] translate-x-2.5 translate-y-2.5 -rotate-1" />
                <div className="relative comic-panel bg-[#FFFFFF] text-[#111111] p-6 flex flex-col items-center text-center gap-2.5 -rotate-1">
                  <span className="bg-pop-red text-on-pop-red border-2 border-[#111111] px-3 py-0.5 font-mono text-[10px] font-bold uppercase">
                    {t.readyToDetect}
                  </span>
                  <p className="font-headline text-headline-lg uppercase tracking-wider leading-none">
                    {t.uploadYourMedia}
                  </p>
                  <p className="font-body text-body-md text-[#111111]/85">
                    {t.uploadMediaDesc}
                  </p>
                </div>
              </div>
            </div>
          ) : showingUploadedVideo ? (
            <video
              ref={videoRef}
              src={uploadedMedia.url}
              autoPlay
              loop
              muted
              controls
              playsInline
              onLoadedMetadata={() => setMediaDimsVersion((v) => v + 1)}
              onError={onMediaError}
              className="w-full h-full object-cover block"
            />
          ) : (
            <img
              ref={imgRef}
              src={uploadedMedia.url}
              alt="Uploaded drone image with wildfire and smoke detections"
              onLoad={() => setMediaDimsVersion((v) => v + 1)}
              onError={onMediaError}
              className="w-full h-full object-cover block select-none"
            />
          )}

          {statusMessage && (
            <StatusBanner t={t} message={statusMessage} onDismiss={onDismissStatus} />
          )}

          {/* Mobile & Tablet Front/Back Camera Switch Button (hidden on desktop lg+) */}
          {feedMode === 'live' && webcamActive && (
            <button
              id="switch-camera-btn"
              type="button"
              onClick={() => setFacingMode((prev) => (prev === 'environment' ? 'user' : 'environment'))}
              title={t.switchCameraTooltip}
              aria-label={t.switchCameraTooltip}
              className="lg:hidden absolute top-2.5 right-2.5 z-20 comic-badge comic-btn-press bg-[#FACC15] text-[#111111] px-2.5 py-1.5 flex items-center gap-1.5 font-mono text-[10px] font-bold uppercase cursor-pointer"
            >
              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                flip_camera_ios
              </span>
              <span>{t.switchCamera}</span>
            </button>
          )}

          {/* Canvas 2D BX5 Heatmap Boxes + BX3 Spread Vector Overlay */}
          <canvas
            ref={overlayCanvasRef}
            aria-label="Wildfire and smoke bounding box and spread predictor overlay"
            className="pointer-events-none absolute inset-0 w-full h-full z-10"
          />
        </div>
      </section>
    );
  }
);
