import AppKit
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count >= 4 else {
  fputs("usage: rasterize-pdf.swift input.pdf output.png dpi [page]\n", stderr)
  exit(1)
}
let pdfURL = URL(fileURLWithPath: args[1])
let outURL = URL(fileURLWithPath: args[2])
let dpi = CGFloat(Double(args[3]) ?? 150)
let pageIndex = args.count >= 5 ? Int(args[4]) ?? 0 : 0
guard let doc = PDFDocument(url: pdfURL), let page = doc.page(at: pageIndex) else {
  fputs("unreadable pdf\n", stderr)
  exit(1)
}
let bounds = page.bounds(for: .mediaBox)
let scale = dpi / 72
let width = Int((bounds.width * scale).rounded())
let height = Int((bounds.height * scale).rounded())
guard let rep = NSBitmapImageRep(
  bitmapDataPlanes: nil,
  pixelsWide: width,
  pixelsHigh: height,
  bitsPerSample: 8,
  samplesPerPixel: 4,
  hasAlpha: true,
  isPlanar: false,
  colorSpaceName: .deviceRGB,
  bytesPerRow: 0,
  bitsPerPixel: 0
) else {
  fputs("bitmap failed\n", stderr)
  exit(1)
}
rep.size = NSSize(width: width, height: height)
NSGraphicsContext.saveGraphicsState()
guard let context = NSGraphicsContext(bitmapImageRep: rep) else {
  fputs("context failed\n", stderr)
  exit(1)
}
NSGraphicsContext.current = context
context.cgContext.setFillColor(NSColor.white.cgColor)
context.cgContext.fill(CGRect(x: 0, y: 0, width: width, height: height))
context.cgContext.saveGState()
context.cgContext.scaleBy(x: scale, y: scale)
page.draw(with: .mediaBox, to: context.cgContext)
context.cgContext.restoreGState()
NSGraphicsContext.restoreGraphicsState()
guard let png = rep.representation(using: .png, properties: [:]) else {
  fputs("png failed\n", stderr)
  exit(1)
}
try png.write(to: outURL)
