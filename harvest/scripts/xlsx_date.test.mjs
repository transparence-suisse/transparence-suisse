import { describe, it, expect } from 'vitest';
import { cellDate } from './lib/xlsx.mjs';

describe('procurement list dates', () => {
  it('reads the text form and the Excel serial form (2025 lists)', () => {
    expect(cellDate('24.06.2024')).toBe('2024-06-24');
    expect(cellDate('46006')).toBe('2025-12-15');
    expect(cellDate(44201)).toBe('2021-01-05');
    expect(cellDate('3368986.25')).toBeNull(); // an amount is not a date
    expect(cellDate('')).toBeNull();
    expect(cellDate(null)).toBeNull();
  });
});
