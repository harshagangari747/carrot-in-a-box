import { countWords, isMessageWithinLimits, normalizeMessage } from './word-count';

describe('word-count', () => {
  it('counts contractions and hyphenated words as one word', () => {
    expect(countWords("Don't trust empty-looking boxes")).toBe(4);
  });

  it('enforces the inclusive four-to-thirty word range', () => {
    expect(isMessageWithinLimits('Please keep your box')).toBeTrue();
    expect(isMessageWithinLimits('Keep your box')).toBeFalse();
    expect(isMessageWithinLimits(Array.from({ length: 31 }, (_, index) => `word${index}`).join(' '))).toBeFalse();
  });

  it('normalizes whitespace before sending', () => {
    expect(normalizeMessage('  Please   keep\n your box ')).toBe('Please keep your box');
  });
});
