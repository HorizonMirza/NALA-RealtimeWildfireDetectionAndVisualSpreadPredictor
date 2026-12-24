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

export type SpreadVector = Pick<WindVector, 'directionLabel' | 'degrees' | 'speedKmh'>;

export interface WindVector {
  directionLabel: 'N' | 'NE' | 'E' | 'SE' | 'S' | 'SW' | 'W' | 'NW';
  degrees: number; // 0 = N, 45 = NE, 90 = E, etc.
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

export interface DroneCoordinates {
  altitudeMeters: number;
  lat: number;
  lon: number;
}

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

export type LiveVideoSource = 'webcam-0' | 'drone-sim' | 'rtsp-stream';
