import { describe, expect, it } from 'vitest';
import { clipboardImage, isTextField, shouldCatchPaste } from './pasteTarget.js';

const image = { type: 'image/png', name: 'shot.png' };
const text = { type: 'text/plain', name: 'a.txt' };
const clipboard = (...files) => ({ files });
const target = (tagName, extra = {}) => ({ tagName, ...extra });

describe('isTextField', () => {
  it('knows the elements that take typed text', () => {
    expect(isTextField(target('TEXTAREA'))).toBe(true);
    expect(isTextField(target('INPUT', { type: 'text' }))).toBe(true);
    expect(isTextField(target('INPUT', { type: 'search' }))).toBe(true);
    expect(isTextField(target('DIV', { isContentEditable: true }))).toBe(true);
  });
  it('does not count checkboxes, buttons, selects or the page itself', () => {
    expect(isTextField(target('INPUT', { type: 'checkbox' }))).toBe(false);
    expect(isTextField(target('BUTTON'))).toBe(false);
    expect(isTextField(target('SELECT'))).toBe(false);
    expect(isTextField(target('BODY'))).toBe(false);
    expect(isTextField(null)).toBe(false);
  });
});

describe('clipboardImage', () => {
  it('finds the picture among the pasted files', () => {
    expect(clipboardImage(clipboard(text, image))).toBe(image);
    expect(clipboardImage(clipboard(text))).toBeNull();
    expect(clipboardImage(undefined)).toBeNull();
  });
});

describe('shouldCatchPaste', () => {
  it('catches a picture pasted onto the page but not one pasted into a text field', () => {
    expect(shouldCatchPaste({ clipboardData: clipboard(image), target: target('BODY') })).toBe(true);
    expect(shouldCatchPaste({ clipboardData: clipboard(image), target: target('BUTTON') })).toBe(true);
    expect(shouldCatchPaste({ clipboardData: clipboard(image), target: target('TEXTAREA') })).toBe(false);
  });
  it('ignores pastes without a picture', () => {
    expect(shouldCatchPaste({ clipboardData: clipboard(text), target: target('BODY') })).toBe(false);
  });
});
