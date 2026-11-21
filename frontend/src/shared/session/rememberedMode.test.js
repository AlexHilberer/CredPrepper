import { describe, expect, it } from 'vitest';
import { createRememberedMode } from './rememberedMode.js';

const memory = () => {
  const data = new Map();
  return {
    getItem: key => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: key => data.delete(key),
  };
};

describe('rememberedMode', () => {
  it('gives back what it was given', () => {
    const remembered = createRememberedMode(memory());
    expect(remembered.read()).toBeNull();
    remembered.write('azure');
    expect(remembered.read()).toBe('azure');
    remembered.clear();
    expect(remembered.read()).toBeNull();
  });

  it('ignores a value that is not a sign-in method', () => {
    const storage = memory();
    storage.setItem('certprepper-auth-mode', 'something else');
    expect(createRememberedMode(storage).read()).toBeNull();
    const remembered = createRememberedMode(storage);
    remembered.write('azure');
    remembered.write(undefined);
    expect(remembered.read()).toBeNull();
  });

  it('survives storage that throws', () => {
    const broken = {
      getItem: () => {
        throw new Error('blocked');
      },
      setItem: () => {
        throw new Error('blocked');
      },
      removeItem: () => {
        throw new Error('blocked');
      },
    };
    const remembered = createRememberedMode(broken);
    expect(remembered.read()).toBeNull();
    expect(() => remembered.write('azure')).not.toThrow();
    expect(() => remembered.clear()).not.toThrow();
  });
});
