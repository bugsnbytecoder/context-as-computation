/** Manuscript face is TeX Gyre Termes, loaded by newtxtext as TeXGyreTermesX. */
export const fontFamily = "TeXGyreTermesX";

export const color = {
  ink: "#1A1A1A",
  rule: "#1A1A1A",
  secondary: "#333333",
  hairline: "#5C5C5C",
  bar: "#D0D0D0",
  barStrong: "#4A4A4A",
  wash: "#F3F3F3",
  paper: "#FFFFFF",
  prefix: "#BDBDBD",
  blue: "#0072B2",
  vermillion: "#D55E00",
  green: "#009E73",
  lhHeader: "#0C5C96",
  ehrHeader: "#A33E00",
  lhWash: "#D4E7F4",
  ehrWash: "#F6E4D2",
  stage: "#12263A",
  sharedHeader: "#12263A",
  white: "#FFFFFF",
} as const;

export const type = {
  stage: 8,
  lane: 8.5,
  body: 7.5,
  label: 7.5,
  small: 7,
  footer: 7.5,
} as const;

export const stroke = {
  hairline: 0.6,
  rule: 0.8,
  strong: 1.1,
  rail: 2.4,
} as const;

export const space = {
  xs: 2,
  sm: 4,
  md: 6,
  lg: 8,
} as const;

/** US Letter, 1 inch margins: 8.5 − 2 = 6.5 in = 468 pt. */
export const textWidthPt = 468;
