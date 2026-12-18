param(
    [string]$Mode = "bg",
    [int]$MaxSeconds = 25
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$code = @"
using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public class WinMicEngine
{
    private const int WAVE_FORMAT_PCM = 1;
    private const int CALLBACK_FUNCTION = 0x00030000;
    private const int MM_WIM_DATA = 0x3C0;
    private const int SAMPLE_RATE = 16000;
    private const int CHANNELS = 1;
    private const int BITS = 16;
    private const int CHUNK_SAMPLES = 1600; // 100 ms per buffer
    private const int NUM_BUFFERS = 4;

    [StructLayout(LayoutKind.Sequential)]
    private struct WAVEFORMATEX
    {
        public ushort wFormatTag;
        public ushort nChannels;
        public uint nSamplesPerSec;
        public uint nAvgBytesPerSec;
        public ushort nBlockAlign;
        public ushort wBitsPerSample;
        public ushort cbSize;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WAVEHDR
    {
        public IntPtr lpData;
        public uint dwBufferLength;
        public uint dwBytesRecorded;
        public IntPtr dwUser;
        public uint dwFlags;
        public uint dwLoops;
        public IntPtr lpNext;
        public IntPtr reserved;
    }

    private delegate void WaveInProc(IntPtr hwi, uint uMsg, IntPtr dwInstance, IntPtr dwParam1, IntPtr dwParam2);

    [DllImport("winmm.dll")]
    private static extern int waveInOpen(out IntPtr phwi, uint uDeviceID, ref WAVEFORMATEX pwfx, WaveInProc dwCallback, IntPtr dwInstance, uint fdwOpen);
    [DllImport("winmm.dll")]
    private static extern int waveInPrepareHeader(IntPtr hwi, IntPtr pwh, int cbwh);
    [DllImport("winmm.dll")]
    private static extern int waveInUnprepareHeader(IntPtr hwi, IntPtr pwh, int cbwh);
    [DllImport("winmm.dll")]
    private static extern int waveInAddBuffer(IntPtr hwi, IntPtr pwh, int cbwh);
    [DllImport("winmm.dll")]
    private static extern int waveInStart(IntPtr hwi);
    [DllImport("winmm.dll")]
    private static extern int waveInStop(IntPtr hwi);
    [DllImport("winmm.dll")]
    private static extern int waveInReset(IntPtr hwi);
    [DllImport("winmm.dll")]
    private static extern int waveInClose(IntPtr hwi);

    private static readonly object _lock = new object();
    private static volatile bool _running = true;
    private static volatile bool _paused = false;
    private static bool _isBg = false;
    private static IntPtr _hWaveIn = IntPtr.Zero;
    private static WaveInProc _callback;
    private static IntPtr[] _hdrPtrs = new IntPtr[NUM_BUFFERS];
    private static GCHandle[] _bufHandles = new GCHandle[NUM_BUFFERS];
    private static bool[] _prepared = new bool[NUM_BUFFERS];

    // PTT state
    private static List<short> _pttSamples = new List<short>();

    // BG VAD state
    private static bool _isSpeaking = false;
    private static List<short> _speechSamples = new List<short>();
    private static List<short> _preRoll = new List<short>();
    private static double _noiseFloor = 0.008;
    private static bool _calibrating = true;
    private static List<double> _calib = new List<double>();
    private static double _silenceSec = 0.0;
    private static DateTime _lastHearing = DateTime.MinValue;

    private static string Esc(string s)
    {
        return (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"")
            .Replace("\r", "\\r").Replace("\n", "\\n").Replace("\t", "\\t");
    }

    private static void Emit(string json)
    {
        Console.WriteLine(json);
        Console.Out.Flush();
    }

    private static void EmitError(string message)
    {
        Emit("{\"event\":\"error\",\"ok\":false,\"message\":\"" + Esc(message) + "\"}");
    }

    private static short[] NormalizeAndPad(List<short> raw)
    {
        int n = raw.Count;
        if (n == 0) return new short[0];

        double mean = 0;
        for (int i = 0; i < n; i++) mean += raw[i];
        mean /= n;

        double peak = 0;
        double[] clean = new double[n];
        for (int i = 0; i < n; i++)
        {
            double v = (raw[i] - mean) / 32768.0;
            clean[i] = v;
            double a = Math.Abs(v);
            if (a > peak) peak = a;
        }

        double gain = (peak > 0.008) ? Math.Min(12.0, 0.85 / peak) : 1.0;
        int pad = (int)(SAMPLE_RATE * 0.18);
        short[] pcm = new short[pad + n + pad];
        for (int i = 0; i < n; i++)
        {
            double v = Math.Max(-1.0, Math.Min(1.0, clean[i] * gain));
            pcm[pad + i] = (short)(v * 32767.0);
        }
        return pcm;
    }

    private static string WriteWav(short[] samples, string prefix)
    {
        string path = Path.Combine(Path.GetTempPath(), prefix + "_" + Guid.NewGuid().ToString("N").Substring(0, 8) + ".wav");
        int dataBytes = samples.Length * 2;
        using (var fs = new FileStream(path, FileMode.Create, FileAccess.Write))
        using (var bw = new BinaryWriter(fs))
        {
            bw.Write(Encoding.ASCII.GetBytes("RIFF"));
            bw.Write(36 + dataBytes);
            bw.Write(Encoding.ASCII.GetBytes("WAVE"));
            bw.Write(Encoding.ASCII.GetBytes("fmt "));
            bw.Write(16);
            bw.Write((short)1);
            bw.Write((short)CHANNELS);
            bw.Write(SAMPLE_RATE);
            bw.Write(SAMPLE_RATE * 2);
            bw.Write((short)2);
            bw.Write((short)BITS);
            bw.Write(Encoding.ASCII.GetBytes("data"));
            bw.Write(dataBytes);
            byte[] rawBytes = new byte[dataBytes];
            Buffer.BlockCopy(samples, 0, rawBytes, 0, dataBytes);
            bw.Write(rawBytes);
        }
        return path;
    }

    private static void OnWaveData(IntPtr hwi, uint uMsg, IntPtr dwInstance, IntPtr dwParam1, IntPtr dwParam2)
    {
        if (uMsg != MM_WIM_DATA || !_running) return;
        WAVEHDR hdr = (WAVEHDR)Marshal.PtrToStructure(dwParam1, typeof(WAVEHDR));
        int bytes = (int)hdr.dwBytesRecorded;
        if (bytes > 1)
        {
            int count = bytes / 2;
            short[] chunk = new short[count];
            Marshal.Copy(hdr.lpData, chunk, 0, count);

            double sumSq = 0;
            for (int i = 0; i < count; i++)
            {
                double f = chunk[i] / 32768.0;
                sumSq += f * f;
            }
            double rms = Math.Sqrt(sumSq / count);

            lock (_lock)
            {
                if (!_isBg)
                {
                    if (!_paused) _pttSamples.AddRange(chunk);
                }
                else if (_paused)
                {
                    _isSpeaking = false;
                    _speechSamples.Clear();
                    _preRoll.Clear();
                    _silenceSec = 0;
                }
                else if (_calibrating)
                {
                    _calib.Add(rms);
                    if (_calib.Count >= 10)
                    {
                        double avg = 0;
                        foreach (var v in _calib) avg += v;
                        _noiseFloor = Math.Max(0.004, Math.Min(0.04, avg / _calib.Count));
                        _calibrating = false;
                    }
                }
                else
                {
                    double startTh = Math.Max(_noiseFloor * 2.5, 0.014);
                    double contTh = Math.Max(_noiseFloor * 1.8, 0.010);
                    double chunkSec = (double)count / SAMPLE_RATE;

                    if (!_isSpeaking)
                    {
                        _noiseFloor = _noiseFloor * 0.985 + Math.Min(rms, 0.045) * 0.015;
                        _preRoll.AddRange(chunk);
                        int maxPre = (int)(SAMPLE_RATE * 0.50);
                        if (_preRoll.Count > maxPre) _preRoll.RemoveRange(0, _preRoll.Count - maxPre);

                        if (rms >= startTh)
                        {
                            _isSpeaking = true;
                            _silenceSec = 0;
                            _speechSamples.Clear();
                            _speechSamples.AddRange(_preRoll);
                            _preRoll.Clear();
                            if ((DateTime.UtcNow - _lastHearing).TotalMilliseconds >= 400)
                            {
                                _lastHearing = DateTime.UtcNow;
                                Emit("{\"event\":\"hearing\"}");
                            }
                        }
                    }
                    else
                    {
                        _speechSamples.AddRange(chunk);
                        if (rms >= contTh)
                        {
                            _silenceSec = 0;
                        }
                        else
                        {
                            _silenceSec += chunkSec;
                        }

                        if (_silenceSec >= 0.95 || _speechSamples.Count >= SAMPLE_RATE * 8)
                        {
                            if (_speechSamples.Count >= (int)(SAMPLE_RATE * 0.45))
                            {
                                var copy = new List<short>(_speechSamples);
                                ThreadPool.QueueUserWorkItem(_ =>
                                {
                                    try
                                    {
                                        string wav = WriteWav(NormalizeAndPad(copy), "jarvis_bg");
                                        Emit("{\"event\":\"speech\",\"wav\":\"" + Esc(wav) + "\"}");
                                    }
                                    catch (Exception ex)
                                    {
                                        EmitError("Could not save captured audio: " + ex.Message);
                                    }
                                });
                            }
                            _speechSamples.Clear();
                            _isSpeaking = false;
                            _silenceSec = 0;
                        }
                    }
                }
            }
        }

        if (_running)
        {
            int res = waveInAddBuffer(hwi, dwParam1, Marshal.SizeOf(typeof(WAVEHDR)));
            if (res != 0)
            {
                _running = false;
                EmitError("Could not queue a microphone buffer (Windows error " + res + ").");
            }
        }
    }

    public static int Run(string mode, int maxSec)
    {
        _isBg = (mode == "bg");
        _callback = new WaveInProc(OnWaveData);

        var fmt = new WAVEFORMATEX
        {
            wFormatTag = WAVE_FORMAT_PCM,
            nChannels = CHANNELS,
            nSamplesPerSec = SAMPLE_RATE,
            wBitsPerSample = BITS,
            nBlockAlign = (ushort)(CHANNELS * BITS / 8),
            nAvgBytesPerSec = (uint)(SAMPLE_RATE * CHANNELS * BITS / 8),
            cbSize = 0
        };

        int res = waveInOpen(out _hWaveIn, 0xFFFFFFFF, ref fmt, _callback, IntPtr.Zero, CALLBACK_FUNCTION);
        if (res != 0)
        {
            EmitError("Windows mikrofon acilamadi (Hata: " + res + ").");
            return 1;
        }

        int hdrSize = Marshal.SizeOf(typeof(WAVEHDR));
        for (int i = 0; i < NUM_BUFFERS; i++)
        {
            byte[] buf = new byte[CHUNK_SAMPLES * 2];
            _bufHandles[i] = GCHandle.Alloc(buf, GCHandleType.Pinned);
            WAVEHDR hdr = new WAVEHDR
            {
                lpData = _bufHandles[i].AddrOfPinnedObject(),
                dwBufferLength = (uint)buf.Length,
                dwFlags = 0
            };
            _hdrPtrs[i] = Marshal.AllocHGlobal(hdrSize);
            Marshal.StructureToPtr(hdr, _hdrPtrs[i], false);
            res = waveInPrepareHeader(_hWaveIn, _hdrPtrs[i], hdrSize);
            if (res != 0)
            {
                EmitError("Could not prepare a microphone buffer (Windows error " + res + ").");
                waveInReset(_hWaveIn);
                Cleanup(hdrSize);
                return 1;
            }
            _prepared[i] = true;
            res = waveInAddBuffer(_hWaveIn, _hdrPtrs[i], hdrSize);
            if (res != 0)
            {
                EmitError("Could not queue a microphone buffer (Windows error " + res + ").");
                waveInReset(_hWaveIn);
                Cleanup(hdrSize);
                return 1;
            }
        }

        res = waveInStart(_hWaveIn);
        if (res != 0)
        {
            EmitError("Windows could not start microphone capture (error " + res + ").");
            waveInReset(_hWaveIn);
            Cleanup(hdrSize);
            return 1;
        }
        Emit("{\"event\":\"ready\"}");

        if (!_isBg)
        {
            var done = new ManualResetEventSlim(false);
            new Thread(() =>
            {
                string line;
                while ((line = Console.ReadLine()) != null)
                {
                    if (line.Trim().ToUpperInvariant() == "STOP")
                    {
                        done.Set();
                        break;
                    }
                }
                done.Set();
            }) { IsBackground = true }.Start();

            done.Wait(TimeSpan.FromSeconds(Math.Max(2, maxSec)));
            Thread.Sleep(180); // son hece kesilmesin
            _running = false;
            waveInStop(_hWaveIn);
            waveInReset(_hWaveIn);

            List<short> copy;
            lock (_lock) copy = new List<short>(_pttSamples);

            Cleanup(hdrSize);
            if (copy.Count < (int)(SAMPLE_RATE * 0.20))
            {
                Emit("{\"ok\":false,\"error\":\"Ses algilanmadi. Mikrofona basili tutup konusun.\"}");
                return 0;
            }
            string wav = WriteWav(NormalizeAndPad(copy), "jarvis_ptt");
            Emit("{\"ok\":true,\"wav\":\"" + Esc(wav) + "\"}");
            return 0;
        }
        else
        {
            string line;
            while ((line = Console.ReadLine()) != null)
            {
                string cmd = line.Trim().ToUpperInvariant();
                if (cmd == "PAUSE")
                {
                    lock (_lock) { _paused = true; _isSpeaking = false; _speechSamples.Clear(); _preRoll.Clear(); }
                }
                else if (cmd == "RESUME")
                {
                    lock (_lock) { _paused = false; }
                }
                else if (cmd == "STOP")
                {
                    break;
                }
            }
            _running = false;
            waveInStop(_hWaveIn);
            waveInReset(_hWaveIn);
            Cleanup(hdrSize);
            return 0;
        }
    }

    private static void Cleanup(int hdrSize)
    {
        for (int i = 0; i < NUM_BUFFERS; i++)
        {
            if (_hdrPtrs[i] != IntPtr.Zero)
            {
                if (_prepared[i])
                {
                    int res = waveInUnprepareHeader(_hWaveIn, _hdrPtrs[i], hdrSize);
                    if (res != 0)
                    {
                        EmitError("Could not release a microphone buffer (Windows error " + res + ").");
                    }
                    _prepared[i] = false;
                }
                Marshal.FreeHGlobal(_hdrPtrs[i]);
                _hdrPtrs[i] = IntPtr.Zero;
            }
            if (_bufHandles[i].IsAllocated) _bufHandles[i].Free();
        }
        if (_hWaveIn != IntPtr.Zero)
        {
            int res = waveInClose(_hWaveIn);
            if (res != 0)
            {
                EmitError("Could not close the Windows microphone (error " + res + ").");
            }
            _hWaveIn = IntPtr.Zero;
        }
    }
}
"@

try {
    Add-Type -TypeDefinition $code -Language CSharp
    [WinMicEngine]::Run($Mode, $MaxSeconds) | Out-Null
}
catch {
    $message = $_.Exception.Message -replace "[`r`n]+", " "
    @{ event = "error"; ok = $false; message = $message } |
        ConvertTo-Json -Compress |
        ForEach-Object { [Console]::WriteLine($_) }
    exit 1
}
