// person_mask <video> <out.raw> <startSeconds> <frames> : one 8-bit person mask per frame (Apple Vision, runs offline)
import AVFoundation
import Vision
let a=CommandLine.arguments, want=Int(a[4])!
let asset=AVURLAsset(url:URL(fileURLWithPath:a[1])); let r=try! AVAssetReader(asset:asset)
r.timeRange=CMTimeRange(start:CMTime(seconds:Double(a[3])!,preferredTimescale:90000),end:.positiveInfinity)
let o=AVAssetReaderTrackOutput(track:asset.tracks(withMediaType:.video)[0],outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA,kCVPixelBufferWidthKey as String:1920,kCVPixelBufferHeightKey as String:1080])
r.add(o); r.startReading()
FileManager.default.createFile(atPath:a[2],contents:nil); let fh=FileHandle(forWritingAtPath:a[2])!
let q=VNGeneratePersonSegmentationRequest(); q.qualityLevel = .accurate; q.outputPixelFormat=kCVPixelFormatType_OneComponent8
var n=0,w=0,h=0
while n<want, let s=o.copyNextSampleBuffer(){ autoreleasepool{
 guard let p=CMSampleBufferGetImageBuffer(s) else {return}
 try! VNImageRequestHandler(cvPixelBuffer:p,options:[:]).perform([q])
 let m=q.results!.first!.pixelBuffer; CVPixelBufferLockBaseAddress(m,.readOnly)
 w=CVPixelBufferGetWidth(m);h=CVPixelBufferGetHeight(m);let b=CVPixelBufferGetBytesPerRow(m);let base=CVPixelBufferGetBaseAddress(m)!
 for y in 0..<h {fh.write(Data(bytes:base+y*b,count:w))}
 CVPixelBufferUnlockBaseAddress(m,.readOnly);n+=1}}
print(n,w,h)
