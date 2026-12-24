import type { TranslationStrings } from '../i18n/translations';

const COMPASS_POINTS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'] as const;

/** Compass point for an angle measured clockwise from the top of the picture, which counts as north. */
export function directionText(degrees: number, t: TranslationStrings): string {
  const normalized = ((degrees % 360) + 360) % 360;
  return t.dirMap[COMPASS_POINTS[Math.floor(normalized / 45 + 0.5) % 8]];
}
