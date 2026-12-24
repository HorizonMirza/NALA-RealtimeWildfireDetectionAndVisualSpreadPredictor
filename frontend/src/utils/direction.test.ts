import { describe, expect, it } from 'vitest';
import { TRANSLATIONS } from '../i18n/translations';
import { directionText } from './direction';

const { en, id } = TRANSLATIONS;

describe('directionText', () => {
  it('describes the screen until the camera heading is known', () => {
    const unknown = { headingDeg: null, mirrored: false };
    expect(directionText(0, unknown, en)).toBe('UP');
    expect(directionText(90, unknown, en)).toBe('RIGHT');
    expect(directionText(359, unknown, en)).toBe('UP');
    expect(directionText(225, unknown, id)).toBe('KIRI BAWAH');
  });

  it('turns screen angles into compass points using the heading', () => {
    expect(directionText(90, { headingDeg: 0, mirrored: false }, en)).toBe('E');
    expect(directionText(90, { headingDeg: 180, mirrored: false }, en)).toBe('W');
    expect(directionText(45, { headingDeg: 315, mirrored: false }, en)).toBe('N');
    expect(directionText(90, { headingDeg: 0, mirrored: false }, id)).toBe('T');
  });

  it('undoes the left-right flip of mirrored cameras', () => {
    expect(directionText(90, { headingDeg: 0, mirrored: true }, en)).toBe('W');
    expect(directionText(0, { headingDeg: 90, mirrored: true }, en)).toBe('E');
    // On screen, right stays right
    expect(directionText(90, { headingDeg: null, mirrored: true }, en)).toBe('RIGHT');
  });
});
