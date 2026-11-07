import { describe, expect, it } from 'vitest';
import { applyFormat } from './markdownFormat.js';

describe('wrapping formats', () => {
  it('wraps the selection and keeps it selected', () => {
    expect(applyFormat('make this bold', 5, 9, 'bold')).toEqual({ text: 'make **this** bold', start: 7, end: 11 });
  });
  it('wraps nothing selected into an empty pair with the caret inside', () => {
    expect(applyFormat('ab', 1, 1, 'italic')).toEqual({ text: 'a**b', start: 2, end: 2 });
  });
  it('removes the marks when the selection is already wrapped', () => {
    expect(applyFormat('a **this** b', 4, 8, 'bold')).toEqual({ text: 'a this b', start: 2, end: 6 });
  });
  it('underlines with the html tag and strikes through with tildes', () => {
    expect(applyFormat('a b c', 2, 3, 'underline').text).toBe('a <u>b</u> c');
    expect(applyFormat('a b c', 2, 3, 'strike').text).toBe('a ~~b~~ c');
  });
  it('removes an underline again', () => {
    expect(applyFormat('a <u>b</u> c', 5, 6, 'underline')).toEqual({ text: 'a b c', start: 2, end: 3 });
  });
  it('supports inline code', () => {
    expect(applyFormat('run ls now', 4, 6, 'code').text).toBe('run `ls` now');
  });
});

describe('line formats', () => {
  it('makes every selected line a bullet', () => {
    expect(applyFormat('one\ntwo\nthree', 0, 7, 'bullet').text).toBe('- one\n- two\nthree');
  });
  it('numbers the lines in order', () => {
    expect(applyFormat('a\nb', 0, 3, 'numbered').text).toBe('1. a\n2. b');
  });
  it('makes a heading and turns it off', () => {
    expect(applyFormat('Title', 0, 0, 'heading').text).toBe('## Title');
    expect(applyFormat('## Title', 0, 0, 'heading').text).toBe('Title');
  });
  it('turns the format off again when all lines have it', () => {
    expect(applyFormat('- a\n- b', 0, 7, 'bullet').text).toBe('a\nb');
  });
  it('switches a bullet line to a numbered one', () => {
    expect(applyFormat('- a', 0, 3, 'numbered').text).toBe('1. a');
  });
  it('works on the line of a caret in the middle of text', () => {
    expect(applyFormat('x\nhello\ny', 4, 4, 'bullet').text).toBe('x\n- hello\ny');
  });
});

describe('link', () => {
  it('uses the selection as the label and selects the address', () => {
    const result = applyFormat('see docs here', 4, 8, 'link');
    expect(result.text).toBe('see [docs](https://) here');
    expect(result.text.slice(result.start, result.end)).toBe('https://');
  });
});
