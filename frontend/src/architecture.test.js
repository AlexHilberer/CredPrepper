import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, normalize, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const SRC = dirname(fileURLToPath(import.meta.url));
const IMPORT =
  /(?:import|export)\s[^'"]*?from\s+['"](\.[^'"]*)['"]|import\s+['"](\.[^'"]*)['"]|import\(\s*['"](\.[^'"]*)['"]\s*\)/g;
const TOP = ['app', 'shared', 'domain', 'features'];

function sourceFiles(directory) {
  return readdirSync(directory).flatMap(name => {
    const path = join(directory, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return /\.(js|jsx)$/.test(name) ? [path] : [];
  });
}

const zoneOf = path => {
  const parts = relative(SRC, path).split(sep);
  return parts[0] === 'features' ? `features/${parts[1]}` : parts[0];
};

function importsOf(file) {
  const found = [];
  for (const match of readFileSync(file, 'utf8').matchAll(IMPORT)) {
    const spec = match[1] ?? match[2] ?? match[3];
    found.push(normalize(join(dirname(file), spec)));
  }
  return found;
}

// shared < domain < features < app; a feature never imports another feature (editor and imports share question-form).
function isAllowed(from, to) {
  if (from === to) return true;
  const [kind, name] = from.split('/');
  const [targetKind, targetName] = to.split('/');
  if (!TOP.includes(targetKind) && !to.startsWith('main.jsx')) return true;
  if (kind === 'shared') return targetKind === 'shared';
  if (kind === 'domain') return targetKind === 'shared' || targetKind === 'domain';
  if (kind === 'features') {
    if (targetKind === 'shared' || targetKind === 'domain') return true;
    if (targetKind === 'features') {
      if (name === targetName) return true;
      if (targetName === 'question-form' && ['editor', 'imports'].includes(name)) return true;
      return false;
    }
    return false;
  }
  return kind === 'app';
}

describe('the frontend folders depend on each other in one direction', () => {
  const files = sourceFiles(SRC);

  it('keeps every file in app, shared, domain or features (only main.jsx and the test sit at the top)', () => {
    const stray = files
      .map(file => relative(SRC, file))
      .filter(path => !path.includes(sep) && !['main.jsx', 'architecture.test.js'].includes(path));
    expect(stray).toEqual([]);
  });

  it('lets shared depend on nothing above it, domain only on shared, and features not on each other', () => {
    const wrong = [];
    for (const file of files) {
      const from = zoneOf(file);
      if (!TOP.includes(from.split('/')[0])) continue;
      for (const target of importsOf(file)) {
        const to = zoneOf(target);
        if (!isAllowed(from, to))
          wrong.push(`${relative(SRC, file)} (${from}) imports ${relative(SRC, target)} (${to})`);
      }
    }
    expect(wrong).toEqual([]);
  });

  it('lets only main.jsx reach into the app shell', () => {
    const wrong = [];
    for (const file of files) {
      if (zoneOf(file) === 'app' || relative(SRC, file) === 'main.jsx') continue;
      for (const target of importsOf(file)) if (zoneOf(target) === 'app') wrong.push(relative(SRC, file));
    }
    expect(wrong).toEqual([]);
  });
});
