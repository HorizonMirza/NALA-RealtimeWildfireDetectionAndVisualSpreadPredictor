import { describe, expect, it } from 'vitest';
import { TRANSLATIONS } from '../i18n/translations';
import { directionText } from './direction';

const { en, id } = TRANSLATIONS;

describe('directionText', () => {
  it('names where an angle points on screen', () => {
    expect(directionText(0, en)).toBe('UP');
    expect(directionText(90, en)).toBe('RIGHT');
    expect(directionText(359, en)).toBe('UP');
    expect(directionText(-90, en)).toBe('LEFT');
    expect(directionText(225, id)).toBe('KIRI BAWAH');
  });
});
