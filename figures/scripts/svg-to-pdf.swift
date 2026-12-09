import AppKit
import CoreGraphics
import CoreText
import Foundation

let args = CommandLine.arguments
guard args.count == 6 else {
  fputs("usage: svg-to-pdf input.svg output.pdf regular.otf bold.otf italic.otf\n", stderr)
  exit(1)
}

func descriptor(_ path: String) -> CTFontDescriptor {
  let url = URL(fileURLWithPath: path) as CFURL
  CTFontManagerRegisterFontsForURL(url, .process, nil)
  guard let list = CTFontManagerCreateFontDescriptorsFromURL(url) as? [CTFontDescriptor], let first = list.first else {
    fputs("unreadable font \(path)\n", stderr)
    exit(1)
  }
  return first
}

let regularDesc = descriptor(args[3])
let boldDesc = descriptor(args[4])
let italicDesc = descriptor(args[5])

func parseHex(_ value: String?) -> CGColor? {
  guard let value, value != "none", value.hasPrefix("#"), value.count == 7 else { return nil }
  let hex = String(value.dropFirst())
  let chars = Array(hex)
  func channel(_ pair: String) -> CGFloat {
    CGFloat(Int(pair, radix: 16) ?? 0) / 255
  }
  let r = channel(String(chars[0...1]))
  let g = channel(String(chars[2...3]))
  let b = channel(String(chars[4...5]))
  return CGColor(red: r, green: g, blue: b, alpha: 1)
}

final class Drawer: NSObject, XMLParserDelegate {
  let regular: CTFontDescriptor
  let bold: CTFontDescriptor
  let italic: CTFontDescriptor
  var width: CGFloat = 468
  var height: CGFloat = 436
  var context: CGContext?
  var ignore = 0
  var text = ""
  var textAttr: [String: String] = [:]
  var collecting = false

  init(regular: CTFontDescriptor, bold: CTFontDescriptor, italic: CTFontDescriptor) {
    self.regular = regular
    self.bold = bold
    self.italic = italic
  }

  func parser(_ parser: XMLParser, didStartElement name: String, namespaceURI: String?, qualifiedName: String?, attributes: [String: String] = [:]) {
    let tag = name.lowercased()
    if tag == "title" || tag == "desc" {
      ignore += 1
      return
    }
    if ignore > 0 { return }
    if tag == "svg" {
      let box = (attributes["viewBox"] ?? "").split(whereSeparator: { $0 == " " || $0 == "," }).map { CGFloat(Double($0) ?? 0) }
      if box.count == 4 {
        width = box[2]
        height = box[3]
      }
      openPage()
      return
    }
    if tag == "text" {
      collecting = true
      text = ""
      textAttr = attributes
    }
  }

  func parser(_ parser: XMLParser, foundCharacters string: String) {
    if collecting && ignore == 0 { text += string }
  }

  func parser(_ parser: XMLParser, didEndElement name: String, namespaceURI: String?, qualifiedName: String?) {
    let tag = name.lowercased()
    if tag == "title" || tag == "desc" {
      ignore -= 1
      return
    }
    if ignore > 0 || tag != "text" { return }
    drawText()
    collecting = false
    text = ""
  }

  func openPage() {
    if context != nil { return }
    var media = CGRect(x: 0, y: 0, width: width, height: height)
    let url = URL(fileURLWithPath: CommandLine.arguments[2]) as CFURL
    guard let consumer = CGDataConsumer(url: url) else { exit(1) }
    let info = [
      kCGPDFContextTitle: "Experimental framework",
      kCGPDFContextCreator: "cac-figures",
    ] as CFDictionary
    guard let ctx = CGContext(consumer: consumer, mediaBox: &media, info) else { exit(1) }
    context = ctx
    ctx.beginPDFPage(nil)
    ctx.setFillColor(CGColor(gray: 1, alpha: 1))
    ctx.fill(media)
    ctx.translateBy(x: 0, y: height)
    ctx.scaleBy(x: 1, y: -1)
  }

  func drawText() {
    guard let ctx = context else { return }
    let value = text
    if value.isEmpty { return }
    let size = CGFloat(Double(textAttr["font-size"] ?? "7.5") ?? 7.5)
    let style = textAttr["font-style"]
    let weight = textAttr["font-weight"]
    let desc = style == "italic" ? italic : (weight == "700" || weight == "bold" ? bold : regular)
    let font = CTFontCreateWithFontDescriptor(desc, size, nil)
    let color = parseHex(textAttr["fill"]) ?? CGColor(gray: 0.1, alpha: 1)
    let nsColor = NSColor(cgColor: color) ?? NSColor.black
    let attributed = NSAttributedString(string: value, attributes: [
      .font: font,
      .foregroundColor: nsColor,
    ])
    let line = CTLineCreateWithAttributedString(attributed)
    let measured = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil))
    var x = CGFloat(Double(textAttr["x"] ?? "0") ?? 0)
    let y = CGFloat(Double(textAttr["y"] ?? "0") ?? 0)
    let anchor = textAttr["text-anchor"] ?? "start"
    if anchor == "middle" { x -= measured / 2 }
    if anchor == "end" { x -= measured }
    ctx.saveGState()
    ctx.translateBy(x: x, y: y)
    ctx.scaleBy(x: 1, y: -1)
    ctx.textPosition = .zero
    CTLineDraw(line, ctx)
    ctx.restoreGState()
  }
}

