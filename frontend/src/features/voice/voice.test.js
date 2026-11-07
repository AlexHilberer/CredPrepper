import { describe, expect, it } from 'vitest';
import { spokenCommand, voiceSupport } from './voice.js';

describe('spokenCommand', () => {
  it('recognises the short commands however they are punctuated', () => {
    expect(spokenCommand('Repeat.')).toBe('repeat');
    expect(spokenCommand(' Say again ')).toBe('repeat');
    expect(spokenCommand('Skip!')).toBe('skip');
    expect(spokenCommand('stop')).toBe('stop');
  });

  it('leaves answers and longer speech to the model', () => {
    expect(spokenCommand('A and C')).toBe('');
    expect(spokenCommand('please skip this one for me')).toBe('');
  });
});

describe('voiceSupport', () => {
  it('reports what the browser can do', () => {
    expect(voiceSupport({})).toEqual({ listens: false, speaks: false, keepsScreenOn: false });
    const full = {
      webkitSpeechRecognition: function () {},
      speechSynthesis: {},
      SpeechSynthesisUtterance: function () {},
      navigator: { wakeLock: {} },
    };
    expect(voiceSupport(full)).toEqual({ listens: true, speaks: true, keepsScreenOn: true });
  });
});
