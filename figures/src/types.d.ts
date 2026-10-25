declare module "pngjs" {
  export class PNG {
    width: number;
    height: number;
    data: Buffer;
    static sync: {
      read(buffer: Buffer): PNG;
      write(png: PNG): Buffer;
    };
  }
}

declare module "fontkit" {
  type Glyph = { bbox: { minY: number; maxY: number } };
  type Font = {
    unitsPerEm: number;
    layout(text: string): { advanceWidth: number; glyphs: Glyph[] };
  };
  export function openSync(file: string): Font;
}
