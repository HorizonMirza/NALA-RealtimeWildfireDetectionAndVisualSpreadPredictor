import type {
  ConnectionStatus,
  DetectionBox,
  NoticeKey,
  TelemetryLogEvent,
  TelemetrySnapshot,
  WindVector,
} from '../types/nala';

const USE_MOCK = (import.meta.env.VITE_USE_MOCK ?? 'true') !== 'false';
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL ?? 'ws://localhost:8000/ws/telemetry';

export const nalaConfig = {
  useMock: USE_MOCK,
  apiBaseUrl: API_BASE_URL,
  wsUrl: WS_URL,
};

/** A request the backend answered with an error status. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(`${message} (${status})`);
    this.name = 'ApiError';
  }
}

/** Picks the message that tells the operator what to do about a failed request. */
export function noticeForError(err: unknown, fallback: NoticeKey): NoticeKey {
  if (!(err instanceof ApiError)) return fallback;
  if (err.status === 413) return 'fileTooLarge';
  if (err.status === 429 || err.status === 503) return 'serverBusy';
  if (err.status === 400 || err.status === 422) return 'fileUnreadable';
  return fallback;
}

function formatTime(date: Date): string {
  return date.toTimeString().slice(0, 8);
}

export const INITIAL_DETECTIONS: DetectionBox[] = [
  {
    id: '02',
    label: 'SMOKE',
    classType: 'smoke',
    confidence: 0.81,
    bbox: { x: 0.16, y: 0.09, width: 0.41, height: 0.44 },
  },
  {
    id: '01',
    label: 'FIRE',
    classType: 'fire',
    confidence: 0.92,
    bbox: { x: 0.56, y: 0.55, width: 0.25, height: 0.31 },
    tag: 'HOTSPOT!',
    spread: { degrees: 45, speedKmh: 18 },
  },
];

export const INITIAL_LOGS: TelemetryLogEvent[] = [
  {
    id: 'init-1',
    timestamp: '14:35:14',
    timestampSec: 0.0,
    frameId: 0,
    trackId: 1,
    className: 'Fire',
    severity: 'fire',
    message: 'FIRE #01 [92%] HOTSPOT LOCK',
    confidence: 0.92,
    sector: 'B4',
  },
  {
    id: 'init-2',
    timestamp: '14:35:10',
    timestampSec: 0.03,
    frameId: 1,
    trackId: 2,
    className: 'Smoke',
    severity: 'smoke',
    message: 'SMOKE #02 [81%] PLUME DRIFT',
    confidence: 0.81,
    sector: 'B4',
  },
  {
    id: 'init-3',
    timestamp: '14:34:58',
    timestampSec: 0.07,
    frameId: 2,
    trackId: 1,
    className: 'Fire',
    severity: 'fire',
    message: 'FIRE #01 [94%] EXPANDING',
    confidence: 0.94,
    sector: 'B4',
  },
  {
    id: 'init-4',
    timestamp: '14:34:42',
    timestampSec: 0.1,
    frameId: 3,
    trackId: 2,
    className: 'Smoke',
    severity: 'smoke',
    message: 'SMOKE #02 [79%] DENSITY RISE',
    confidence: 0.79,
    sector: 'B4',
  },
  {
    id: 'init-5',
    timestamp: '14:34:30',
    timestampSec: 0.13,
    frameId: 4,
    trackId: 3,
    className: 'Fire',
    severity: 'fire',
    message: 'FIRE #03 [88%] HOTSPOT DETECT',
    confidence: 0.88,
    sector: 'B4',
  },
];

export const INITIAL_WIND: WindVector = {
  degrees: 45,
  speedKmh: 18,
  spreadRisk: 'HIGH',
};

export const UNKNOWN_WIND: WindVector = {
  degrees: 0,
  speedKmh: 0,
  spreadRisk: 'LOW',
  known: false,
};

