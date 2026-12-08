import { useCallback, useEffect, useRef, useState } from 'react';
import { HeaderBanner } from './components/HeaderBanner';
import { ControlPanel } from './components/ControlPanel';
import { DroneViewport, type DroneViewportHandle } from './components/DroneViewport';
import { TelemetryPanel } from './components/TelemetryPanel';
import { MissionBriefingModal } from './components/MissionBriefingModal';
import { ComicToast } from './components/ComicToast';
import {
  INITIAL_DETECTIONS,
  INITIAL_LOGS,
  INITIAL_WIND,
  downloadTelemetryLogCsv,
  fetchBackendTrackedVideo,
  nalaConfig,
  subscribeTelemetryStream,
  triggerBrowserDownload,
  uploadMediaForDetection,
} from './services/nalaApi';
import type {
  DetectionBox,
  DroneCoordinates,
  FeedMode,
  RiskLevel,
  TelemetryLogEvent,
  UploadedMedia,
  WindVector,
} from './types/nala';

export function App() {
  const [briefingOpen, setBriefingOpen] = useState(true);
  const [feedMode, setFeedMode] = useState<FeedMode>('live');
  const [webcamEnabled, setWebcamEnabled] = useState(false);
  const [uploadedMedia, setUploadedMedia] = useState<UploadedMedia | null>(null);

  const [isPatrolling, setIsPatrolling] = useState(true);
  const [activeHotspots, setActiveHotspots] = useState(27);
  const [totalEvents, setTotalEvents] = useState(347);
  const [riskLevel, setRiskLevel] = useState<RiskLevel>('EXTREME');
  const [fps, setFps] = useState(30);
  const [resolution, setResolution] = useState('1080P');
  const [wind, setWind] = useState<WindVector>(INITIAL_WIND);
  const [detections, setDetections] = useState<DetectionBox[]>(INITIAL_DETECTIONS);
  const [logs, setLogs] = useState<TelemetryLogEvent[]>(INITIAL_LOGS);
  const [coordinates, setCoordinates] = useState<DroneCoordinates>({
    altitudeMeters: 120,
    lat: -6.214,
    lon: 106.8451,
  });

  const [isExportingVideo, setIsExportingVideo] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const viewportRef = useRef<DroneViewportHandle | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3800);
  }, []);

  // Subscribe to telemetry stream (Mock Simulation Mode by default, or FastAPI WebSocket)
  useEffect(() => {
    if (!isPatrolling) return;
    const handle = subscribeTelemetryStream((snapshot) => {
      setActiveHotspots(snapshot.activeHotspots);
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
  }, [isPatrolling]);

  // Revoke object URL on unmount or media replace
  useEffect(() => {
    return () => {
      if (uploadedMedia?.url) URL.revokeObjectURL(uploadedMedia.url);
    };
  }, [uploadedMedia]);

  const handleFileSelected = useCallback(
    async (file: File) => {
      const mediaType: 'image' | 'video' = file.type.startsWith('video/') ? 'video' : 'image';
      const objectUrl = URL.createObjectURL(file);
      setUploadedMedia({ file, url: objectUrl, type: mediaType, name: file.name });
      setFeedMode('offline');
      setWebcamEnabled(false);

      try {
        const result = await uploadMediaForDetection(file);
        setDetections(result.detections);
        const now = new Date().toTimeString().slice(0, 8);
        setLogs((prev) => [
          {
            id: `upload-${Date.now()}`,
            timestamp: now,
            severity: 'info',
            message: `LOADED ${file.name.toUpperCase()} (${mediaType.toUpperCase()})`,
            sector: 'OFFLINE',
          },
          ...prev,
        ]);
        showToast(result.message);
      } catch (err) {
        console.error(err);
        showToast('UPLOAD FAILED — CHECK BACKEND CONNECTION');
      }
    },
    [showToast]
  );

  const handleTogglePatrol = useCallback(() => {
    setIsPatrolling((prev) => {
      const next = !prev;
      const now = new Date().toTimeString().slice(0, 8);
      setLogs((current) => [
        {
          id: `patrol-${Date.now()}`,
          timestamp: now,
          severity: 'info',
          message: next ? 'PATROL-04 ENGAGED // LIVE SCANNING' : 'PATROL-04 PAUSED BY OPERATOR',
          sector: 'B4',
        },
        ...current,
      ]);
      showToast(next ? 'PATROL ACTIVE! TELEMETRY STREAMING' : 'PATROL PAUSED');
      return next;
    });
  }, [showToast]);

  const handleDownloadVideo = useCallback(async () => {
    setIsExportingVideo(true);
    try {
      if (!nalaConfig.useMock) {
        const blob = await fetchBackendTrackedVideo();
        triggerBrowserDownload(blob, `nala-tracked-video-${Date.now()}.mp4`);
        showToast('TRACKED VIDEO DOWNLOADED FROM FASTAPI!');
      } else if (viewportRef.current) {
        const format = await viewportRef.current.exportAnnotatedMedia();
        showToast(
          format === 'webm'
            ? 'TRACKED WEBM CLIP EXPORTED FROM CANVAS!'
            : 'ANNOTATED PNG SNAPSHOT EXPORTED!'
        );
      }
    } catch (err) {
      console.error(err);
      showToast('VIDEO EXPORT FAILED — PLEASE TRY AGAIN');
    } finally {
      setIsExportingVideo(false);
    }
  }, [showToast]);

  const handleDownloadLog = useCallback(async () => {
    try {
      await downloadTelemetryLogCsv(logs);
      showToast(`EXPORTED ${logs.length} TELEMETRY EVENTS TO CSV!`);
    } catch (err) {
      console.error(err);
      showToast('LOG EXPORT FAILED');
    }
  }, [logs, showToast]);

  const handleWebcamError = useCallback(
    (reason: string) => {
      setWebcamEnabled(false);
      showToast(reason.toUpperCase());
    },
    [showToast]
  );

  return (
    <div className="h-screen overflow-hidden flex flex-col gap-2.5 p-2.5 max-w-[1600px] mx-auto">
      {/* 1. Top Full-Width Comic Banner Header */}
      <HeaderBanner
        isPatrolling={isPatrolling}
        isMockMode={nalaConfig.useMock}
        onOpenBriefing={() => setBriefingOpen(true)}
      />

      {/* 2. Cinema Wide Fixed-Viewport Dashboard (L2 — No Page Scroll) */}
      <main className="grid grid-cols-1 lg:grid-cols-[250px_1fr_260px] gap-2.5 flex-1 min-h-0 overflow-hidden">
        <ControlPanel
          feedMode={feedMode}
          onFeedModeChange={setFeedMode}
          uploadedMedia={uploadedMedia}
          onFileSelected={handleFileSelected}
          isPatrolling={isPatrolling}
          onTogglePatrol={handleTogglePatrol}
          isExportingVideo={isExportingVideo}
          onDownloadVideo={handleDownloadVideo}
          onDownloadLog={handleDownloadLog}
          webcamEnabled={webcamEnabled}
          onToggleWebcam={() => setWebcamEnabled((prev) => !prev)}
        />

        <DroneViewport
          ref={viewportRef}
          feedMode={feedMode}
          uploadedMedia={uploadedMedia}
          webcamEnabled={webcamEnabled}
          onWebcamError={handleWebcamError}
          detections={detections}
          riskLevel={riskLevel}
          fps={fps}
          resolution={resolution}
          coordinates={coordinates}
          onCoordinatesChange={setCoordinates}
          className=""
        />

        <TelemetryPanel
          activeHotspots={activeHotspots}
          totalEvents={totalEvents}
          wind={wind}
          logs={logs}
          onExportCsv={handleDownloadLog}
        />
      </main>

      {/* 3. Initial Intro Cover Modal */}
      <MissionBriefingModal isOpen={briefingOpen} onClose={() => setBriefingOpen(false)} />

      {/* Comic Action Feedback Toast */}
      <ComicToast message={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}

export default App;
