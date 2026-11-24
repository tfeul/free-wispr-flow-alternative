"""Measure dictation accuracy and compare model settings on YOUR voice.

  python tools/accuracy_test.py record     read the sentences aloud (saved to tools/recordings/)
  python tools/accuracy_test.py run        transcribe the recordings with several settings, print word error rate
  python tools/accuracy_test.py run --configs small.en:1 medium.en:5

A config is  model:beam_size[:hot]  - add ":hot" to also pass the hard words as hotwords.
The same recordings are reused for every config, so the comparison is fair.
"""
import argparse
import re
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
REC = Path(__file__).resolve().parent / "recordings"
RATE = 16000

# Hard on purpose: names, numbers, acronyms, jargon, homophones, long words.
SENTENCES = [
    "Please schedule the quarterly review with Priya Raghunathan for Thursday, October twenty three, at 2:45 p.m.",
    "The patient was prescribed amoxicillin, five hundred milligrams, three times a day for ten days.",
    "We deployed the Kubernetes cluster on AWS and the PostgreSQL database keeps timing out under load.",
    "Their policy says you're allowed to bring your own laptop, but it's there responsibility to keep it secure.",
    "I'd like to order a cappuccino, two croissants, and a gluten free quiche Lorraine.",
    "The CEO announced that revenue grew twelve point four percent, reaching three point eight million dollars.",
    "Can you send the API documentation to Siobhan and cc Jean-Luc before nine a.m. tomorrow?",
    "Use a for loop to iterate over the dictionary, then call JSON dot dumps on the result.",
    "She sells seashells by the seashore, and the shells she sells are surely seashells.",
    "Unfortunately the pharmaceutical company's acquisition was delayed by antitrust regulators in Luxembourg.",
    "Hey, um, can you remind me to call my mom at six thirty and pick up the dry cleaning?",
    "The Wi-Fi password is capital K, seven, lowercase x, nine, and the router is a TP-Link Archer.",
]
HOTWORDS = ("Priya Raghunathan Siobhan Jean-Luc amoxicillin Kubernetes PostgreSQL AWS API JSON "
            "TP-Link Archer cappuccino quiche Lorraine Luxembourg")

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _num_words(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _num_words(n % 100))
    return str(n)


def normalize(text: str) -> list[str]:
    t = text.lower().replace("a.m.", "am").replace("p.m.", "pm")
    t = re.sub(r"(\d+):(\d\d)", lambda m: f"{_num_words(int(m[1]))} {_num_words(int(m[2]))}", t)
    t = re.sub(r"\d+", lambda m: _num_words(int(m[0])), t)
    t = t.replace("%", " percent").replace("$", " dollars ")
    t = re.sub(r"[^a-z' ]+", " ", t.replace("-", " "))
    return t.split()


def wer(ref: list[str], hyp: list[str]):
    d = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, h in enumerate(hyp, 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r != h))
            prev, d[j] = d[j], cur
    return d[-1]


def save_wav(path, audio):
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def load_wav(path):
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def record():
    import sounddevice as sd
    from flowlocal import config, recorder
    config.load()
    REC.mkdir(exist_ok=True)
    print("Read each sentence out loud the way you normally dictate (natural pace).\n"
          "Press Enter, speak, press Enter again. Type r + Enter at the first prompt to redo, s to skip.\n")
    for i, s in enumerate(SENTENCES, 1):
        path = REC / f"{i:02d}.wav"
        while True:
            print(f"[{i}/{len(SENTENCES)}] {s}")
            a = input("   Enter to start (s = skip) > ").strip().lower()
            if a == "s":
                break
            rec = recorder.Recorder()
            rec.start()
            input("   recording... Enter to stop > ")
            audio = rec.stop()
            print(f"   {len(audio) / RATE:.1f}s, peak {float(np.abs(audio).max()):.2f}")
            if input("   keep? (Enter = yes, r = redo) > ").strip().lower() != "r":
                save_wav(path, audio)
                break
        print()
    print("Saved. Now run:  python tools/accuracy_test.py run")


def run(configs):
    from faster_whisper import WhisperModel
    from flowlocal import stt
    files = sorted(REC.glob("*.wav"))
    if not files:
        sys.exit("No recordings. Run:  python tools/accuracy_test.py record")
    clips = [(int(f.stem), load_wav(f)) for f in files]
    use_gpu = stt._cuda_usable()
    if use_gpu:
        stt._add_cuda_dlls()
    summary = []
    for cfg in configs:
        parts = cfg.split(":")
        name, beam, hot = parts[0], int(parts[1]) if len(parts) > 1 else 1, "hot" in parts[2:]
        print(f"\n=== {cfg}   (first use of a model downloads it) ===")
        try:
            try:
                model = WhisperModel(name, device="cuda" if use_gpu else "cpu",
                                     compute_type="float16" if use_gpu else "int8")
                list(model.transcribe(np.zeros(16000, np.float32))[0])
            except Exception:
                model = WhisperModel(name, device="cpu", compute_type="int8")
        except Exception as e:
            print(f"   cannot load: {e}")
            continue
        errs = words = 0
        secs = 0.0
        for idx, audio in clips:
            ref = normalize(SENTENCES[idx - 1])
            t0 = time.monotonic()
            segs, _ = model.transcribe(
                stt.normalize(audio), language="en", beam_size=beam, vad_filter=True,
                vad_parameters={"threshold": 0.25}, hotwords=HOTWORDS if hot else None)
            text = "".join(s.text for s in segs).strip()
            secs += time.monotonic() - t0
            hyp = normalize(text)
            e = wer(ref, hyp)
            errs += e; words += len(ref)
            flag = "ok " if e == 0 else f"{e:>2} "
            print(f"  {idx:02d} {flag} {text}")
        w = 100 * errs / max(words, 1)
        summary.append((cfg, w, secs / len(clips)))
        print(f"  -> word error rate {w:.1f}%  (accuracy {100 - w:.1f}%), {secs / len(clips):.2f}s per clip")
    print("\n=== summary ===")
    for cfg, w, s in sorted(summary, key=lambda x: x[1]):
        print(f"  {cfg:<28} accuracy {100 - w:5.1f}%   {s:.2f}s/clip")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["record", "run"])
    ap.add_argument("--configs", nargs="+",
                    default=["small.en:1", "small.en:5", "small.en:5:hot", "medium.en:5", "large-v3-turbo:5"])
    a = ap.parse_args()
    record() if a.mode == "record" else run(a.configs)
