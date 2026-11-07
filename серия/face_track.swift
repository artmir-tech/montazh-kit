// Положение лица по секундам. Собрать и запустить из заготовки/:
// swiftc -O face_track.swift -o face_track && ./face_track ../assets/clip.mp4 > лицо.csv
// Имя файла только латиницей: собранный из русского имени инструмент не находит лица, без всякой ошибки.
// Столбцы: t секунда, faces число лиц, x y центр лица, w h размер лица. Всё в долях кадра:
// x и w умножить на 1080, y и h на 1920. Работает на куске от Apple, а не на исходном MOV.
import Foundation
import AVFoundation
import Vision
let url=URL(fileURLWithPath:CommandLine.arguments[1])
let a=AVURLAsset(url:url);let g=AVAssetImageGenerator(asset:a)
g.requestedTimeToleranceBefore = .zero;g.requestedTimeToleranceAfter = CMTime(value:1,timescale:10)
g.maximumSize=CGSize(width:960,height:540)
let dur=CMTimeGetSeconds(a.duration)
print("t,faces,x,y,w,h")
var t=0.5
while t<dur{
 var line="\(Int(t)),0,,,,"
 if let img=try? g.copyCGImage(at:CMTime(seconds:t,preferredTimescale:600),actualTime:nil){
  let r=VNDetectFaceRectanglesRequest();try? VNImageRequestHandler(cgImage:img).perform([r])
  if let o=r.results,o.count>0,let b=o.max(by:{$0.boundingBox.width<$1.boundingBox.width}){
   let bb=b.boundingBox
   line=String(format:"%d,%d,%.3f,%.3f,%.3f,%.3f",Int(t),o.count,bb.midX,1-bb.midY,bb.width,bb.height)}
 }
 print(line);t+=1
}