const MOCK_LOG_TEMPLATES: Array<{
  severity: TelemetryLogEvent['severity'];
  build: (conf: number, speed: number) => string;
}> = [
  {
    severity: 'fire',
    build: (conf) => `FIRE #01 [${Math.round(conf * 100)}%] HOTSPOT INTENSIFYING`,
  },
  {
    severity: 'smoke',
    build: (conf, speed) =>
      `SMOKE #02 [${Math.round(conf * 100)}%] PLUME DRIFT ${speed}KM/H`,
  },
  {
    severity: 'fire',
    build: () => `THERMAL SPIKE +${405 + Math.floor(Math.random() * 45)}C SECTOR B4`,
  },
  {
    severity: 'info',
    build: () => `SCANNING SECTOR B4 // DRONE PATROL 04 NOMINAL`,
  },
  {
    severity: 'smoke',
    build: (conf) => `SMOKE #02 DENSITY ALERT [${Math.round(conf * 100)}%]`,
  },
];

export interface TelemetryStreamHandle {
  disconnect: () => void;
}

/**
 * Connects to either the Mock Simulation Engine (default) or the FastAPI WebSocket.
 */
export function subscribeTelemetryStream(
  onUpdate: (snapshot: TelemetrySnapshot) => void,
  onStatusChange?: (connected: boolean, mode: 'mock' | 'live') => void
): TelemetryStreamHandle {
  if (!USE_MOCK) {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => onStatusChange?.(true, 'live');
      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data) as TelemetrySnapshot;
          onUpdate(payload);
        } catch (err) {
          console.error('[NALA WS] Invalid telemetry frame:', err);
        }
      };
      ws.onerror = () => onStatusChange?.(false, 'live');
      ws.onclose = () => onStatusChange?.(false, 'live');
    } catch (err) {
      console.error('[NALA WS] Connection failed:', err);
      onStatusChange?.(false, 'live');
    }

    return {
      disconnect: () => {
        if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
          ws.close();
        }
      },
    };
  }

  // Mock Simulation Engine
  let activeHotspots = 27;
  let totalEvents = 347;
  let windDeg = 45;
  let windSpeed = 18;
  let tick = 0;

  onStatusChange?.(true, 'mock');

  const intervalId = window.setInterval(() => {
    tick += 1;

    // Gentle organic wind drift
    windDeg = (windDeg + (Math.random() * 14 - 7) + 360) % 360;
    windSpeed = Math.max(10, Math.min(34, Math.round(windSpeed + (Math.random() * 4 - 2))));
    const spreadRisk: WindVector['spreadRisk'] =
      windSpeed >= 24 ? 'EXTREME' : windSpeed >= 16 ? 'HIGH' : 'MODERATE';

    // Fluctuate hotspot count and increment event counter
    if (tick % 3 === 0) {
      activeHotspots = Math.max(18, Math.min(42, activeHotspots + (Math.random() > 0.45 ? 1 : -1)));
    }
    totalEvents += 1;

    const fireConf = Math.min(0.98, Math.max(0.84, 0.92 + (Math.random() * 0.08 - 0.04)));
    const smokeConf = Math.min(0.93, Math.max(0.72, 0.81 + (Math.random() * 0.1 - 0.05)));

    const detections: DetectionBox[] = [
      {
        id: '02',
        label: 'SMOKE',
        classType: 'smoke',
        confidence: Number(smokeConf.toFixed(2)),
        bbox: {
          x: 0.16 + (Math.random() * 0.02 - 0.01),
          y: 0.09 + (Math.random() * 0.02 - 0.01),
          width: 0.41 + (Math.random() * 0.02 - 0.01),
          height: 0.44 + (Math.random() * 0.02 - 0.01),
        },
      },
      {
        id: '01',
        label: 'FIRE',
        classType: 'fire',
        confidence: Number(fireConf.toFixed(2)),
        bbox: {
          x: 0.56 + (Math.random() * 0.015 - 0.0075),
          y: 0.55 + (Math.random() * 0.015 - 0.0075),
          width: 0.25 + (Math.random() * 0.015 - 0.0075),
          height: 0.31 + (Math.random() * 0.015 - 0.0075),
        },
        tag: 'HOTSPOT!',
        spread: { degrees: Math.round(windDeg), speedKmh: windSpeed },
      },
    ];

    const template = MOCK_LOG_TEMPLATES[tick % MOCK_LOG_TEMPLATES.length];
    const eventConf = template.severity === 'fire' ? fireConf : smokeConf;
    const isFire = template.severity === 'fire';
    const newLogEvent: TelemetryLogEvent = {
      id: `sim-${Date.now()}-${tick}`,
      timestamp: formatTime(new Date()),
      timestampSec: Number((tick * 2.5).toFixed(2)),
      frameId: tick * 30,
      trackId: isFire ? 1 : 2,
      className: template.severity === 'info' ? 'System' : isFire ? 'Fire' : 'Smoke',
      severity: template.severity,
      message: template.build(eventConf, windSpeed),
      confidence: template.severity === 'info' ? undefined : Number(eventConf.toFixed(2)),
      sector: 'B4',
    };

    onUpdate({
      activeHotspots,
      totalEvents,
      riskLevel: fireConf > 0.88 || windSpeed >= 22 ? 'EXTREME' : 'HIGH',
      fps: 29 + Math.floor(Math.random() * 3),
      resolution: '1080P',
      wind: {
        degrees: Math.round(windDeg),
        speedKmh: windSpeed,
        spreadRisk,
      },
      detections,
      newLogEvent,
    });
  }, 2500);

  return {
    disconnect: () => {
      window.clearInterval(intervalId);
    },
  };
}

