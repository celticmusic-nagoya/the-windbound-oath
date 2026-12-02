import Foundation
#if canImport(Vision)
import Vision
import CoreGraphics
import ImageIO
#endif

// The selector is pure and never sends input. Coordinates are in the full display.
struct Word {
    let text: String
    let box: CGRect
}
struct Hit {
    let value: String
    let box: CGRect
}
enum RowFailure: String, Error {
    case labelAbsent = "ROW_LABEL_ABSENT"
    case labelAmbiguous = "ROW_LABEL_AMBIGUOUS"
    case valueAbsent = "ROW_VALUE_ABSENT"
    case valueAmbiguous = "ROW_VALUE_AMBIGUOUS"
    case valueRange = "ROW_VALUE_OUTSIDE_PROBE_RANGE"
    case agreement = "ROW_AGREEMENT_FAILED"
    case image = "ROW_IMAGE_INVALID"
    case vision = "ROW_VISION_ERROR"
    case args = "ROW_ARGS"
}
func reject(_ code: RowFailure) -> Never {
    FileHandle.standardError.write(Data((code.rawValue+"\n").utf8)); exit(2)
}
func normalized(_ text: String) -> String {
    text.replacingOccurrences(of:"−",with:"-").split(whereSeparator:{$0.isWhitespace}).joined(separator:" ")
}
func select(_ words: [Word]) throws -> Hit {
    let labels=words.filter{normalized($0.text).lowercased()=="head size" && $0.box.minX>=0.60 && $0.box.midX<0.92}
    guard labels.count==1 else {throw labels.isEmpty ? RowFailure.labelAbsent : RowFailure.labelAmbiguous}
    let label=labels[0].box
    let fields=words.filter{normalized($0.text).range(of:#"^-?\d+\.\d{3}$"#,options:.regularExpression) != nil && $0.box.midX>0.90 && $0.box.maxX<=1 && $0.box.midX>label.maxX && abs($0.box.midY-label.midY)<0.018}
    guard fields.count==1 else {throw fields.isEmpty ? RowFailure.valueAbsent : RowFailure.valueAmbiguous}
    let field=fields[0], value=normalized(field.text)
    guard let n=Double(value),n.isFinite,abs(n)<=1 else {throw RowFailure.valueRange}
    return Hit(value:value,box:field.box)
}
func agree(_ a: Hit,_ b: Hit) throws -> Hit {
    guard a.value==b.value,abs(a.box.midX-b.box.midX)*1024<=6,abs(a.box.midY-b.box.midY)*768<=6 else {throw RowFailure.agreement}
    return a
}
func selftest() throws {
    let label=Word(text:"Head Size",box:CGRect(x:0.72,y:0.4,width:0.13,height:0.02))
    let field=Word(text:"0.000",box:CGRect(x:0.93,y:0.4,width:0.04,height:0.02))
    let hit=try select([label,field])
    guard hit.value=="0.000" else {throw RowFailure.agreement}
    _=try agree(hit,try select([Word(text:" Head  Size ",box:label.box),field]))
    func expect(_ code: RowFailure,_ f: () throws -> Void) throws {
        do {try f()} catch let e as RowFailure {if e != code {throw e};return}
        throw NSError(domain:"selftest unexpectedly succeeded",code:1)
    }
    try expect(.labelAbsent){_=try select([field])}
    try expect(.labelAmbiguous){_=try select([label,label,field])}
    try expect(.valueAbsent){_=try select([label,Word(text:"0.00",box:field.box)])}
    try expect(.valueAmbiguous){_=try select([label,field,field])}
    try expect(.valueRange){_=try select([label,Word(text:"1.500",box:field.box)])}
    try expect(.agreement){_=try agree(hit,Hit(value:"0.050",box:field.box))}
    try expect(.agreement){_=try agree(hit,Hit(value:hit.value,box:field.box.offsetBy(dx:0.02,dy:0)))}
    print("ROW_SELECTOR_SELFTEST_PASS 9")
}

#if canImport(Vision)
func recognize(_ crop: CGImage,scale: Int,originX: Int,fullWidth: Int) throws -> [Word] {
    guard let ctx=CGContext(data:nil,width:crop.width*scale,height:crop.height*scale,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue) else {throw RowFailure.image}
    ctx.interpolationQuality = .high
    ctx.draw(crop,in:CGRect(x:0,y:0,width:crop.width*scale,height:crop.height*scale))
    guard let enlarged=ctx.makeImage() else {throw RowFailure.image}
    let request=VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    try VNImageRequestHandler(cgImage:enlarged,options:[:]).perform([request])
    func full(_ r: CGRect)->CGRect {
        CGRect(x:(CGFloat(originX)+r.minX*CGFloat(crop.width))/CGFloat(fullWidth),y:r.minY,width:r.width*CGFloat(crop.width)/CGFloat(fullWidth),height:r.height)
    }
    var words:[Word]=[]
    for o in request.results ?? [] {
        guard let c=o.topCandidates(1).first else {continue}
        let s=c.string
        words.append(Word(text:s,box:full(o.boundingBox)))
        // Resolve combined OCR rows by substring geometry, not guessed positions.
        if let r=s.range(of:#"Head\s+Size"#,options:[.regularExpression,.caseInsensitive]),normalized(s) != normalized(String(s[r])),let box=try c.boundingBox(for:r) {
            words.append(Word(text:String(s[r]),box:full(box.boundingBox)))
            if let vr=s[r.upperBound...].range(of:#"[−-]?\d+\.\d{3}(?=\s*$)"#,options:.regularExpression),let field=try c.boundingBox(for:vr) {
                words.append(Word(text:String(s[vr]),box:full(field.boundingBox)))
            }
        }
    }
    return words
}
func run(_ path: String) throws -> Hit {
    guard let src=CGImageSourceCreateWithURL(URL(fileURLWithPath:path) as CFURL,nil),let image=CGImageSourceCreateImageAtIndex(src,0,nil),image.width==1024,image.height==768 else {throw RowFailure.image}
    let x=614
    guard let crop=image.cropping(to:CGRect(x:x,y:0,width:image.width-x,height:image.height)) else {throw RowFailure.image}
    // Two actual crops at distinct scales must independently agree before any edit.
    let a=try select(recognize(crop,scale:2,originX:x,fullWidth:image.width))
    let b=try select(recognize(crop,scale:3,originX:x,fullWidth:image.width))
    return try agree(a,b)
}
#endif

do {
    let a=CommandLine.arguments
    if a.count==2 && a[1]=="--selftest" {try selftest();exit(0)}
    guard a.count==3,a[2]=="^Head Size$" else {throw RowFailure.args}
    #if canImport(Vision)
    let h=try run(a[1])
    print(h.value,h.box.midX,1-h.box.midY)
    #else
    throw RowFailure.vision
    #endif
} catch let e as RowFailure {reject(e)} catch {reject(.vision)}
