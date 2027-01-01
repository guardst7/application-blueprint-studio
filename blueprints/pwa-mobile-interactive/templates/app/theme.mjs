import bundle from './palette-bundle.json' with { type: 'json' };

const starterDefault = {
  name: 'Starter default',
  variant: 'dark',
  colors: {
    background: '#121725', surface: '#1b2337', text: '#edf2ff', textMuted: '#adb9d3',
    border: '#566582', primary: '#b2d8ff', onPrimary: '#17223a', primaryHover: '#d4e8ff',
    selection: '#293651', secondaryHover: '#313d57', statusSurface: '#293651',
    navigation: '#161e30', onNavigation: '#edf2ff', chartOutput: '#acd9ff',
  },
};

export const palettes = new Map(bundle.palettes.map(entry => [entry.id, entry.tokens]));
export const defaultTheme = bundle.default;

function luminance(hex) {
  return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
    .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
}

function readable(ink, surface) {
  if (!ink || !surface) return false;
  const levels = [luminance(ink), luminance(surface)].sort((a, b) => a - b);
  return (levels[1] + 0.05) / (levels[0] + 0.05) >= 4.5;
}

/** Map the selected tokens to shared CSS roles, using common pairs as fallbacks. */
export function themeRoles(id) {
  const { colors: c, variant } = palettes.get(id) ?? palettes.get(defaultTheme) ?? starterDefault;
  const nav = readable(c.onNavigation, c.navigation);
  const active = readable(c.onNavigationActive, c.navigationActive);
  return {
    scheme: variant?.toLowerCase() === 'dark' ? 'dark' : 'light',
    background: c.background,
    surface: c.surface,
    raised: readable(c.text, c.statusSurface) && readable(c.textMuted, c.statusSurface) ? c.statusSurface : c.surface,
    border: c.border,
    text: c.text,
    muted: c.textMuted,
    primary: c.primary,
    'on-primary': c.onPrimary,
    'primary-hover': c.primaryHover,
    hover: readable(c.text, c.secondaryHover) && readable(c.textMuted, c.secondaryHover) ? c.secondaryHover : c.selection,
    selection: c.selection,
    focus: c.text,
    signal: [c.chartOutput, c.liveSignal, c.primary, c.text].find(ink => readable(ink, c.surface)),
    navigation: nav ? c.navigation : c.surface,
    'on-navigation': nav ? c.onNavigation : c.text,
    'navigation-active': active ? c.navigationActive : c.selection,
    'on-navigation-active': active ? c.onNavigationActive : c.text,
  };
}

/** Update CSS roles and browser chrome without replacing any DOM controls. */
export function applyTheme(id) {
  const { scheme, ...roles } = themeRoles(id);
  const root = document.documentElement;
  root.style.colorScheme = scheme;
  for (const [role, value] of Object.entries(roles)) root.style.setProperty(`--${role}`, value);
  document.querySelector('meta[name="theme-color"]').content = roles.background;
}

export function themeName(id) {
  return (palettes.get(id) ?? palettes.get(defaultTheme) ?? starterDefault).name;
}