export interface InferenceParams {
  conf: number;
  iou: number;
  windowFrames: number;
  alpha: number;
}

export interface LiveFrameSocketHandle {
  sendFrame: (frameBase64: string, params: InferenceParams) => boolean;
  isBusy: () => boolean;
  disconnect: () => void;
}

const FRAME_REPLY_TIMEOUT_MS = 45_000;
const MAX_RECONNECT_DELAY_MS = 15_000;
const SLOW_AFTER_MS = 3_000;

/**
 * Opens a bidirectional WebSocket to FastAPI `/ws/frame` for real-time webcam YOLO26s inference.
 * Reconnects with backoff until `disconnect()` is called, and reports how the connection is doing.
 */
export function openLiveFrameInferenceSocket(
  onUpdate: (snapshot: TelemetrySnapshot) => void,
  onStatus: (status: ConnectionStatus) => void = () => {}
): LiveFrameSocketHandle {
  const frameWsUrl = WS_URL.replace(/\/ws\/telemetry\/?$/, '/ws/frame');
  let ws: WebSocket;
  let awaitingResponse = false;
  let stopped = false;
  let failedAttempts = 0;
  let replyTimer: number | undefined;
  let reconnectTimer: number | undefined;
  let slowTimer: number | undefined;
  let refused = false;

  const watchForSlowness = () => {
    window.clearTimeout(slowTimer);
    slowTimer = window.setTimeout(() => onStatus('connecting'), SLOW_AFTER_MS);
  };

  const clearAwaiting = () => {
    awaitingResponse = false;
    window.clearTimeout(replyTimer);
    window.clearTimeout(slowTimer);
  };

  const connect = () => {
    const socket = new WebSocket(frameWsUrl);
    ws = socket;
    refused = false;
    if (failedAttempts === 0) watchForSlowness();

    socket.onopen = () => {
      if (stopped || socket !== ws) return;
      window.clearTimeout(slowTimer);
      onStatus('live');
    };

    socket.onmessage = (event) => {
      if (stopped || socket !== ws) return;
      clearAwaiting();
      try {
        const parsed = JSON.parse(event.data) as TelemetrySnapshot | { error: string; code?: string };
        if ('error' in parsed) {
          console.warn('[NALA] Frame skipped by backend:', parsed.error);
          if (parsed.code === 'busy') {
            refused = true;
            onStatus('busy');
          } else {
            onStatus('failing');
          }
          return;
        }
        failedAttempts = 0;
        onStatus('live');
        onUpdate(parsed);
      } catch (err) {
        console.error('[NALA] Invalid frame inference JSON:', err);
      }
    };

    socket.onclose = () => {
      if (socket === ws) scheduleReconnect();
    };
  };

  const scheduleReconnect = () => {
    clearAwaiting();
    if (stopped) return;
    if (!refused) onStatus('reconnecting');
    const delay = Math.min(MAX_RECONNECT_DELAY_MS, 1000 * 2 ** failedAttempts);
    failedAttempts += 1;
    window.clearTimeout(reconnectTimer);
    reconnectTimer = window.setTimeout(connect, delay);
  };

  connect();

  return {
    sendFrame: (frameBase64: string, params: InferenceParams) => {
      if (stopped || ws.readyState !== WebSocket.OPEN || awaitingResponse) return false;
      awaitingResponse = true;
      watchForSlowness();
      const socket = ws;
      replyTimer = window.setTimeout(() => socket.close(), FRAME_REPLY_TIMEOUT_MS);
      ws.send(
        JSON.stringify({
          frame: frameBase64,
          conf: params.conf,
          iou: params.iou,
          windowFrames: params.windowFrames,
          alpha: params.alpha,
        })
      );
      return true;
    },
    isBusy: () => awaitingResponse,
    disconnect: () => {
      stopped = true;
      clearAwaiting();
      window.clearTimeout(reconnectTimer);
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
    },
  };
}

