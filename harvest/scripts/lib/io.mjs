import { readFileSync } from 'node:fs';

// Read a JSON input that may legitimately be absent (a source not fetched yet). Only a missing file gives
// null: a file that exists but cannot be read or parsed (a half-written or damaged input) throws, so a
// producer stops instead of publishing output with a part silently missing.
export function readJsonIfExists(path) {
  let text;
  try {
    text = readFileSync(path, 'utf8');
  } catch (e) {
    if (e.code === 'ENOENT') return null;
    throw e;
  }
  try {
    return JSON.parse(text);
  } catch (e) {
    throw new Error(`${path}: not valid JSON (${e.message})`);
  }
}
