import Foundation
import AVFoundation

/*
 LoftHouse Jarvis — Yüksek Kaliteli Yerel macOS Mikrofon Kayıt & VAD Motoru
 Sadece AVAudioEngine (Mikrofon) kullanır; Apple SFSpeechRecognizer TCC engelinden etkilenmez.
 - Parça bazlı AVAudioConverter bozulmasını önlemek için ham Float32 mono kaydeder,
   konuşma bitince tek seferde 16kHz'e yeniden örnekler, DC ofseti temizler,
   otomatik kazanç (Auto-Gain) uygular ve baş/sona 0.18 sn sessizlik tamponu ekler.
*/

func emit(_ dict: [String: Any]) {
    if let data = try? JSONSerialization.data(withJSONObject: dict, options: []),
       let str = String(data: data, encoding: .utf8) {
        print(str)
        fflush(stdout)
    }
}

func extractMonoFloats(_ buffer: AVAudioPCMBuffer) -> ([Float], Float) {
    let count = Int(buffer.frameLength)
    guard count > 0, let channelData = buffer.floatChannelData else {
        return ([], 0.0)
    }
    let chCount = Int(buffer.format.channelCount)
    var out = [Float](repeating: 0, count: count)
    var sumSq: Float = 0.0

    if chCount == 1 {
        let ptr = channelData[0]
        for i in 0..<count {
            let v = ptr[i]
            out[i] = v
            sumSq += v * v
        }
    } else {
        let invCh = 1.0 / Float(chCount)
        for i in 0..<count {
            var acc: Float = 0.0
            for c in 0..<chCount {
                acc += channelData[c][i]
            }
            let v = acc * invCh
            out[i] = v
            sumSq += v * v
        }
    }
    let rms = sqrt(sumSq / Float(count))
    return (out, rms)
}

func resampleNormalizeTo16kInt16(raw: [Float], srcRate: Double) -> [Int16] {
    guard !raw.isEmpty, srcRate > 0 else { return [] }

    // 1. DC ofset temizliği
    var mean: Float = 0.0
    for v in raw { mean += v }
    mean /= Float(raw.count)

    var clean = [Float](repeating: 0, count: raw.count)
    var peak: Float = 0.0
    for i in 0..<raw.count {
        let v = raw[i] - mean
        clean[i] = v
        let a = abs(v)
        if a > peak { peak = a }
    }

    // 2. Akıllı otomatik kazanç (sessizliği patlatmadan kısık sesi netleştirir)
    let gain: Float
    if peak > 0.008 {
        gain = min(12.0, 0.85 / peak)
    } else {
        gain = 1.0
    }

    // 3. Tek seferde pürüzsüz 16kHz lineer yeniden örnekleme + 0.18 sn baş/son sessizlik tamponu
    let targetRate = 16000.0
    let outLen = max(1, Int(Double(clean.count) * targetRate / srcRate))
    let padSamples = Int(targetRate * 0.18)
    var pcm = [Int16](repeating: 0, count: padSamples + outLen + padSamples)
    let step = srcRate / targetRate
    let maxIdx = clean.count - 1

    for i in 0..<outLen {
        let pos = Double(i) * step
        let idx = Int(pos)
        let frac = Float(pos - Double(idx))
        let s0 = clean[min(idx, maxIdx)]
        let s1 = clean[min(idx + 1, maxIdx)]
        let interp = (s0 + (s1 - s0) * frac) * gain
        let clamped = max(-1.0, min(1.0, interp))
        pcm[padSamples + i] = Int16(clamped * 32767.0)
    }
    return pcm
}

func writeWav16kMono(samples: [Int16], to path: String) -> Bool {
    let dataSize = UInt32(samples.count * 2)
    let sampleRate: UInt32 = 16000
    let byteRate: UInt32 = sampleRate * 2
    let blockAlign: UInt16 = 2
    let bitsPerSample: UInt16 = 16
    let chunkSize: UInt32 = 36 + dataSize

    var header = Data()
    header.append("RIFF".data(using: .ascii)!)
    var cs = chunkSize.littleEndian; header.append(Data(bytes: &cs, count: 4))
    header.append("WAVE".data(using: .ascii)!)
    header.append("fmt ".data(using: .ascii)!)
    var sub1: UInt32 = 16; sub1 = sub1.littleEndian; header.append(Data(bytes: &sub1, count: 4))
    var fmt: UInt16 = 1; fmt = fmt.littleEndian; header.append(Data(bytes: &fmt, count: 2))
    var ch: UInt16 = 1; ch = ch.littleEndian; header.append(Data(bytes: &ch, count: 2))
    var sr = sampleRate.littleEndian; header.append(Data(bytes: &sr, count: 4))
    var br = byteRate.littleEndian; header.append(Data(bytes: &br, count: 4))
    var ba = blockAlign.littleEndian; header.append(Data(bytes: &ba, count: 2))
    var bps = bitsPerSample.littleEndian; header.append(Data(bytes: &bps, count: 2))
    header.append("data".data(using: .ascii)!)
    var ds = dataSize.littleEndian; header.append(Data(bytes: &ds, count: 4))

    var payload = header
    samples.withUnsafeBufferPointer { buf in
        if let base = buf.baseAddress {
            payload.append(UnsafeBufferPointer(start: UnsafeRawPointer(base).assumingMemoryBound(to: UInt8.self), count: Int(dataSize)))
        }
    }
    do {
        try payload.write(to: URL(fileURLWithPath: path))
        return true
    } catch {
        return false
    }
}