/**
 * Uploads drone video or image to FastAPI for YOLO26s + Optical Flow inference (or returns mock detections).
 */
export async function uploadMediaForDetection(
  file: File,
  params?: InferenceParams
): Promise<{
  detections: DetectionBox[];
  logs?: TelemetryLogEvent[];
  expandingHotspots?: number;
  totalEvents?: number;
  wind?: WindVector;
  hasTrackedVideo?: boolean;
  resultId?: string;
  message: string;
}> {
  if (USE_MOCK) {
    await new Promise((resolve) => setTimeout(resolve, 350));
    return {
      detections: INITIAL_DETECTIONS,
      message: `MOCK INFERENCE READY FOR ${file.name.toUpperCase()}`,
    };
  }

  const formData = new FormData();
  formData.append('file', file);
  if (params) {
    formData.append('conf', String(params.conf));
    formData.append('iou', String(params.iou));
    formData.append('window_frames', String(params.windowFrames));
    formData.append('alpha', String(params.alpha));
  }

  const response = await fetch(`${API_BASE_URL}/api/detect/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new ApiError('Upload inference failed', response.status);
  }

  return response.json();
}

const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

export function formatNalaFilename(ext: string): string {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  const day = now.getDate();
  const month = MONTH_NAMES[now.getMonth()];
  const year = now.getFullYear();
  return `Nala - ${hh}.${mm} - ${day} ${month} ${year}.${ext}`;
}

function escapeHtml(val: string): string {
  return val
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/**
 * Exports Telemetry Event Log as a formatted Pop-Art Excel table (.xls, EX2 style)
 * that opens cleanly in Microsoft Excel, LibreOffice Calc, and Google Sheets.
 */
export async function downloadTelemetryLogCsv(logs: TelemetryLogEvent[]): Promise<void> {
  const filename = formatNalaFilename('xls');
  const exportedAt = new Date().toLocaleString();
  const fireCount = logs.filter((l) => l.severity === 'fire').length;
  const smokeCount = logs.filter((l) => l.severity === 'smoke').length;

  const rowsHtml = logs
    .map((log, idx) => {
      const rowBg = idx % 2 === 1 ? '#FAF5E8' : '#FFFFFF';
      const isFire = log.severity === 'fire';
      const isSmoke = log.severity === 'smoke';
      const clsBg = isFire ? '#D93829' : isSmoke ? '#FACC15' : '#E2E8F0';
      const clsFg = isFire ? '#FFFFFF' : '#111111';
      const clsName = (log.className ?? log.severity).toUpperCase();
      const confStr = log.confidence !== undefined ? `${Math.round(log.confidence * 100)}%` : '-';

      return `
        <tr>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;">${idx + 1}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;">${escapeHtml(log.timestamp)}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;mso-number-format:'0.00';">${(log.timestampSec ?? idx * 0.5).toFixed(2)}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;">${log.frameId ?? idx}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;">#${String(log.trackId ?? 0).padStart(2, '0')}</td>
          <td style="border:1px solid #111111;padding:6px 8px;text-align:center;font-weight:bold;background-color:${clsBg};color:${clsFg};">${escapeHtml(clsName)}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 8px;text-align:center;font-weight:bold;">${confStr}</td>
          <td style="background-color:${rowBg};border:1px solid #111111;padding:6px 10px;text-align:left;">${escapeHtml(log.message)}</td>
        </tr>`;
    })
    .join('');

  const excelHtml = `
    <html xmlns:o="urn:schemas-microsoft-com:office:office"
          xmlns:x="urn:schemas-microsoft-com:office:excel"
          xmlns="http://www.w3.org/TR/REC-html40">
      <head>
        <meta charset="UTF-8" />
        <style>
          body { font-family: Consolas, "Courier New", Arial, sans-serif; color: #111111; }
          table { border-collapse: collapse; }
        </style>
      </head>
      <body>
        <table>
          <col width="55" />
          <col width="120" />
          <col width="100" />
          <col width="95" />
          <col width="110" />
          <col width="115" />
          <col width="100" />
          <col width="380" />
          <tr>
            <td colspan="8" style="background-color:#D93829;color:#FACC15;border:2px solid #111111;padding:10px 12px;font-size:15pt;font-weight:bold;letter-spacing:1px;">
              NALA // WILDFIRE DETECTION LOG TABLE
            </td>
          </tr>
          <tr>
            <td colspan="8" style="background-color:#FAF5E8;color:#111111;border:1px solid #111111;padding:6px 10px;font-size:9.5pt;font-weight:bold;">
              Exported: ${escapeHtml(exportedAt)} &nbsp;|&nbsp; Total Events: ${logs.length} &nbsp;|&nbsp; Fire: ${fireCount} &nbsp;|&nbsp; Smoke: ${smokeCount}
            </td>
          </tr>
          <tr>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">NO</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">TIME</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">SEC</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">FRAME</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">TRACK ID</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">CLASS</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 8px;text-align:center;">CONF</th>
            <th style="background-color:#FACC15;color:#111111;font-weight:bold;font-size:10pt;border:2px solid #111111;padding:7px 10px;text-align:left;">MESSAGE</th>
          </tr>
          ${
            rowsHtml ||
            `<tr><td colspan="8" style="background-color:#FFFFFF;border:1px solid #111111;padding:10px;text-align:center;color:#64748B;">No detection events recorded.</td></tr>`
          }
        </table>
      </body>
    </html>
  `;

  const blob = new Blob(['\ufeff' + excelHtml], {
    type: 'application/vnd.ms-excel;charset=utf-8;',
  });
  triggerBrowserDownload(blob, filename);
}

/**
 * Sends the uploaded video + current 4 slider parameters to FastAPI
 * to render the ENTIRE duration with YOLO26s + Farneback Optical Flow analysis,
 * reporting live server-side render progress (0-100%).
 */
export async function exportBackendAnnotatedVideo(
  file: File,
  params: InferenceParams,
  headingDeg: number | null,
  onProgress?: (pct: number) => void
): Promise<Blob> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('conf', String(params.conf));
  formData.append('iou', String(params.iou));
  formData.append('window_frames', String(params.windowFrames));
  formData.append('alpha', String(params.alpha));
  if (headingDeg !== null) formData.append('heading', String(headingDeg));

  onProgress?.(3);
  const startRes = await fetch(`${API_BASE_URL}/api/export/annotated-video/start`, {
    method: 'POST',
    body: formData,
  });

  if (!startRes.ok) {
    if (startRes.status !== 404) {
      throw new ApiError('Export could not start', startRes.status);
    }
    // Fallback to direct synchronous endpoint if older backend is running
    const fallbackRes = await fetch(`${API_BASE_URL}/api/export/annotated-video`, {
      method: 'POST',
      body: formData,
    });
    if (!fallbackRes.ok) {
      throw new ApiError('Full video export failed', fallbackRes.status);
    }
    onProgress?.(100);
    return fallbackRes.blob();
  }

  const { jobId } = (await startRes.json()) as { jobId: string };

  while (true) {
    await new Promise((r) => window.setTimeout(r, 450));
    const statusRes = await fetch(`${API_BASE_URL}/api/export/annotated-video/status/${jobId}`);
    if (!statusRes.ok) {
      throw new ApiError('Export status check failed', statusRes.status);
    }
    const data = (await statusRes.json()) as {
      status: 'processing' | 'done' | 'error';
      progress: number;
      error?: string | null;
    };
    onProgress?.(Math.max(1, Math.min(99, data.progress ?? 1)));

    if (data.status === 'error') {
      throw new Error(data.error || 'Backend video rendering failed');
    }
    if (data.status === 'done') {
      onProgress?.(100);
      const dlRes = await fetch(`${API_BASE_URL}/api/export/annotated-video/download/${jobId}`);
      if (!dlRes.ok) {
        throw new ApiError('Export download failed', dlRes.status);
      }
      return dlRes.blob();
    }
  }
}

export function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
