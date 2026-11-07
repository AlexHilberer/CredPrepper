import { describe, expect, it } from 'vitest';
import { boxBetween, clampBox, dragBox, isWholeImage, sameBox } from './cropBox.js';

const image = { width: 200, height: 100 };

describe('clampBox', () => {
  it('keeps the box inside the image', () => {
    expect(clampBox({ x: 180, y: -5, width: 50, height: 20 }, image)).toEqual({ x: 150, y: 0, width: 50, height: 20 });
  });
  it('enforces a minimum size', () => {
    expect(clampBox({ x: 10, y: 10, width: 1, height: 1 }, image)).toMatchObject({ width: 8, height: 8 });
  });
});

describe('dragBox', () => {
  const box = { x: 50, y: 20, width: 100, height: 60 };
  it('moves without leaving the image', () => {
    expect(dragBox(box, 'move', 500, -500, image)).toEqual({ x: 100, y: 0, width: 100, height: 60 });
  });
  it('resizes from a corner', () => {
    expect(dragBox(box, 'se', 10, 10, image)).toEqual({ x: 50, y: 20, width: 110, height: 70 });
    expect(dragBox(box, 'nw', 10, 10, image)).toEqual({ x: 60, y: 30, width: 90, height: 50 });
  });
  it('stops at the opposite edge and the image border', () => {
    expect(dragBox(box, 'e', -500, 0, image).width).toBe(8);
    expect(dragBox(box, 'w', -500, 0, image)).toMatchObject({ x: 0, width: 150 });
  });
});

describe('boxBetween', () => {
  it('works in any drag direction and clips to the image', () => {
    expect(boxBetween({ x: 150, y: 90 }, { x: 250, y: -10 }, image)).toEqual({ x: 150, y: 0, width: 50, height: 90 });
  });
});

describe('isWholeImage', () => {
  it('recognises an unchanged selection', () => {
    expect(isWholeImage({ x: 0, y: 0, width: 200, height: 100 }, image)).toBe(true);
    expect(isWholeImage({ x: 0, y: 0, width: 199, height: 100 }, image)).toBe(false);
  });
});

describe('sameBox', () => {
  it('compares to whole pixels and tolerates a missing box', () => {
    expect(sameBox({ x: 1.2, y: 2, width: 3, height: 4 }, { x: 1, y: 2, width: 3.4, height: 4 })).toBe(true);
    expect(sameBox({ x: 1, y: 2, width: 3, height: 4 }, { x: 2, y: 2, width: 3, height: 4 })).toBe(false);
    expect(sameBox({ x: 1, y: 2, width: 3, height: 4 }, null)).toBe(false);
  });
});
