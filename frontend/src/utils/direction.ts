import type { TranslationStrings } from '../i18n/translations';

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

/** Names where an angle, measured clockwise from the top of the picture, points on screen. */
export function directionText(degrees: number, t: TranslationStrings): string {
  const normalized = ((degrees % 360) + 360) % 360;
  return t.screenDirMap[SCREEN_POINTS[Math.floor(normalized / 45 + 0.5) % 8]];
}
