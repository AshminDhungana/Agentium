const STORAGE_KEY = 'theme';

type DocumentWithViewTransition = Document & {
  startViewTransition?: (updateCallback: () => void) => { finished?: Promise<void> };
};

let pendingFrame: number | null = null;

function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

/**
 * Reads the current dark-mode state from the document root.
 */
export function isDarkMode(): boolean {
  return typeof document !== 'undefined' && document.documentElement.classList.contains('dark');
}

function applyTheme(next: boolean): void {
  const root = document.documentElement;

  root.classList.add('theme-switching');
  root.classList.toggle('dark', next);

  // Force a style flush so all elements commit the new theme without starting
  // staggered/inherited CSS transitions (which cause background-before-text lag).
  void root.offsetHeight;

  try {
    localStorage.setItem(STORAGE_KEY, next ? 'dark' : 'light');
  } catch {
    /* storage can be unavailable (private mode); theme still applies in-session */
  }

  window.dispatchEvent(new Event('agentium:theme-change'));

  if (pendingFrame !== null && typeof cancelAnimationFrame === 'function') {
    cancelAnimationFrame(pendingFrame);
  }
  if (typeof requestAnimationFrame === 'function') {
    pendingFrame = requestAnimationFrame(() => {
      root.classList.remove('theme-switching');
      pendingFrame = null;
    });
  } else {
    root.classList.remove('theme-switching');
  }
}

/**
 * Applies a dark/light theme atomically so backgrounds, gradients, borders, and
 * inherited text colors never desync mid-transition.
 *
 * When the browser supports the View Transitions API and reduced motion is not
 * requested, the swap is wrapped in `document.startViewTransition` so the full
 * old and new UI snapshots cross-fade together. Otherwise it falls back to an
 * instant atomic swap.
 */
export function setDarkMode(next: boolean): void {
  if (typeof document === 'undefined') return;

  const doc = document as DocumentWithViewTransition;
  if (typeof doc.startViewTransition === 'function' && !prefersReducedMotion()) {
    doc.startViewTransition(() => applyTheme(next));
    return;
  }

  applyTheme(next);
}

/**
 * Toggles between light and dark mode.
 */
export function toggleTheme(): void {
  setDarkMode(!isDarkMode());
}