let args = CommandLine.arguments
let mode = args.count > 1 ? args[1] : "--bg"
let maxSec = args.count > 2 ? (Double(args[2]) ?? 25.0) : 25.0

let micStatus = AVCaptureDevice.authorizationStatus(for: .audio)
if micStatus == .notDetermined {
    let sem = DispatchSemaphore(value: 0)
    var granted = false
    AVCaptureDevice.requestAccess(for: .audio) { ok in
        granted = ok
        sem.signal()
    }
    sem.wait()
    if !granted {
        emit(["event": "error", "ok": false, "message": "Mikrofon izni verilmedi."])
        exit(1)
    }
} else if micStatus == .denied || micStatus == .restricted {
    emit(["event": "error", "ok": false, "message": "Mikrofon izni kapalı (Sistem Ayarları > Gizlilik > Mikrofon)."])
    exit(1)
}

let audioEngine = AVAudioEngine()
let inputNode = audioEngine.inputNode
let hwFormat = inputNode.outputFormat(forBus: 0)
let srcRate = hwFormat.sampleRate

guard srcRate > 0 && hwFormat.channelCount > 0 else {
    emit(["event": "error", "ok": false, "message": "Mikrofon girişi bulunamadı."])
    exit(1)
}

let lock = NSLock()
signal(SIGTERM) { _ in exit(0) }
signal(SIGINT) { _ in exit(0) }

