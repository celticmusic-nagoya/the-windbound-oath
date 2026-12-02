import Foundation
import Vision
import CoreGraphics
// Unique numeric field locator, independent of slider-handle color.
func reject(_ code: String) -> Never { FileHandle.standardError.write(Data((code+"\n").utf8)); exit(2) }
let args=CommandLine.arguments
guard args.count==3, args[2]=="^Head Size$" else { reject("ROW_ARGS") }
let request=VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
try VNImageRequestHandler(url:URL(fileURLWithPath:args[1])).perform([request])
let observations=request.results ?? []
let number=try NSRegularExpression(pattern:#"^[−-]?\d+(?:\.\d{1,3})?$"#)
func numeric(_ s:String)->Bool { number.firstMatch(in:s,range:NSRange(s.startIndex...,in:s)) != nil }
var labels:[CGRect]=[]
var values:[(String,CGRect)]=[]
for o in observations {
    guard let c=o.topCandidates(1).first else { continue }
    let s=c.string.trimmingCharacters(in:.whitespacesAndNewlines)
    if s=="Head Size" { labels.append(o.boundingBox) }
    else if s.hasPrefix("Head Size "), let r=c.string.range(of:"Head Size"),
            let label=try c.boundingBox(for:r) {
        labels.append(label.boundingBox)
        let v=s.dropFirst("Head Size ".count).trimmingCharacters(in:.whitespacesAndNewlines)
        if numeric(v),let vr=c.string.range(of:v,options:.backwards),
           let field=try c.boundingBox(for:vr) { values.append((v,field.boundingBox)) }
    }
    if numeric(s) { values.append((s,o.boundingBox)) }
}
labels=labels.filter{$0.minX>0.65 && $0.midX<0.92}
guard labels.count==1,let label=labels.first else { reject(labels.isEmpty ? "ROW_LABEL_ABSENT" : "ROW_LABEL_AMBIGUOUS") }
let fields=values.filter{$0.1.midX>0.90 && $0.1.maxX<=1 && abs($0.1.midY-label.midY)<0.018}
guard fields.count==1 else { reject(fields.isEmpty ? "ROW_VALUE_ABSENT" : "ROW_VALUE_AMBIGUOUS") }
let (v,f)=fields[0]
let value=v.replacingOccurrences(of:"−",with:"-")
guard let n=Double(value),n.isFinite,abs(n)<=1 else { reject("ROW_VALUE_OUTSIDE_PROBE_RANGE") }
print(value, f.midX, 1-f.midY)
