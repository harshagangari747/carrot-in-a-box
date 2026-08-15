const WORD_PATTERN = /[\p{L}\p{N}_]+(?:['’-][\p{L}\p{N}_]+)*/gu;

export function normalizeMessage(value: string): string {
  return value.trim().replace(/\s+/g, ' ');
}

export function countWords(value: string): number {
  return normalizeMessage(value).match(WORD_PATTERN)?.length ?? 0;
}

export function isMessageWithinLimits(value: string, minimum = 4, maximum = 30): boolean {
  const count = countWords(value);
  return count >= minimum && count <= maximum;
}
