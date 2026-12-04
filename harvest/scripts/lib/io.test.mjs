import { describe, expect, it } from 'vitest';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { readJsonIfExists } from './io.mjs';

describe('readJsonIfExists', () => {
  const dir = mkdtempSync(join(tmpdir(), 'io-'));
  it('reads valid JSON', () => {
    writeFileSync(join(dir, 'a.json'), '[1,2]');
    expect(readJsonIfExists(join(dir, 'a.json'))).toEqual([1, 2]);
  });
  it('gives null only for a missing file', () => {
    expect(readJsonIfExists(join(dir, 'missing.json'))).toBeNull();
  });
  it('throws on a damaged file instead of treating it as absent', () => {
    writeFileSync(join(dir, 'b.json'), '[{"a": 1}, {"a"');
    expect(() => readJsonIfExists(join(dir, 'b.json'))).toThrow(/b\.json: not valid JSON/);
  });
  it('throws on an empty file', () => {
    writeFileSync(join(dir, 'c.json'), '');
    expect(() => readJsonIfExists(join(dir, 'c.json'))).toThrow(/not valid JSON/);
  });
  it('throws when the path is a folder', () => {
    expect(() => readJsonIfExists(dir)).toThrow();
  });
});
