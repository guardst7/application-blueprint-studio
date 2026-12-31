import { palettes } from './palettes.mjs';

export const defaultTheme = 'open-foto-touch-default';

/** Map palette-specific source names to roles used by the shared stylesheet. */
export function themeRoles(id) {
  const { colors: c, variant } = palettes[id];
  return {
    scheme: variant,
    background: c.background ?? c.bg,
    surface: c.surface ?? c.panel,
    raised: c.panel2 ?? c.statusSurface ?? c.surface,
    border: c.border ?? c.line,
    text: c.text,
    muted: c.textMuted ?? c.muted,
    primary: c.primary,
    'on-primary': c.onPrimary,
    'primary-hover': c.primaryHover,
    hover: c.secondaryHover ?? c.controlHover ?? c.selection,
    selection: c.selection ?? c.panel2,
    focus: c.accent ?? c.chartInput ?? c.primary,
    signal: c.liveSignal ?? c.good ?? c.chartOutput ?? c.primary,
    navigation: c.navigation ?? c.toolbar ?? c.surface,
    'on-navigation': c.onNavigation ?? c.text,
    'navigation-active': c.navigationActive ?? c.selection ?? c.panel2,
    'on-navigation-active': c.onNavigationActive ?? c.text,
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
