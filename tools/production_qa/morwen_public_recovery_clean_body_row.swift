import Foundation
#if canImport(Vision)
import Vision
import CoreGraphics
import ImageIO
import CryptoKit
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

// Compare observed RGB pixels; never infer an anatomical angle from a key count.
func difference(_ a:[UInt8],_ b:[UInt8]) throws -> Double {
    guard a.count==b.count,!a.isEmpty else {throw RowFailure.image}
    return Double(zip(a,b).reduce(0){$0+abs(Int($1.0)-Int($1.1))})/Double(a.count)/255
}
func viewSelftest() throws {
    let a=Array(repeating:UInt8(40),count:192)
    let b=Array(repeating:UInt8(200),count:192)
    guard try difference(a,a)==0,try difference(a,b)>0.5 else {throw RowFailure.agreement}
    do {_=try difference(a,[])} catch RowFailure.image {print("VIEW_DIFFERENCE_SELFTEST_PASS 3");return}
    throw RowFailure.agreement
}
#if canImport(Vision)
func viewport(_ path:String) throws -> [UInt8] {
    guard let src=CGImageSourceCreateWithURL(URL(fileURLWithPath:path) as CFURL,nil),
          let img=CGImageSourceCreateImageAtIndex(src,0,nil),img.width==1024,img.height==768,
          let crop=img.cropping(to:CGRect(x:260,y:150,width:340,height:530)) else {throw RowFailure.image}
    // Central viewport probe only. This is not a segmentation or pose estimator.
    var bytes=[UInt8](repeating:0,count:64*96*4)
    let ok=bytes.withUnsafeMutableBytes { raw -> Bool in
        guard let ctx=CGContext(data:raw.baseAddress,width:64,height:96,bitsPerComponent:8,bytesPerRow:64*4,
                  space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else {return false}
        ctx.interpolationQuality = .medium
        ctx.draw(crop,in:CGRect(x:0,y:0,width:64,height:96));return true
    }
    guard ok else {throw RowFailure.image}
    return bytes.enumerated().compactMap{$0.offset%4==3 ? nil : $0.element}
}
// Localized focus-change candidate, not proof of Unity keyboard focus.
// Compare at native resolution against an already-hovered baseline.
func regionRGB(_ path:String,_ rect:CGRect) throws -> [UInt8] {
    guard let src=CGImageSourceCreateWithURL(URL(fileURLWithPath:path) as CFURL,nil),
          let image=CGImageSourceCreateImageAtIndex(src,0,nil),image.width==1024,image.height==768,
          let crop=image.cropping(to:rect) else {throw RowFailure.image}
    let width=crop.width,height=crop.height
    var bytes=[UInt8](repeating:0,count:width*height*4)
    let ok=bytes.withUnsafeMutableBytes { raw -> Bool in
        guard let ctx=CGContext(data:raw.baseAddress,width:width,height:height,bitsPerComponent:8,
            bytesPerRow:width*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else {return false}
        ctx.interpolationQuality = .none
        ctx.draw(crop,in:CGRect(x:0,y:0,width:width,height:height));return true
    }
    guard ok else {throw RowFailure.image}
    return bytes.enumerated().compactMap{$0.offset%4==3 ? nil : $0.element}
}
func fieldFocus(_ a:String,_ b:String,_ y:Double) throws -> Bool {
    guard y.isFinite,y>=0.15,y<=0.95 else {throw RowFailure.args}
    let row=Int((y*768).rounded())
    let field=CGRect(x:930,y:row-12,width:70,height:24)
    let neighbor=CGRect(x:744,y:row-12,width:175,height:24)
    let d=try difference(regionRGB(a,field),regionRGB(b,field))
    let n=try difference(regionRGB(a,neighbor),regionRGB(b,neighbor))
    let v=try difference(viewport(a),viewport(b))
    // Reject unchanged, broad shifts and unrelated viewport motion. Thresholds
    // are provisional until real focus screenshots qualify the visual signature.
    return d>=0.005 && n<=0.002 && v<=0.002
}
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
// Read-only observation mode reuses the qualified cropped Vision pipeline.
struct PanelBox: Encodable {
    let label: String
    let x: Double
    let y: Double
    let w: Double
    let h: Double
}
struct PanelObservation: Encodable {
    let screen_px: [Int]
    let screenshot_sha256: String
    let matches: [PanelBox]
}
func panelObservation(_ path:String) throws -> PanelObservation {
    let raw=try Data(contentsOf:URL(fileURLWithPath:path))
    guard raw.count<=8*1024*1024,
          let source=CGImageSourceCreateWithData(raw as CFData,nil),
          let image=CGImageSourceCreateImageAtIndex(source,0,nil),
          image.width==1024,image.height==768,
          let crop=image.cropping(to:CGRect(x:614,y:0,width:410,height:768)) else {throw RowFailure.image}
    let words=try recognize(crop,scale:2,originX:614,fullWidth:1024)
    // Geometry is only a navigation hint; never a click target or edit authorization.
    let boxes=words.map { w in
        PanelBox(label:w.text,x:Double(w.box.midX)*1024,y:(1-Double(w.box.midY))*768,
                 w:Double(w.box.width)*1024,h:Double(w.box.height)*768)
    }
    guard boxes.count<=512 else {throw RowFailure.vision}
    let sha=SHA256.hash(data:raw).map{String(format:"%02x",$0)}.joined()
    return PanelObservation(screen_px:[1024,768],screenshot_sha256:sha,matches:boxes)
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
    if a.count==2 && a[1]=="--selftest" {try selftest();try viewSelftest();exit(0)}
    if a.count==3 && a[1]=="--panel-anchors" {
        #if canImport(Vision)
        let data=try JSONEncoder().encode(panelObservation(a[2]))
        FileHandle.standardOutput.write(data)
        exit(0)
        #else
        throw RowFailure.vision
        #endif
    }
    if a.count==5 && a[1]=="--field-focus" {
        #if canImport(Vision)
        guard let y=Double(a[4]) else {throw RowFailure.args}
        print(try fieldFocus(a[2],a[3],y) ? "FIELD_LOCAL_CHANGE" : "FIELD_FOCUS_UNCONFIRMED")
        exit(0)
        #else
        throw RowFailure.vision
        #endif
    }
    if a.count==4 && a[1]=="--compare-viewport" {
        #if canImport(Vision)
        let d=try difference(viewport(a[2]),viewport(a[3]))
        print(String(format:"%.8f",locale:Locale(identifier:"en_US_POSIX"),d))
        exit(0)
        #else
        throw RowFailure.vision
        #endif
    }
    guard a.count==3,a[2]=="^Head Size$" else {throw RowFailure.args}
    #if canImport(Vision)
    let h=try run(a[1])
    print(h.value,h.box.midX,1-h.box.midY)
    #else
    throw RowFailure.vision
    #endif
} catch let e as RowFailure {reject(e)} catch {reject(.vision)}
