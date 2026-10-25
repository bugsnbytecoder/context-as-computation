import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { allFigures } from "../registry";
import "./preview.css";

function PreviewApp() {
  const [grayscale, setGrayscale] = useState(false);
  const figures = allFigures();
  return (
    <main>
      <header className="toolbar">
        <strong>Figure preview</strong>
        <span>TeXGyreTermesX · manuscript text width 6.5 in</span>
        <button type="button" onClick={() => setGrayscale((value) => !value)}>
          {grayscale ? "Color" : "Grayscale"}
        </button>
      </header>
      {figures.map((figure) => {
        const Figure = figure.Component;
        return (
          <section key={figure.id} className="page">
            <p className="meta">
              {figure.id} · {figure.stem} · {figure.widthPt} × {figure.heightPt} pt
            </p>
            <div className={grayscale ? "slot grayscale" : "slot"}>
              <Figure />
            </div>
          </section>
        );
      })}
    </main>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing preview root");
createRoot(root).render(
  <StrictMode>
    <PreviewApp />
  </StrictMode>,
);
