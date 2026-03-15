import AppKit
import Foundation
import PDFKit
import Vision

struct PageRecord: Codable {
    let page: Int
    let base: String
    let vision: String
}

enum ExtractError: Error {
    case invalidArguments
    case invalidStartPage
    case openFailed(String)
    case createOutputFailed(String)
    case renderFailed(Int)
}

func usage() {
    let message = """
    Usage: swift pdfkit_vision_extract.swift <input-pdf> <start-page> <output-jsonl> [end-page]
    """
    fputs(message + "\n", stderr)
}

func makePageImage(_ page: PDFPage) -> CGImage? {
    let image = page.thumbnail(of: NSSize(width: 2200, height: 3000), for: .mediaBox)
    var rect = CGRect(origin: .zero, size: image.size)
    return image.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

func recognizeText(in image: CGImage) throws -> String {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["ko-KR", "en-US"]
    request.usesLanguageCorrection = true
    request.minimumTextHeight = 0.002
    request.customWords = [
        "고시넷",
        "증권투자권유자문인력",
        "증권분석",
        "증권시장",
        "정답과 해설",
        "다시보기",
        "경기확산지수",
        "투자설명서",
        "금융투자협회",
        "투자자산운용사",
        "금융투자분석사",
        "주식워런트",
        "외부시차",
        "내부시차",
        "ELW",
        "ETF",
        "ELS",
        "DLS",
        "gosinet",
    ]

    let handler = VNImageRequestHandler(cgImage: image, options: [:])
    try handler.perform([request])
    let lines = (request.results ?? []).compactMap { observation in
        observation.topCandidates(1).first?.string
    }
    return lines.joined(separator: "\n")
}

do {
    guard CommandLine.arguments.count == 4 || CommandLine.arguments.count == 5 else {
        usage()
        throw ExtractError.invalidArguments
    }

    let inputPath = CommandLine.arguments[1]
    guard let startPage = Int(CommandLine.arguments[2]), startPage > 0 else {
        throw ExtractError.invalidStartPage
    }
    let outputPath = CommandLine.arguments[3]
    let endPage = CommandLine.arguments.count == 5 ? Int(CommandLine.arguments[4]) : nil

    guard let document = PDFDocument(url: URL(fileURLWithPath: inputPath)) else {
        throw ExtractError.openFailed(inputPath)
    }

    let startIndex = startPage - 1
    guard startIndex < document.pageCount else {
        throw ExtractError.invalidStartPage
    }
    let lastPage = min(endPage ?? document.pageCount, document.pageCount)
    guard lastPage >= startPage else {
        throw ExtractError.invalidStartPage
    }

    let outputURL = URL(fileURLWithPath: outputPath)
    FileManager.default.createFile(atPath: outputPath, contents: nil)
    guard let handle = try? FileHandle(forWritingTo: outputURL) else {
        throw ExtractError.createOutputFailed(outputPath)
    }
    defer { try? handle.close() }

    let encoder = JSONEncoder()
    encoder.outputFormatting = [.withoutEscapingSlashes]

    for pageIndex in startIndex..<lastPage {
        let pageNumber = pageIndex + 1
        guard let page = document.page(at: pageIndex) else {
            throw ExtractError.renderFailed(pageNumber)
        }

        let baseText = page.string ?? ""
        var visionText = ""

        if let image = makePageImage(page) {
            do {
                visionText = try recognizeText(in: image)
            } catch {
                fputs("Vision OCR failed on page \(pageNumber): \(error)\n", stderr)
            }
        } else {
            fputs("Image render failed on page \(pageNumber)\n", stderr)
        }

        let record = PageRecord(page: pageNumber, base: baseText, vision: visionText)
        let data = try encoder.encode(record)
        handle.write(data)
        handle.write(Data([0x0A]))

        if pageNumber % 10 == 0 || pageNumber == startPage || pageNumber == lastPage {
            fputs("Processed page \(pageNumber)/\(document.pageCount)\n", stderr)
        }
    }
} catch {
    fputs("Extraction failed: \(error)\n", stderr)
    exit(1)
}
