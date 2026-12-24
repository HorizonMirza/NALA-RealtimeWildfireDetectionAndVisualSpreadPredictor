export type FeedMode = 'live' | 'offline';

export type DetectionClass = 'fire' | 'smoke';

export type RiskLevel = 'LOW' | 'MODERATE' | 'HIGH' | 'EXTREME';

export interface DetectionBox {
  id: string;
  label: string;
  classType: DetectionClass;
  confidence: number; // 0.0 - 1.0
  /** Normalized coordinates (0.0 - 1.0) relative to viewport */
  bbox: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
  tag?: string;
  /** Predicted spread (wind fused with fire movement); absent when it cannot be inferred */
  spread?: SpreadVector | null;
}

export type SpreadVector = Pick<WindVector, 'degrees' | 'speedKmh'>;

export interface WindVector {
  /** Clockwise from the top of the picture: 0 = up, 90 = right. See utils/direction.ts */
  degrees: number;
  speedKmh: number;
  spreadRisk: RiskLevel;
  /** false when no wind could be inferred (e.g. no smoke in view) */
  known?: boolean;
}

export interface TelemetryLogEvent {
  id: string;
  timestamp: string;
  timestampSec?: number;
  frameId?: number;
  trackId?: number;
  className?: string;
  severity: 'fire' | 'smoke' | 'info';
  message: string;
  confidence?: number;
  sector?: string;
}

/** Typed in by the operator; null means not given */
export interface FlightInfo {
  headingDeg: number | null;
  altitudeMeters: number | null;
  lat: number | null;
  lon: number | null;
}

/** Problems shown to the operator; each has a text in i18n under `notices` */
export type NoticeKey =
  | 'cameraDenied'
  | 'cameraUnavailable'
  | 'uploadFailed'
  | 'fileUnreadable'
  | 'fileTooLarge'
  | 'serverBusy'
  | 'saveFailed'
  | 'logExportFailed';

export type ConnectionStatus = 'live' | 'connecting' | 'reconnecting' | 'busy' | 'failing';

export interface TelemetrySnapshot {
  activeHotspots: number;
  totalEvents: number;
  riskLevel: RiskLevel;
  fps: number;
  resolution: string;
  wind: WindVector;
  detections: DetectionBox[];
  newLogEvent?: TelemetryLogEvent;
}

export interface UploadedMedia {
  file: File;
  url: string;
  type: 'image' | 'video';
  name: string;
}

export interface DetectionParametersSlotProps {
  confidenceThreshold?: number;
  iouThreshold?: number;
  spreadWindowFrames?: number;
  windAlpha?: number;
  onConfidenceChange?: (value: number) => void;
  onIouChange?: (value: number) => void;
  onSpreadWindowChange?: (value: number) => void;
  onWindAlphaChange?: (value: number) => void;
}