final class ShapeDrawer: NSObject, XMLParserDelegate {
  let drawer: Drawer
  init(drawer: Drawer) { self.drawer = drawer }

  func parser(_ parser: XMLParser, didStartElement name: String, namespaceURI: String?, qualifiedName: String?, attributes: [String: String] = [:]) {
    drawer.parser(parser, didStartElement: name, namespaceURI: namespaceURI, qualifiedName: qualifiedName, attributes: attributes)
    let tag = name.lowercased()
    if drawer.ignore > 0 || tag == "text" || tag == "svg" || tag == "g" || tag == "title" || tag == "desc" { return }
    guard let ctx = drawer.context else { return }
    let fill = parseHex(attributes["fill"])
    let stroke = parseHex(attributes["stroke"])
    let weight = CGFloat(Double(attributes["stroke-width"] ?? "0.8") ?? 0.8)
    func num(_ key: String) -> CGFloat { CGFloat(Double(attributes[key] ?? "0") ?? 0) }
    ctx.saveGState()
    if let fill { ctx.setFillColor(fill) }
    if let stroke {
      ctx.setStrokeColor(stroke)
      ctx.setLineWidth(weight)
      ctx.setLineJoin(.round)
    }
    let dash = (attributes["stroke-dasharray"] ?? "")
      .split(whereSeparator: { $0 == " " || $0 == "," })
      .compactMap { Double($0) }
      .map { CGFloat($0) }
      .filter { $0 > 0 }
    if !dash.isEmpty {
      ctx.setLineDash(phase: 0, lengths: dash)
      ctx.setLineCap(.butt)
    } else if tag == "line" {
      ctx.setLineCap(.round)
    }
    if tag == "rect" {
      let rect = CGRect(x: num("x"), y: num("y"), width: num("width"), height: num("height"))
      if fill != nil { ctx.fill(rect) }
      if stroke != nil { ctx.stroke(rect) }
    } else if tag == "line" {
      if stroke != nil {
        ctx.move(to: CGPoint(x: num("x1"), y: num("y1")))
        ctx.addLine(to: CGPoint(x: num("x2"), y: num("y2")))
        ctx.strokePath()
      }
    } else if tag == "circle" {
      let r = num("r")
      let rect = CGRect(x: num("cx") - r, y: num("cy") - r, width: r * 2, height: r * 2)
      if fill != nil { ctx.fillEllipse(in: rect) }
      if stroke != nil { ctx.strokeEllipse(in: rect) }
    } else if tag == "polygon" {
      let values = (attributes["points"] ?? "").split(whereSeparator: { $0 == " " || $0 == "," }).map { CGFloat(Double($0) ?? 0) }
      if values.count >= 6 {
        ctx.beginPath()
        ctx.move(to: CGPoint(x: values[0], y: values[1]))
        var i = 2
        while i + 1 < values.count {
          ctx.addLine(to: CGPoint(x: values[i], y: values[i + 1]))
          i += 2
        }
        ctx.closePath()
        if fill != nil && stroke != nil {
          ctx.drawPath(using: .fillStroke)
        } else if fill != nil {
          ctx.fillPath()
        } else if stroke != nil {
          ctx.strokePath()
        }
      }
    }
    ctx.restoreGState()
  }

  func parser(_ parser: XMLParser, foundCharacters string: String) {
    drawer.parser(parser, foundCharacters: string)
  }

  func parser(_ parser: XMLParser, didEndElement name: String, namespaceURI: String?, qualifiedName: String?) {
    drawer.parser(parser, didEndElement: name, namespaceURI: namespaceURI, qualifiedName: qualifiedName)
  }
}

let drawer = Drawer(regular: regularDesc, bold: boldDesc, italic: italicDesc)
let shape = ShapeDrawer(drawer: drawer)
let parser = XMLParser(contentsOf: URL(fileURLWithPath: args[1]))!
parser.delegate = shape
guard parser.parse(), let ctx = drawer.context else {
  fputs("svg parse failed\n", stderr)
  exit(1)
}
ctx.endPDFPage()
ctx.closePDF()
