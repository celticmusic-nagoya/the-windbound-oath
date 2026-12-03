// Synthetic screen only; no application, user file, screenshot, or private input.
import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

func make(_ url: URL, width: Int = 1024, height: Int = 768,
          rows: [(String,String,CGFloat)] = [], changed: Bool = false, focused: Bool = false) throws {
    guard let ctx=CGContext(data:nil,width:width,height:height,bitsPerComponent:8,
            bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),
            bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue) else {
        throw NSError(domain:"fixture-context",code:1)
    }
    ctx.setFillColor(CGColor(gray:1,alpha:1))
    ctx.fill(CGRect(x:0,y:0,width:width,height:height))
    if changed {
        ctx.setFillColor(CGColor(gray:0,alpha:1))
        ctx.fill(CGRect(x:300,y:230,width:240,height:300))
    }
    if focused {
        ctx.setFillColor(CGColor(red:0.3,green:0.6,blue:1,alpha:1))
        ctx.fill(CGRect(x:935,y:370,width:60,height:20))
    }
    let font=CTFontCreateWithName("Menlo" as CFString,20,nil)
    let attrs:[NSAttributedString.Key:Any]=[
        NSAttributedString.Key(kCTFontAttributeName as String):font,
        NSAttributedString.Key(kCTForegroundColorAttributeName as String):CGColor(gray:0,alpha:1)]
    func draw(_ text:String,_ x:CGFloat,_ y:CGFloat) {
        ctx.textMatrix = .identity
        ctx.textPosition=CGPoint(x:x,y:y)
        CTLineDraw(CTLineCreateWithAttributedString(NSAttributedString(string:text,attributes:attrs)),ctx)
    }
    for (label,value,y) in rows {
        draw(label,720,y); draw(value,936,y)
    }
    guard let image=ctx.makeImage(),
          let dest=CGImageDestinationCreateWithURL(url as CFURL,UTType.png.identifier as CFString,1,nil) else {
        throw NSError(domain:"fixture-image",code:2)
    }
    CGImageDestinationAddImage(dest,image,nil)
    guard CGImageDestinationFinalize(dest) else {throw NSError(domain:"fixture-write",code:3)}
}

guard CommandLine.arguments.count==2 else {exit(2)}
let root=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
try make(root.appendingPathComponent("blank.png"))
try make(root.appendingPathComponent("target.png"),rows:[("Head Size","0.000",375)])
try make(root.appendingPathComponent("changed.png"),changed:true)
try make(root.appendingPathComponent("wrong-size.png"),width:800,height:600)
try make(root.appendingPathComponent("panel-base.png"),rows:[("Fem Height","0.000",520),("Masc Height","0.000",400),("Body Size","0.000",280)])
try make(root.appendingPathComponent("panel-shift.png"),rows:[("Fem Height","0.000",568),("Masc Height","0.000",448),("Body Size","0.000",328)])
try make(root.appendingPathComponent("field-focus.png"),rows:[("Head Size","0.000",375)],focused:true)
try make(root.appendingPathComponent("field-shift.png"),rows:[("Head Size","0.000",405)])
print("SYNTHETIC_FIXTURE_CREATED")
