import AppKit
import Foundation
import Vision

enum OCRImageError: Error {
    case invalidArguments
    case imageLoadFailed(String)
}

func usage() {
    let message = """
    Usage: swift ocr_image.swift <input-image>
    """
    fputs(message + "\n", stderr)
}

do {
    guard CommandLine.arguments.count == 2 else {
        usage()
        throw OCRImageError.invalidArguments
    }

    let inputPath = CommandLine.arguments[1]
    guard
        let image = NSImage(contentsOfFile: inputPath),
        let tiffData = image.tiffRepresentation,
        let bitmap = NSBitmapImageRep(data: tiffData),
        let cgImage = bitmap.cgImage
    else {
        throw OCRImageError.imageLoadFailed(inputPath)
    }

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["ko-KR", "en-US"]
    request.usesLanguageCorrection = true
    request.minimumTextHeight = 0.002

    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    try handler.perform([request])

    let lines = (request.results ?? []).compactMap { observation in
        observation.topCandidates(1).first?.string
    }

    print(lines.joined(separator: "\n"))
} catch {
    fputs("OCR failed: \(error)\n", stderr)
    exit(1)
}
