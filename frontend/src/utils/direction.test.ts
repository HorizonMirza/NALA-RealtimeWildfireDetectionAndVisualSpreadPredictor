import { describe, expect, it } from 'vitest';
import { TRANSLATIONS } from '../i18n/translations';
import { directionText } from './direction';

const { en, id } = TRANSLATIONS;

describe('directionText', () => {
  it('names compass points with the top of the picture as north', () => {
    expect(directionText(0, en)).toBe('N');
    expect(directionText(90, en)).toBe('E');
    expect(directionText(359, en)).toBe('N');
    expect(directionText(-90, en)).toBe('W');
    expect(directionText(225, id)).toBe('BD');
  });
});
