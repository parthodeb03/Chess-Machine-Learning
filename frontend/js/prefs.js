const KEY = 'aci_preferences';
const DEFAULTS = {
  coordinates: true,
  animations: true,
  hints: true,
  boardTheme: 'sage',
};
const subscribers = new Set();

export function loadPrefs() {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || '{}') };
  } catch {
    return { ...DEFAULTS };
  }
}

export function savePrefs(prefs) {
  localStorage.setItem(KEY, JSON.stringify({ ...DEFAULTS, ...prefs }));
  applyPrefs();
  const next = loadPrefs();
  for (const subscriber of subscribers) subscriber(next);
}

/** Observer registration used by boards and the settings preview. */
export function subscribePrefs(callback) {
  subscribers.add(callback);
  return () => subscribers.delete(callback);
}

export function applyPrefs() {
  const prefs = loadPrefs();
  document.documentElement.dataset.animations = prefs.animations ? 'on' : 'off';
  document.documentElement.dataset.boardTheme = prefs.boardTheme;
}

export const preferences = loadPrefs();
