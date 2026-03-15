import AppKit
import Foundation
import PDFKit

enum RenderError: Error {
    case invalidArguments
    case invalidPage
    case openFailed(String)
    case renderFailed(Int)
    case writeFailed(String)
}

func usage() {
    let message = """
    Usage: swift render_pdf_page.swift <input-pdf> <page-number> <output-image>
    """
    fputs(message + "\n", stderr)
}

func makePageImage(_ page: PDFPage, targetSize: NSSize) -> NSImage {
    page.thumbnail(of: targetSize, for: .mediaBox)
}

do {
    guard CommandLine.arguments.count == 4 else {
        usage()
        throw RenderError.invalidArguments
    }

    let inputPath = CommandLine.arguments[1]
    guard let pageNumber = Int(CommandLine.arguments[2]), pageNumber > 0 else {
        throw RenderError.invalidPage
    }
    let outputPath = CommandLine.arguments[3]

    guard let document = PDFDocument(url: URL(fileURLWithPath: inputPath)) else {
        throw RenderError.openFailed(inputPath)
    }

    let pageIndex = pageNumber - 1
    guard let page = document.page(at: pageIndex) else {
        throw RenderError.invalidPage
    }

    let image = makePageImage(page, targetSize: NSSize(width: 2400, height: 3400))
    guard
        let tiffData = image.tiffRepresentation,
        let rep = NSBitmapImageRep(data: tiffData),
        let pngData = rep.representation(using: .png, properties: [:])
    else {
        throw RenderError.renderFailed(pageNumber)
    }

    let outputURL = URL(fileURLWithPath: outputPath)
    try pngData.write(to: outputURL)
} catch {
    fputs("Render failed: \(error)\n", stderr)
    exit(1)
}
