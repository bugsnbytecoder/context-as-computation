# Design checklist

Internal notes for this review draft. These sources are not cited in the paper.

Official guidance reviewed on 19 October 2026:

- IEEE Author Center, Create Graphics and Improve Your Graphics. Vector PDF, fonts about 9–10 pt at final size, Helvetica or Arial, shapes as well as color, and a grayscale check.
- ACM author guidance on figure descriptions and publishing in color. Grayscale must remain readable. Do not encode meaning by hue alone. Keep alternate text shorter than the caption and do not repeat it.
- Nature Research Figure Guide. Vector PDF with editable text, standard sans-serif labels, no decorative icons, no colored text unless the color carries the series, and the Okabe–Ito palette for color-vision deficiency.
- W3C WCAG 2.2. Text contrast at least 4.5:1. Meaningful graphics at least 3:1. Color is not the only cue.

Applied here:

- One Times-like text face and one sans-serif face in the figures.
- Stable model mapping: 1B circles, 3B squares, 8B diamonds, in blue, vermillion, and bluish green.
- Filled versus open markers separate confirmation from development.
- Hatched versus solid bars separate Level 1 from Level 2.
- Zero line and the 5-point margin are drawn, and the margin is labeled.
- Axes include units. No grid, shadow, or background tint.
- Figures are built at column width from the sanitized aggregates.
- Grayscale previews are in `docs/manuscript/figures/grayscale/`.
