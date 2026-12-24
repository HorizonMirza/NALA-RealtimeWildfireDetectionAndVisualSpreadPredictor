import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { HeaderBanner } from './components/HeaderBanner';
import { ControlPanel } from './components/ControlPanel';
import { DroneViewport, type DroneViewportHandle } from './components/DroneViewport';
import { TelemetryPanel } from './components/TelemetryPanel';
import { MissionBriefingModal } from './components/MissionBriefingModal';
import { NotFoundPage } from './components/NotFoundPage';
import { TRANSLATIONS, type Language } from './i18n/translations';
import { playUiSfx } from './utils/soundEffects';
import {
  INITIAL_DETECTIONS,
  INITIAL_LOGS,
  INITIAL_WIND,
  UNKNOWN_WIND,
  downloadTelemetryLogCsv,
  exportBackendAnnotatedVideo,
  formatNalaFilename,
  nalaConfig,
  noticeForError,
  openLiveFrameInferenceSocket,
  subscribeTelemetryStream,
  triggerBrowserDownload,
  uploadMediaForDetection,
  type LiveFrameSocketHandle,
} from './services/nalaApi';
import type {
  ConnectionStatus,
  DetectionBox,
  FeedMode,
  FlightInfo,
  NoticeKey,
  RiskLevel,
  TelemetryLogEvent,
  UploadedMedia,
  WindVector,
} from './types/nala';

function normalizePath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, '');
  return trimmed === '' ? '/' : trimmed;
}