if mode == "--ptt" {
    var recorded: [Float] = []
    var stopped = false

    inputNode.installTap(onBus: 0, bufferSize: 1024, format: hwFormat) { buffer, _ in
        let (floats, _) = extractMonoFloats(buffer)
        if floats.isEmpty { return }
        lock.lock()
        if !stopped {
            recorded.append(contentsOf: floats)
        }
        lock.unlock()
    }

    audioEngine.prepare()
    do {
        try audioEngine.start()
        emit(["event": "ready"])
    } catch {
        emit(["ok": false, "error": "Mikrofon başlatılamadı: \(error.localizedDescription)"])
        exit(1)
    }

    let finishLock = NSLock()
    var finished = false
    func finishPTT(tailDelay: Double = 0.18) {
        finishLock.lock()
        if finished { finishLock.unlock(); return }
        finished = true
        finishLock.unlock()

        // Son hecenin kesilmemesi için düğme bırakıldıktan sonra 180 ms daha kaydet
        if tailDelay > 0 {
            Thread.sleep(forTimeInterval: tailDelay)
        }

        lock.lock()
        stopped = true
        let copy = recorded
        lock.unlock()

        audioEngine.stop()
        inputNode.removeTap(onBus: 0)

        let minSamples = Int(srcRate * 0.20)
        if copy.count < minSamples {
            emit(["ok": false, "error": "Ses algılanmadı. Mikrofona basılı tutup konuşun."])
            exit(0)
        }
        let pcm = resampleNormalizeTo16kInt16(raw: copy, srcRate: srcRate)
        let path = NSTemporaryDirectory() + "jarvis_ptt_\(UUID().uuidString.prefix(8)).wav"
        if writeWav16kMono(samples: pcm, to: path) {
            emit(["ok": true, "wav": path])
        } else {
            emit(["ok": false, "error": "Ses kaydı yazılamadı."])
        }
        exit(0)
    }

    DispatchQueue.global().async {
        while let line = readLine() {
            if line.trimmingCharacters(in: .whitespacesAndNewlines).uppercased() == "STOP" {
                finishPTT(tailDelay: 0.18)
            }
        }
        finishPTT(tailDelay: 0.12)
    }

    DispatchQueue.global().asyncAfter(deadline: .now() + maxSec) {
        finishPTT(tailDelay: 0.0)
    }

    RunLoop.main.run()
} else {
    // --bg : Sürekli Arka Plan Ses Aktivitesi Algılama (VAD)
    var isPaused = false
    var isSpeaking = false
    var speechRaw: [Float] = []
    var preRoll: [Float] = []
    let maxPreRoll = Int(srcRate * 0.50)       // 0.50 sn ön tampon (ilk hece kesilmez)
    let minSpeechSamples = Int(srcRate * 0.45) // 0.45 sn en kısa komut
    let maxSpeechSamples = Int(srcRate * 8.0)  // 8 sn en uzun tek komut
    var noiseFloor: Float = 0.008
    var calibrating = true
    var calibSamples: [Float] = []
    var silenceDuration: Double = 0.0
    var lastHearingEmit: TimeInterval = 0

    func flushSegmentLocked() {
        let seg = speechRaw
        speechRaw.removeAll(keepingCapacity: true)
        isSpeaking = false
        silenceDuration = 0.0
        guard seg.count >= minSpeechSamples else { return }
        let path = NSTemporaryDirectory() + "jarvis_bg_\(UUID().uuidString.prefix(8)).wav"
        DispatchQueue.global(qos: .utility).async {
            let pcm = resampleNormalizeTo16kInt16(raw: seg, srcRate: srcRate)
            if writeWav16kMono(samples: pcm, to: path) {
                emit(["event": "speech", "wav": path])
            }
        }
    }

    inputNode.installTap(onBus: 0, bufferSize: 1024, format: hwFormat) { buffer, _ in
        let (floats, rms) = extractMonoFloats(buffer)
        if floats.isEmpty { return }
        let chunkSec = Double(floats.count) / srcRate

        lock.lock()
        if isPaused {
            isSpeaking = false
            speechRaw.removeAll(keepingCapacity: true)
            preRoll.removeAll(keepingCapacity: true)
            silenceDuration = 0.0
            lock.unlock()
            return
        }

        if calibrating {
            calibSamples.append(rms)
            if calibSamples.count >= 12 {
                let avg = calibSamples.reduce(0, +) / Float(calibSamples.count)
                noiseFloor = max(0.004, min(0.04, avg))
                calibrating = false
            }
            lock.unlock()
            return
        }

        let startThresh = max(noiseFloor * 2.5, 0.014)
        let contThresh = max(noiseFloor * 1.8, 0.010)

        if !isSpeaking {
            noiseFloor = noiseFloor * 0.985 + min(rms, 0.045) * 0.015
            preRoll.append(contentsOf: floats)
            if preRoll.count > maxPreRoll {
                preRoll.removeFirst(preRoll.count - maxPreRoll)
            }
            if rms >= startThresh {
                isSpeaking = true
                silenceDuration = 0.0
                speechRaw = preRoll
                preRoll.removeAll(keepingCapacity: true)
                let now = Date().timeIntervalSince1970
                if now - lastHearingEmit >= 0.4 {
                    lastHearingEmit = now
                    DispatchQueue.global().async { emit(["event": "hearing"]) }
                }
            }
        } else {
            speechRaw.append(contentsOf: floats)
            if rms >= contThresh {
                silenceDuration = 0.0
                let now = Date().timeIntervalSince1970
                if now - lastHearingEmit >= 0.55 {
                    lastHearingEmit = now
                    DispatchQueue.global().async { emit(["event": "hearing"]) }
                }
            } else {
                silenceDuration += chunkSec
            }

            if silenceDuration >= 0.95 || speechRaw.count >= maxSpeechSamples {
                flushSegmentLocked()
            }
        }
        lock.unlock()
    }

    DispatchQueue.global(qos: .utility).async {
        while let line = readLine() {
            let cmd = line.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
            if cmd == "PAUSE" {
                lock.lock()
                isPaused = true
                isSpeaking = false
                speechRaw.removeAll(keepingCapacity: true)
                preRoll.removeAll(keepingCapacity: true)
                lock.unlock()
            } else if cmd == "RESUME" {
                lock.lock()
                isPaused = false
                lock.unlock()
            } else if cmd == "STOP" {
                exit(0)
            }
        }
    }

    audioEngine.prepare()
    do {
        try audioEngine.start()
        emit(["event": "ready"])
    } catch {
        emit(["event": "error", "message": "Mikrofon başlatılamadı: \(error.localizedDescription)"])
        exit(1)
    }

    RunLoop.main.run()
}
