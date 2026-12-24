import type { TranslationStrings } from '../i18n/translations';

/** How the picture relates to the real world. */
export interface Orientation {
  /** Compass direction the camera faces (top of the picture), or null when unknown */
  headingDeg: number | null;
  /** The picture is flipped left-right, as front cameras and desktop webcams are */
  mirrored: boolean;
}

const COMPASS_POINTS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'] as const;
const SCREEN_POINTS = [
  'up',
  'upRight',
  'right',
  'downRight',
  'down',
  'downLeft',
  'left',
  'upLeft',
] as const;

function pointIndex(degrees: number): number {
  const normalized = ((degrees % 360) + 360) % 360;
  return Math.floor(normalized / 45 + 0.5) % 8;
}

/**
 * Names a direction measured clockwise from the top of the picture: a compass point when the
 * camera heading is known, otherwise simply where it points on screen.
 */
export function directionText(
  degrees: number,
  { headingDeg, mirrored }: Orientation,
  t: TranslationStrings
): string {
  if (headingDeg === null) {
    return t.screenDirMap[SCREEN_POINTS[pointIndex(degrees)]];
  }
  const bearing = headingDeg + (mirrored ? -degrees : degrees);
  return t.dirMap[COMPASS_POINTS[pointIndex(bearing)]];
}
