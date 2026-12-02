"""Audio analysis: ffprobe + faster-whisper word timings (GPU if available) + librosa beats and sections. Needs the [audio] extra."""
import argparse
import json
import os
import subprocess
import numpy as np
from faster_whisper import WhisperModel


def main():
    parser = argparse.ArgumentParser(description="Analyze WAV master: ffprobe + faster-whisper + librosa beats")
    parser.add_argument("--wav", required=True, help="Path to lossless WAV audio master")
    parser.add_argument("--out", required=True, help="Path to output JSON file")
    parser.add_argument("--model", default="medium", help="faster-whisper model size (default: medium)")
    parser.add_argument("--prompt", default="", help="Optional guided lyrics prompt for Pass 2 alignment")
    parser.add_argument("--language", default="zh", help="Language code: zh (default), en, or auto (for bilingual)")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    ffprobe_out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", args.wav
    ], text=True, encoding="utf-8")
    ffprobe_data = json.loads(ffprobe_out)
    tags = ffprobe_data.get("format", {}).get("tags", {})
    embedded_lyrics = tags.get("lyrics-zho") or tags.get("lyrics-chi") or tags.get("lyrics-eng") or tags.get("lyrics") or ""

    try:
        model = WhisperModel(args.model, device="cuda", compute_type="float16")
        device_used = "cuda-float16"
    except Exception:
        model = WhisperModel(args.model, device="cpu", compute_type="int8")
        device_used = "cpu-int8"

    whisper_lang = None if args.language.strip().lower() in ("", "auto") else args.language.strip()
    detected_lang = {"code": whisper_lang or "auto"}

    def run_pass(init_prompt=None):
        segs, info = model.transcribe(
            args.wav,
            language=whisper_lang,
            word_timestamps=True,
            vad_filter=False,
            beam_size=5,
            initial_prompt=init_prompt,
        )
        if getattr(info, "language", None):
            detected_lang["code"] = info.language
        out = []
        for s in segs:
            words = [
                {"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "prob": round(w.probability, 3)}
                for w in (s.words or [])
            ]
            out.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(), "words": words})
        return out

    unconditioned = run_pass(None)
    guided_prompt = args.prompt.strip() or embedded_lyrics.strip() or None
    guided = run_pass(guided_prompt) if guided_prompt else []

    import librosa
    y, sr = librosa.load(args.wav, sr=22050, mono=True)
    duration = float(librosa.get_duration(y=y, sr=sr))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(tempo[0]) if hasattr(tempo, "__len__") else float(tempo)
    beat_times = [round(float(t), 3) for t in librosa.frames_to_time(beat_frames, sr=sr)]
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    bound_frames = librosa.segment.agglomerative(mfcc, k=10)
    bound_times = sorted([round(float(t), 3) for t in librosa.frames_to_time(bound_frames, sr=sr)])

    result = {
        "audio_file": args.wav,
        "duration_sec": float(ffprobe_data["format"]["duration"]),
        "ffprobe_audio_stream": ffprobe_data["streams"][0],
        "embedded_lyrics": embedded_lyrics,
        "asr_device": device_used,
        "language_requested": args.language,
        "language_detected": detected_lang["code"],
        "unconditioned_segments": unconditioned,
        "guided_segments": guided,
        "librosa": {
            "duration": round(duration, 3),
            "bpm": round(bpm, 2),
            "beat_count": len(beat_times),
            "beat_times": beat_times,
            "section_boundaries": bound_times,
        },
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"Analyzed {args.wav} | Duration={duration:.2f}s | BPM={bpm:.2f} | Beats={len(beat_times)}")
    for s in unconditioned:
        print(f"  [{s['start']:6.2f} - {s['end']:6.2f}] {s['text']}")


if __name__ == "__main__":
    main()
