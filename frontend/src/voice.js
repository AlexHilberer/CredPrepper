export function voiceSupport(win) {
  return {
    listens: Boolean(win.SpeechRecognition || win.webkitSpeechRecognition),
    speaks: Boolean(win.speechSynthesis && win.SpeechSynthesisUtterance),
    keepsScreenOn: Boolean(win.navigator?.wakeLock),
  };
}

const COMMANDS = {
  repeat: 'repeat',
  'say again': 'repeat',
  again: 'repeat',
  skip: 'skip',
  next: 'skip',
  stop: 'stop',
  quit: 'stop',
  'end session': 'stop',
};

/** A one-word spoken command that needs no model, or '' when the speech is an answer or something else. */
export function spokenCommand(text) {
  return (
    COMMANDS[
      text
        .toLowerCase()
        .replace(/[^a-z ]/g, '')
        .trim()
    ] ?? ''
  );
}
