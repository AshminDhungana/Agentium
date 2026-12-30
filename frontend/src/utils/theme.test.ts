import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isDarkMode, setDarkMode, toggleTheme } from './theme';

type DocumentWithViewTransition = Document & {
  startViewTransition?: (updateCallback: () => void) => { finished?: Promise<void> };
};

describe('theme utils', () => {
  const originalStartViewTransition = (document as DocumentWithViewTransition).startViewTransition;
  const originalMatchMedia = window.matchMedia;

  let rafCallbacks: FrameRequestCallback[];

  beforeEach(() => {
    document.documentElement.classList.remove('dark', 'theme-switching');
    localStorage.clear();
    delete (document as DocumentWithViewTransition).startViewTransition;

    rafCallbacks = [];
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      rafCallbacks.push(cb);
      return rafCallbacks.length;
    });
    vi.stubGlobal('cancelAnimationFrame', vi.fn());

    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    if (originalStartViewTransition) {
      (document as DocumentWithViewTransition).startViewTransition = originalStartViewTransition;
    } else {
      delete (document as DocumentWithViewTransition).startViewTransition;
    }
    window.matchMedia = originalMatchMedia;
    document.documentElement.classList.remove('dark', 'theme-switching');
    localStorage.clear();
  });

  function flushRaf() {
    const callbacks = rafCallbacks.splice(0);
    callbacks.forEach((cb) => cb(performance.now()));
  }

  it('setDarkMode(true) enables dark + marks theme-switching + persists + notifies', () => {
    const listener = vi.fn();
    window.addEventListener('agentium:theme-change', listener);

    setDarkMode(true);

    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(document.documentElement.classList.contains('theme-switching')).toBe(true);
    expect(localStorage.getItem('theme')).toBe('dark');
    expect(listener).toHaveBeenCalledTimes(1);

    window.removeEventListener('agentium:theme-change', listener);
  });

  it('setDarkMode(false) disables dark mode', () => {
    setDarkMode(true);
    setDarkMode(false);
    expect(document.documentElement.classList.contains('dark')).toBe(false);
    expect(localStorage.getItem('theme')).toBe('light');
  });

  it('removes theme-switching on the next animation frame', () => {
    setDarkMode(true);
    expect(document.documentElement.classList.contains('theme-switching')).toBe(true);
    flushRaf();
    expect(document.documentElement.classList.contains('theme-switching')).toBe(false);
  });

  it('toggleTheme flips the current mode', () => {
    expect(isDarkMode()).toBe(false);
    toggleTheme();
    expect(isDarkMode()).toBe(true);
    toggleTheme();
    expect(isDarkMode()).toBe(false);
  });

  it('cancels the prior frame cleanup on rapid re-toggle', () => {
    setDarkMode(true);
    vi.mocked(cancelAnimationFrame).mockClear();
    setDarkMode(false);
    expect(cancelAnimationFrame).toHaveBeenCalledTimes(1);
    expect(document.documentElement.classList.contains('theme-switching')).toBe(true);
    expect(isDarkMode()).toBe(false);
  });

  it('uses document.startViewTransition when supported and motion is allowed', () => {
    const startViewTransition = vi.fn((cb: () => void) => {
      cb();
      return { finished: Promise.resolve() };
    });
    (document as DocumentWithViewTransition).startViewTransition = startViewTransition;

    setDarkMode(true);

    expect(startViewTransition).toHaveBeenCalledTimes(1);
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(localStorage.getItem('theme')).toBe('dark');
  });

  it('skips document.startViewTransition when prefers-reduced-motion is reduce', () => {
    const startViewTransition = vi.fn((cb: () => void) => {
      cb();
      return { finished: Promise.resolve() };
    });
    (document as DocumentWithViewTransition).startViewTransition = startViewTransition;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query === '(prefers-reduced-motion: reduce)',
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    setDarkMode(true);

    expect(startViewTransition).not.toHaveBeenCalled();
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    expect(document.documentElement.classList.contains('theme-switching')).toBe(true);
  });
});
