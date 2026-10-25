# Figure system

Reusable React figures for the manuscript. Figure components live in `src/figures/` and are registered in `src/registry/`. The manuscript text face is TeX Gyre Termes (`TeXGyreTermesX` from `newtxtext`). Figures are drawn at the manuscript text width, 6.5 in (468 pt).

From the repository root:

```bash
make figures
make figure FIGURE=figure1
make figures-preview
make figures-validate
```

`make figures-preview` opens a browser preview at the paper width, with a grayscale toggle. Export writes the manuscript files:

- `docs/manuscript/figures/paper_fig1_design.svg`
- `docs/manuscript/figures/paper_fig1_design.pdf`
- `docs/manuscript/figures/paper_fig1_design.png`
- `docs/manuscript/figures/grayscale/paper_fig1_design.png`

The PDF is vector text with TeX Gyre Termes embedded. The PNG is 300 DPI. Export looks up `TeXGyreTermesX` in the local TeX cache, or in `CAC_TERMES_DIR`. Font files are copied into `figures/public/fonts/` for the preview and are not committed.

Add a later figure by creating `src/figures/<id>/`, registering it, and exporting with `make figure FIGURE=<id>`.
