// Scontorna una foto con la funzione del Mac "solleva soggetto" (Vision): salva un PNG con lo sfondo trasparente.
// Uso: swift strumenti/scontorna.swift foto.jpg uscita.png
import AppKit
import CoreImage
import Vision

let args = CommandLine.arguments
guard args.count == 3, let image = CIImage(contentsOf: URL(fileURLWithPath: args[1])) else {
    FileHandle.standardError.write("Uso: scontorna.swift foto uscita.png\n".data(using: .utf8)!)
    exit(1)
}
let oriented = image.oriented(forExifOrientation: Int32(image.properties[kCGImagePropertyOrientation as String] as? Int ?? 1))
let request = VNGenerateForegroundInstanceMaskRequest()
let handler = VNImageRequestHandler(ciImage: oriented)
do {
    try handler.perform([request])
    guard let result = request.results?.first else {
        FileHandle.standardError.write("Nessuna persona trovata nella foto\n".data(using: .utf8)!)
        exit(2)
    }
    // tutte le persone trovate: con la foto di un singolo è una sola
    let buffer = try result.generateMaskedImage(ofInstances: result.allInstances, from: handler, croppedToInstancesExtent: true)
    let cut = CIImage(cvPixelBuffer: buffer)
    let ctx = CIContext()
    try ctx.writePNGRepresentation(of: cut, to: URL(fileURLWithPath: args[2]), format: .RGBA8,
                                   colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
} catch {
    FileHandle.standardError.write("Errore: \(error)\n".data(using: .utf8)!)
    exit(3)
}
