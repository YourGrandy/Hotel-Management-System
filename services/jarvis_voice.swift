import Foundation
import AVFoundation

/*
 LoftHouse Jarvis — Sinematik Erkek Ses Efekt Oynatıcı (AVAudioEngine + TimePitch + Studio Reverb)
 Kullanım: jarvis_voice <audio_file_path> [pitch_cents] [rate] [reverb_wet]
 Örn: jarvis_voice /tmp/out.aiff -650 1.08 10
*/

let args = CommandLine.arguments
guard args.count >= 2 else { exit(1) }

let filePath = args[1]
let pitchCents: Float = args.count >= 3 ? (Float(args[2]) ?? -650.0) : -650.0
let playRate: Float = args.count >= 4 ? (Float(args[3]) ?? 1.08) : 1.08
let reverbWet: Float = args.count >= 5 ? (Float(args[4]) ?? 10.0) : 10.0

let url = URL(fileURLWithPath: filePath)
guard let audioFile = try? AVAudioFile(forReading: url) else {
    exit(1)
}

let engine = AVAudioEngine()
let player = AVAudioPlayerNode()
let timePitch = AVAudioUnitTimePitch()
let reverb = AVAudioUnitReverb()

timePitch.pitch = pitchCents
timePitch.rate = playRate
reverb.loadFactoryPreset(.smallRoom)
reverb.wetDryMix = reverbWet

engine.attach(player)
engine.attach(timePitch)
engine.attach(reverb)

let format = audioFile.processingFormat
engine.connect(player, to: timePitch, format: format)
engine.connect(timePitch, to: reverb, format: format)
engine.connect(reverb, to: engine.mainMixerNode, format: format)

signal(SIGTERM) { _ in exit(0) }
signal(SIGINT) { _ in exit(0) }

let sem = DispatchSemaphore(value: 0)
do {
    try engine.start()
    player.scheduleFile(audioFile, at: nil, completionCallbackType: .dataPlayedBack) { _ in
        sem.signal()
    }
    player.play()
    // Kısa kuyruk süresi (reverb bitişi için)
    let duration = Double(audioFile.length) / format.sampleRate / Double(max(0.5, playRate))
    _ = sem.wait(timeout: .now() + duration + 2.5)
    usleep(120_000)
    player.stop()
    engine.stop()
} catch {
    exit(1)
}
