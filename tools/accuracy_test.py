"""Measure dictation accuracy and compare model settings on YOUR voice.

  python tools/accuracy_test.py record     read the sentences aloud (saved to tools/recordings/)
  python tools/accuracy_test.py run        transcribe the recordings with several settings
  python tools/accuracy_test.py run --configs small.en:5 medium.en:5

A config is  model:beam_size[:hot]. ":hot" passes the test's own hard words as vocabulary, which
shows what the vocabulary setting can do, not baseline accuracy.
  --stress          also test quiet, loud, noisy and fast versions of your recordings
  --style whisper   record or test a separate set (whisper, mumble, fast ...)
  --device cpu      measure speed on a PC without an NVIDIA GPU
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
    "Their policy says you're allowed to bring your own laptop, but it's their responsibility to keep it secure.",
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

# Other correct ways to write a sentence (formatting only, not mistakes).
ALTERNATES = {12: ["The Wi-Fi password is K7x9 and the router is a TP-Link Archer."]}

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
CONTRACTIONS = {"i'd": "i would", "i'm": "i am", "it's": "it is", "you're": "you are",
                "they're": "they are", "that's": "that is", "don't": "do not", "i'll": "i will"}
UNITS = {"g": "grams", "mg": "milligrams"}
VARIANTS = ["normal", "quiet", "very-quiet", "loud", "noisy", "fast"]


def _words_to_digits(tokens):
    out, i = [], 0
    while i < len(tokens):
        w = tokens[i]
        if w in TENS:
            n = 20 + 10 * TENS.index(w)
            if i + 1 < len(tokens) and tokens[i + 1] in ONES[1:10]:
                n += ONES.index(tokens[i + 1])
                i += 1
            out.append(str(n))
        elif w in ONES:
            out.append(str(ONES.index(w)))
        elif w == "hundred" and out and out[-1].isdigit():
            out[-1] = str(int(out[-1]) * 100)
        else:
            out.append(w)
        i += 1
    return out


def normalize(text: str) -> list[str]:
    """Canonical word list, applied to both sides, so only real mishearings count."""
    t = text.lower().replace("’", "'").replace("a.m.", "am").replace("p.m.", "pm")
    t = re.sub(r"\b(\d{1,2})[.:](\d\d)(?=\s*[ap]m)", r"\1\2", t)      # 2.45pm -> 245 pm
    t = re.sub(r"\$(\d+(?:\.\d+)?)(\s+(?:thousand|million|billion))?", r"\1\2 dollars", t)
    t = re.sub(r"(\d)\.(\d)", r"\1 point \2", t)                      # 12.4
    t = re.sub(r"([a-z])\.([a-z])", r"\1 dot \2", t)                  # json.dumps
    t = t.replace("%", " percent").replace("wi-fi", "wifi").replace("wi fi", "wifi")
    t = re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)", " ", t)          # 500g, k7x9
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    words = " ".join(CONTRACTIONS.get(w, w) for w in t.split()).split()
    out = []
    for w in _words_to_digits(words):
        if out and w in UNITS and out[-1].isdigit():
            w = UNITS[w]
        if out and w.isdigit() and out[-1].isdigit():
            out[-1] += w                                              # "6 30" == "630"
        else:
            out.append(w)
    return out


def wer(ref: list[str], hyp: list[str]):
    """Word-level edit distance."""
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
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def load_wav(path):
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def variant(audio, name):
    """Simulate harder listening conditions from the same recording."""
    if name == "normal":
        return audio
    if name in ("quiet", "very-quiet"):
        a = audio * (0.03 if name == "quiet" else 0.008)
    elif name == "loud":          # overdriven mic, clipping
        a = audio * 10
    elif name == "noisy":         # white noise 10 dB below the speech
        rms = float(np.sqrt(np.mean(audio ** 2)))
        a = audio + np.random.default_rng(0).normal(0, rms * 10 ** (-10 / 20), len(audio))
    else:                         # fast: 25% quicker (also raises pitch a little)
        a = np.interp(np.arange(0, len(audio), 1.25), np.arange(len(audio)), audio)
    return (np.round(np.clip(a, -1, 1) * 32767) / 32767).astype(np.float32)  # 16-bit like a mic


def record(folder):
    from flowlocal import config, recorder
    config.load()
    folder.mkdir(parents=True, exist_ok=True)
    print("Read each sentence out loud. Press Enter, speak, press Enter again.\n"
          "At the first prompt type s + Enter to skip.\n")
    for i, s in enumerate(SENTENCES, 1):
        path = folder / f"{i:02d}.wav"
        while True:
            print(f"[{i}/{len(SENTENCES)}] {s}")
            if input("   Enter to start (s = skip) > ").strip().lower() == "s":
                break
            rec = recorder.Recorder()
            rec.start()
            input("   recording... Enter to stop > ")
            audio = rec.stop()
            peak = float(np.abs(audio).max()) if len(audio) else 0.0
            print(f"   {len(audio) / RATE:.1f}s, peak {peak:.2f}")
            if input("   keep? (Enter = yes, r = redo) > ").strip().lower() != "r":
                save_wav(path, audio)
                break
        print()
    print("Saved.")


def run(folder, configs, variants, device, verbose):
    from faster_whisper import WhisperModel
    from flowlocal import config, stt
    files = sorted(folder.glob("*.wav"))
    if not files:
        sys.exit("No recordings. Run:  python tools/accuracy_test.py record")
    clips = [(int(f.stem), load_wav(f)) for f in files]
    use_gpu = device == "cuda" or (device == "auto" and stt._cuda_usable())
    if use_gpu:
        stt._add_cuda_dlls()
    dev, ctype = ("cuda", "float16") if use_gpu else ("cpu", "int8")
    print(f"{len(clips)} clips on {dev}")
    summary = []
    for spec in configs:
        parts = spec.split(":")
        name, beam = parts[0], int(parts[1]) if len(parts) > 1 else 5
        cfg = dict(config.DEFAULTS, beam_size=beam,
                   vocabulary=HOTWORDS if "hot" in parts[2:] else "")
        try:
            model = WhisperModel(name, device=dev, compute_type=ctype)
            list(model.transcribe(np.zeros(16000, np.float32))[0])  # warm up
        except Exception as e:
            print(f"{spec}: cannot load: {e}")
            continue
        scores, secs, n = {}, 0.0, 0
        for v in variants:
            errs = words = 0
            for idx, audio in clips:
                sound = variant(audio, v)
                t0 = time.monotonic()
                segs, _ = model.transcribe(stt.normalize(sound), **stt.decode_args(cfg))
                text = "".join(s.text for s in segs).strip()
                secs += time.monotonic() - t0
                n += 1
                hyp = normalize(text)
                refs = [normalize(r) for r in [SENTENCES[idx - 1]] + ALTERNATES.get(idx, [])]
                e, ref = min(((wer(r, hyp), r) for r in refs), key=lambda x: x[0])
                errs += e
                words += len(ref)
                if verbose and v == "normal" and e:
                    print(f"  {spec} {idx:02d} ({e}) {text}")
            scores[v] = 100 - 100 * errs / max(words, 1)
            print(f"  {spec:<22} {v:<11} {scores[v]:5.1f}%  ({errs} wrong of {words})", flush=True)
        summary.append((spec, scores, secs / n))
    print("\n=== summary: word accuracy ===")
    print(f"{'setting':<22}" + "".join(f"{v:>11}" for v in variants) + f"{'average':>9}{'sec/clip':>10}")
    for spec, sc, s in summary:
        print(f"{spec:<22}" + "".join(f"{sc[v]:>10.1f}%" for v in variants)
              + f"{sum(sc.values()) / len(sc):>8.1f}%{s:>10.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["record", "run"])
    ap.add_argument("--configs", nargs="+",
                    default=["small.en:1", "small.en:5", "medium.en:5", "large-v3-turbo:5"])
    ap.add_argument("--style", default="", help="record/test a separate set, e.g. whisper, mumble, fast")
    ap.add_argument("--stress", action="store_true", help="test all simulated conditions")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--verbose", action="store_true", help="show sentences with mistakes")
    a = ap.parse_args()
    folder = REC / a.style if a.style else REC
    if a.mode == "record":
        record(folder)
    else:
        run(folder, a.configs, VARIANTS if a.stress else ["normal"], a.device,
            a.verbose or not a.stress)
