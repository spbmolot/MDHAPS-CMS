/**
 * Central design-system class strings for the admin panel.
 * Everything is built from semantic tokens (see tailwind.config.ts) —
 * no hex colors or white/black opacity utilities belong in the markup.
 */

/* ---------------------------------- forms --------------------------------- */

export const inputClass =
  'w-full px-3.5 py-2.5 bg-surface border border-border-strong rounded-[10px] text-foreground placeholder:text-muted/90 transition-colors focus:outline-none focus:border-primary focus:ring-2 focus:ring-ring disabled:opacity-50 disabled:cursor-not-allowed';

export const labelClass = 'block text-sm font-semibold text-foreground mb-1.5';

export const helpTextClass = 'mt-1.5 text-sm text-muted';

/** Smaller input for dense toolbars and inline forms */
export const inputSmClass =
  'w-full px-3 py-2 bg-surface border border-border-strong rounded-[10px] text-sm text-foreground placeholder:text-muted/90 transition-colors focus:outline-none focus:border-primary focus:ring-2 focus:ring-ring disabled:opacity-50';

export const checkboxClass =
  'h-4 w-4 rounded border-border-strong text-primary accent-primary focus:ring-ring';

/* --------------------------------- buttons -------------------------------- */

const btnBase =
  'inline-flex items-center justify-center gap-2 text-sm font-semibold rounded-[10px] transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 focus:ring-offset-surface disabled:opacity-50 disabled:cursor-not-allowed';

export const btnPrimary = `${btnBase} px-4 py-2.5 bg-primary hover:bg-primary-hover text-primary-foreground shadow-sm`;

export const btnSecondary = `${btnBase} px-4 py-2.5 bg-surface border border-border text-foreground hover:bg-surface-muted hover:border-border-strong`;

export const btnGhost = `${btnBase} px-4 py-2.5 text-muted hover:text-foreground hover:bg-foreground/5`;

export const btnDanger = `${btnBase} px-4 py-2.5 bg-danger hover:bg-danger/90 text-primary-foreground shadow-sm`;

/** Compact actions used inside tables, rows and cards */
export const btnSm =
  'inline-flex items-center justify-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50 disabled:cursor-not-allowed';

export const btnSmSecondary = `${btnSm} bg-foreground/5 text-foreground hover:bg-foreground/10`;

export const btnSmSuccess = `${btnSm} bg-success/10 text-success hover:bg-success/20`;

export const btnSmWarning = `${btnSm} bg-warning/10 text-warning hover:bg-warning/20`;

export const btnSmDanger = `${btnSm} bg-danger/10 text-danger hover:bg-danger/20`;

/* ---------------------------------- cards --------------------------------- */

export const cardClass = 'bg-surface border border-border rounded-2xl shadow-card';

/* --------------------------------- badges --------------------------------- */

export const badgeBase =
  'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium whitespace-nowrap';

export const badgeSuccess = `${badgeBase} bg-success/10 text-success`;
export const badgeWarning = `${badgeBase} bg-warning/10 text-warning`;
export const badgeDanger = `${badgeBase} bg-danger/10 text-danger`;
export const badgePrimary = `${badgeBase} bg-primary/10 text-primary`;
export const badgeAccent = `${badgeBase} bg-accent/10 text-accent`;
export const badgeMuted = `${badgeBase} bg-foreground/5 text-muted`;

/* ------------------------------ alert banners ----------------------------- */

export const alertError = 'p-4 bg-danger/10 border border-danger/30 rounded-lg text-danger text-sm';
export const alertWarning =
  'p-4 bg-warning/10 border border-warning/30 rounded-lg text-warning text-sm';
export const alertSuccess =
  'p-4 bg-success/10 border border-success/30 rounded-lg text-success text-sm';

/* -------------------------------- typography ------------------------------ */

export const pageTitleClass =
  'text-[1.625rem] sm:text-[1.875rem] leading-tight font-bold text-foreground tracking-[-0.035em]';
export const pageDescriptionClass = 'text-sm leading-6 text-muted mt-1';
export const cardTitleClass = 'text-[1.0625rem] font-semibold text-foreground tracking-tight';

/* --------------------------------- tables --------------------------------- */

export const thClass = 'text-start px-4 py-3 text-xs font-semibold text-muted bg-surface-muted/60';
export const tdClass = 'px-4 py-3 text-sm';

/* --------------------------------- overlays ------------------------------- */

/** Dimmed backdrop behind modal dialogs (the one place a raw black is fine) */
export const overlayClass =
  'fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-[3px] p-4';

/* --------------------------------- spinner -------------------------------- */

export const spinnerClass =
  'animate-spin rounded-full h-8 w-8 border-2 border-border border-t-primary';