export function App() {
  const [routePath, setRoutePath] = useState<string>(() => normalizePath(window.location.pathname));
  const [lang, setLang] = useState<Language>(() => {
    const saved = window.localStorage.getItem('nala_lang');
    return saved === 'id' ? 'id' : 'en';
  });
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    return window.localStorage.getItem('nala_theme') === 'dark';
  });
  const [musicEnabled, setMusicEnabled] = useState<boolean>(false);

  // Locked transitions: DM1 (Smooth Morph) + LG2 (Stamp Pop) + SFX1 (Comic Pop) + TR3 (Comic Curtain)
  const [langAnimClass, setLangAnimClass] = useState<string>('');
  const [showCurtainTransition, setShowCurtainTransition] = useState<boolean>(false);

  const [feedMode, setFeedMode] = useState<FeedMode>('live');
  const [uploadedMedia, setUploadedMedia] = useState<UploadedMedia | null>(null);

  // Mandatory ML settings
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.25);
  const [iouThreshold, setIouThreshold] = useState(0.45);
  const [spreadWindowFrames, setSpreadWindowFrames] = useState(30);
  const [windAlpha, setWindAlpha] = useState(0.7);

  const [isPatrolling, setIsPatrolling] = useState(false);
  const [expandingHotspots, setExpandingHotspots] = useState(nalaConfig.useMock ? 27 : 0);
  const [totalEvents, setTotalEvents] = useState(nalaConfig.useMock ? 347 : 0);
  const [riskLevel, setRiskLevel] = useState<RiskLevel>('LOW');
  const [fps, setFps] = useState(0);
  const [resolution, setResolution] = useState('1080P');
  const [wind, setWind] = useState<WindVector>(
    nalaConfig.useMock ? INITIAL_WIND : UNKNOWN_WIND
  );
  const [detections, setDetections] = useState<DetectionBox[]>(
    nalaConfig.useMock ? INITIAL_DETECTIONS : []
  );
  const [logs, setLogs] = useState<TelemetryLogEvent[]>(nalaConfig.useMock ? INITIAL_LOGS : []);
  const [flightInfo, setFlightInfo] = useState<FlightInfo>({
    headingDeg: null,
    altitudeMeters: null,
    lat: null,
    lon: null,
  });
  const [isMirrored, setIsMirrored] = useState(false);
  const [notice, setNotice] = useState<NoticeKey | null>(null);
  const [connection, setConnection] = useState<ConnectionStatus>('live');

  const [isExportingVideo, setIsExportingVideo] = useState(false);
  const [exportProgress, setExportProgress] = useState(0);
  const viewportRef = useRef<DroneViewportHandle | null>(null);
  const bgmAudioRef = useRef<HTMLAudioElement | null>(null);
  const liveSocketRef = useRef<LiveFrameSocketHandle | null>(null);

  const t = TRANSLATIONS[lang];
  const isCoverPage = routePath === '/' || routePath === '/welcome';
  const isDashboardPage = routePath === '/app';
  const isNotFoundPage = !isCoverPage && !isDashboardPage;

  const navigateTo = useCallback((path: string) => {
    const target = normalizePath(path);
    if (normalizePath(window.location.pathname) !== target) {
      window.history.pushState({}, '', target);
    }
    setRoutePath(target);
  }, []);

  // Normalize root "/" to "/welcome" in the address bar
  useEffect(() => {
    if (routePath === '/') {
      window.history.replaceState({}, '', '/welcome');
      setRoutePath('/welcome');
    }
  }, [routePath]);

  // Sync dynamic browser tab title per route
  useEffect(() => {
    if (isCoverPage) {
      document.title = 'Nala - Welcome';
    } else if (isDashboardPage) {
      document.title = 'Nala - App';
    } else {
      document.title = 'Nala - 404 Not Found';
    }
  }, [isCoverPage, isDashboardPage]);

  useEffect(() => {
    const handlePopState = () => {
      setRoutePath(normalizePath(window.location.pathname));
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const webcamEnabled = isDashboardPage && feedMode === 'live' && isPatrolling;

  const orientation = useMemo(
    () => ({ headingDeg: flightInfo.headingDeg, mirrored: feedMode === 'live' && isMirrored }),
    [flightInfo.headingDeg, feedMode, isMirrored]
  );
  const statusMessage = notice
    ? t.notices[notice]
    : connection !== 'live'
      ? t.connection[connection]
      : null;

  const filteredDetections = useMemo(
    () => detections.filter((d) => d.confidence >= confidenceThreshold),
    [detections, confidenceThreshold]
  );

  // Sync dark mode class on <html>
  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    window.localStorage.setItem('nala_theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  // Persist language
  useEffect(() => {
    window.localStorage.setItem('nala_lang', lang);
  }, [lang]);

  const isOfflineVideoActive = feedMode === 'offline' && uploadedMedia?.type === 'video';
  const shouldStreamLiveFrames = isPatrolling || isOfflineVideoActive;

  useEffect(() => {
    if (!shouldStreamLiveFrames) {
      liveSocketRef.current?.disconnect();
      liveSocketRef.current = null;
      return;
    }

    if (nalaConfig.useMock) {
      if (!isPatrolling) return;
      const handle = subscribeTelemetryStream((snapshot) => {
        setExpandingHotspots(snapshot.activeHotspots);
        setTotalEvents(snapshot.totalEvents);
        setRiskLevel(snapshot.riskLevel);
        setFps(snapshot.fps);
        setResolution(snapshot.resolution);
        setWind(snapshot.wind);
        setDetections(snapshot.detections);
        if (snapshot.newLogEvent) {
          setLogs((prev) => [snapshot.newLogEvent!, ...prev].slice(0, 100));
        }
      });
      return () => handle.disconnect();
    }

    // Live FastAPI YOLO26s + Optical Flow WebSocket (/ws/frame)
    // Powers BOTH Live Webcam Stream AND real-time synced Offline Video Playback!
    const socket = openLiveFrameInferenceSocket((snapshot) => {
      setExpandingHotspots(snapshot.activeHotspots);
      setTotalEvents(snapshot.totalEvents);
      setRiskLevel(snapshot.riskLevel);
      setFps(snapshot.fps);
      setResolution(snapshot.resolution);
      setWind(snapshot.wind);
      setDetections(snapshot.detections);
      if (snapshot.newLogEvent) {
        setLogs((prev) => [snapshot.newLogEvent!, ...prev].slice(0, 100));
      }
    }, setConnection);
    liveSocketRef.current = socket;

    return () => {
      socket.disconnect();
      setConnection('live');
      if (liveSocketRef.current === socket) liveSocketRef.current = null;
    };
  }, [shouldStreamLiveFrames, isPatrolling, uploadedMedia?.url]);

  const handleWebcamFrame = useCallback(
    (frameBase64: string) => {
      if (nalaConfig.useMock || !liveSocketRef.current) return;
      liveSocketRef.current.sendFrame(frameBase64, {
        conf: confidenceThreshold,
        iou: iouThreshold,
        windowFrames: spreadWindowFrames,
        alpha: windAlpha,
      });
    },
    [confidenceThreshold, iouThreshold, spreadWindowFrames, windAlpha]
  );

  useEffect(() => {
    return () => {
      if (uploadedMedia?.url) URL.revokeObjectURL(uploadedMedia.url);
    };
  }, [uploadedMedia]);

  // Auto re-detect uploaded static photo when Confidence or IoU slider changes (debounced 350ms)
  const lastPhotoKeyRef = useRef<string | null>(null);
  useEffect(() => {
    if (nalaConfig.useMock || feedMode !== 'offline' || uploadedMedia?.type !== 'image') {
      lastPhotoKeyRef.current = null;
      return;
    }
    const key = `${uploadedMedia.url}|${confidenceThreshold}|${iouThreshold}`;
    if (lastPhotoKeyRef.current === null) {
      // Skip initial upload (already detected in handleFileSelected)
      lastPhotoKeyRef.current = key;
      return;
    }
    if (lastPhotoKeyRef.current === key) return;

    const timer = window.setTimeout(async () => {
      lastPhotoKeyRef.current = key;
      try {
        const result = await uploadMediaForDetection(uploadedMedia.file, {
          conf: confidenceThreshold,
          iou: iouThreshold,
          windowFrames: spreadWindowFrames,
          alpha: windAlpha,
        });
        setDetections(result.detections);
        if (result.logs) setLogs(result.logs);
        if (typeof result.expandingHotspots === 'number') {
          setExpandingHotspots(result.expandingHotspots);
        }
        if (typeof result.totalEvents === 'number') {
          setTotalEvents(result.totalEvents);
        }
      } catch (err) {
        console.error(err);
        setNotice(noticeForError(err, 'uploadFailed'));
      }
    }, 350);

    return () => window.clearTimeout(timer);
  }, [
    feedMode,
    uploadedMedia,
    confidenceThreshold,
    iouThreshold,
    spreadWindowFrames,
    windAlpha,
  ]);

  // Global Comic Pop click SFX for ALL buttons & interactive triggers, except Music toggle (data-no-sfx="true")
  useEffect(() => {
    const handleGlobalClickSfx = (event: MouseEvent) => {
      const target = event.target as HTMLElement | null;
      const interactive = target?.closest('button, [role="button"], label[data-sfx="true"]');
      if (!interactive) return;
      if (
        interactive.hasAttribute('disabled') ||
        interactive.getAttribute('aria-disabled') === 'true'
      ) {
        return;
      }
      if (interactive.closest('[data-no-sfx="true"]')) return;
      playUiSfx();
    };

    document.addEventListener('click', handleGlobalClickSfx, true);
    return () => document.removeEventListener('click', handleGlobalClickSfx, true);
  }, []);

  const handleResetSettings = useCallback(() => {
    setConfidenceThreshold(0.25);
    setIouThreshold(0.45);
    setSpreadWindowFrames(30);
    setWindAlpha(0.7);
  }, []);

  // Music toggle: starts/pauses the background loop directly, without the click SFX
  const handleToggleMusic = useCallback(() => {
    const audio = bgmAudioRef.current;
    const next = !musicEnabled;
    setMusicEnabled(next);

    if (audio) {
      audio.muted = false;
      audio.volume = 0.75;
      if (next) {
        audio.play().catch((err) => {
          console.error('BGM playback error:', err);
        });
      } else {
        audio.pause();
      }
    }
  }, [musicEnabled]);

  // Dark/Light toggle: Locked DM1 (Smooth Color Morph)
  const handleToggleDarkMode = useCallback(() => {
    document.documentElement.classList.add('theme-morph-active');
    setDarkMode((prev) => !prev);
    window.setTimeout(() => {
      document.documentElement.classList.remove('theme-morph-active');
    }, 460);
  }, []);

  // Language toggle (ID / EN): Locked LG2 (Stamp Pop)
  const handleToggleLang = useCallback(() => {
    setLangAnimClass('lg-2-anim');
    window.setTimeout(() => {
      setLang((prev) => (prev === 'en' ? 'id' : 'en'));
    }, 110);
    window.setTimeout(() => setLangAnimClass(''), 360);
  }, []);

  const handleOpenBriefing = useCallback(() => {
    if (bgmAudioRef.current) {
      bgmAudioRef.current.pause();
      bgmAudioRef.current.currentTime = 0;
    }
    setMusicEnabled(false);
    setIsPatrolling(false);
    setShowCurtainTransition(true);
    window.setTimeout(() => {
      navigateTo('/welcome');
    }, 360);
    window.setTimeout(() => {
      setShowCurtainTransition(false);
    }, 860);
  }, [navigateTo]);

  const handleFileSelected = useCallback(
    async (file: File) => {
      const mediaType: 'image' | 'video' = file.type.startsWith('video/') ? 'video' : 'image';
      const objectUrl = URL.createObjectURL(file);
      setUploadedMedia({ file, url: objectUrl, type: mediaType, name: file.name });
      setFeedMode('offline');
      setDetections([]);
      setNotice(null);

      if (!nalaConfig.useMock) {
        setLogs([]);
        setExpandingHotspots(0);
        setTotalEvents(0);
        setWind(UNKNOWN_WIND);
      }

      // For uploaded video in real backend mode, stream frames live via /ws/frame
      // so bounding boxes, spread vectors, wind speed, and logs sync in real time with video playback!
      if (mediaType === 'video' && !nalaConfig.useMock) return;

      try {
        const result = await uploadMediaForDetection(file, {
          conf: confidenceThreshold,
          iou: iouThreshold,
          windowFrames: spreadWindowFrames,
          alpha: windAlpha,
        });
        setDetections(result.detections);
        if (result.logs) {
          setLogs(result.logs);
        } else {
          const now = new Date().toTimeString().slice(0, 8);
          setLogs((prev) => [
            {
              id: `upload-${Date.now()}`,
              timestamp: now,
              timestampSec: 0,
              frameId: 0,
              trackId: 1,
              className: 'Fire',
              severity: 'fire',
              message: `LOADED ${file.name.toUpperCase()} (${mediaType.toUpperCase()})`,
              sector: 'OFFLINE',
            },
            ...prev,
          ]);
        }
        if (typeof result.expandingHotspots === 'number') {
          setExpandingHotspots(result.expandingHotspots);
        }
        if (typeof result.totalEvents === 'number') {
          setTotalEvents(result.totalEvents);
        }
        if (result.wind) {
          setWind(result.wind);
        }
      } catch (err) {
        console.error(err);
        setNotice(noticeForError(err, 'uploadFailed'));
      }
    },
    [confidenceThreshold, iouThreshold, spreadWindowFrames, windAlpha]
  );

  const handleTogglePatrol = useCallback(() => {
    setNotice(null);
    setIsPatrolling((prev) => {
      const next = !prev;
      if (next) {
        setFeedMode('live');
      }
      return next;
    });
  }, []);

  const handleDownloadVideo = useCallback(async () => {
    if (feedMode === 'offline' && !uploadedMedia) {
      return;
    }

    setNotice(null);
    setIsExportingVideo(true);
    setExportProgress(5);
    try {
      // 1. Uploaded VIDEO in Live FastAPI Mode -> Render FULL duration with live progress %
      if (!nalaConfig.useMock && uploadedMedia?.type === 'video') {
        const blob = await exportBackendAnnotatedVideo(
          uploadedMedia.file,
          {
            conf: confidenceThreshold,
            iou: iouThreshold,
            windowFrames: spreadWindowFrames,
            alpha: windAlpha,
          },
          flightInfo.headingDeg,
          (pct) => setExportProgress(pct)
        );
        const filename = formatNalaFilename('mp4');
        triggerBrowserDownload(blob, filename);
      } else if (viewportRef.current) {
        // 2. Uploaded PHOTO -> Direct high-res annotated PNG (Nala - HH.MM - D Month YYYY.png)
        //    or Mock Mode Video -> Full duration WebM
        setExportProgress(45);
        await viewportRef.current.exportAnnotatedMedia();
        setExportProgress(100);
      }
    } catch (err) {
      console.error(err);
      setNotice(noticeForError(err, 'saveFailed'));
    } finally {
      window.setTimeout(() => {
        setIsExportingVideo(false);
        setExportProgress(0);
      }, 350);
    }
  }, [
    feedMode,
    uploadedMedia,
    confidenceThreshold,
    iouThreshold,
    spreadWindowFrames,
    windAlpha,
    flightInfo.headingDeg,
  ]);

  const handleDownloadLog = useCallback(async () => {
    try {
      await downloadTelemetryLogCsv(logs);
    } catch (err) {
      console.error(err);
      setNotice('logExportFailed');
    }
  }, [logs]);

  const handleWebcamError = useCallback((reason: NoticeKey) => {
    setNotice(reason);
    setIsPatrolling(false);
  }, []);

  const handleMediaError = useCallback(() => setNotice('fileUnreadable'), []);
  const handleDismissNotice = useCallback(() => setNotice(null), []);

  if (isNotFoundPage) {
    return <NotFoundPage t={t} onGoHome={() => navigateTo('/welcome')} />;
  }

  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden flex flex-col gap-2.5 p-2 sm:p-2.5 max-w-[1600px] mx-auto">
      {/* Background music (original loop, muted by default) */}
      <audio ref={bgmAudioRef} src="/assets/bgm.mp3" loop preload="auto" />

      {/* 1. Solid Red Pop-Art Top Bar */}
      <HeaderBanner
        t={t}
        lang={lang}
        onToggleLang={handleToggleLang}
        darkMode={darkMode}
        onToggleDarkMode={handleToggleDarkMode}
        musicEnabled={musicEnabled}
        onToggleMusic={handleToggleMusic}
        onOpenBriefing={handleOpenBriefing}
      />

      {/* 2. Responsive Dashboard: Mobile 1-col (Camera first) | Tablet 2-col | Desktop L2 Cinema Wide 100vh */}
      <main
        className={`grid grid-cols-1 md:grid-cols-2 lg:grid-cols-[260px_1fr_275px] gap-2.5 flex-1 lg:min-h-0 lg:overflow-hidden ${langAnimClass}`}
      >
        <ControlPanel
          t={t}
          feedMode={feedMode}
          onFeedModeChange={setFeedMode}
          uploadedMedia={uploadedMedia}
          onFileSelected={handleFileSelected}
          isPatrolling={isPatrolling}
          onTogglePatrol={handleTogglePatrol}
          isExportingVideo={isExportingVideo}
          exportProgress={exportProgress}
          onDownloadVideo={handleDownloadVideo}
          onDownloadLog={handleDownloadLog}
          confidenceThreshold={confidenceThreshold}
          onConfidenceChange={setConfidenceThreshold}
          iouThreshold={iouThreshold}
          onIouChange={setIouThreshold}
          spreadWindowFrames={spreadWindowFrames}
          onSpreadWindowChange={setSpreadWindowFrames}
          windAlpha={windAlpha}
          onWindAlphaChange={setWindAlpha}
          onResetSettings={handleResetSettings}
          flightInfo={flightInfo}
          onFlightInfoChange={setFlightInfo}
          className="order-2 lg:order-1"
        />

        <DroneViewport
          ref={viewportRef}
          feedMode={feedMode}
          uploadedMedia={uploadedMedia}
          webcamEnabled={webcamEnabled}
          onWebcamError={handleWebcamError}
          detections={
            (feedMode === 'live' && isPatrolling) ||
            (feedMode === 'offline' && uploadedMedia !== null)
              ? filteredDetections
              : []
          }
          riskLevel={riskLevel}
          fps={fps}
          resolution={resolution}
          flightInfo={flightInfo}
          orientation={orientation}
          onMirrorChange={setIsMirrored}
          onMediaError={handleMediaError}
          statusMessage={statusMessage}
          onDismissStatus={notice ? handleDismissNotice : undefined}
          spreadWindowFrames={spreadWindowFrames}
          onWebcamFrame={handleWebcamFrame}
          t={t}
          className="order-1 md:col-span-2 lg:col-span-1 lg:order-2"
        />

        <TelemetryPanel
          t={t}
          feedMode={feedMode}
          fps={fps}
          activeDetections={filteredDetections.length}
          expandingHotspots={
            feedMode === 'offline' && !uploadedMedia ? 0 : expandingHotspots
          }
          totalEvents={feedMode === 'offline' && !uploadedMedia ? 0 : totalEvents}
          wind={wind}
          orientation={orientation}
          isStreaming={feedMode === 'live' ? isPatrolling : uploadedMedia !== null}
          logs={feedMode === 'offline' && !uploadedMedia ? [] : logs}
          onExportCsv={handleDownloadLog}
          className="order-3"
        />
      </main>

      {/* 3. Cover Page (Route "/welcome") */}
      <MissionBriefingModal
        t={t}
        isOpen={isCoverPage}
        onClose={() => navigateTo('/app')}
      />

      {/* TR3: Diagonal Comic Curtain Transition (/app -> /welcome) */}
      {showCurtainTransition && (
        <div
          aria-hidden="true"
          className="tr3-curtain-active pointer-events-none fixed inset-y-0 -inset-x-32 z-[60] flex"
        >
          <div className="flex-1 bg-pop-red border-r-[6px] border-[#111111]" />
          <div className="flex-1 bg-pop-yellow border-r-[6px] border-[#111111]" />
        </div>
      )}
    </div>
  );
}

export default App;
