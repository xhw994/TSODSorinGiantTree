"""Build the Sorin Giant Tree quote sound bank without Wwise.

Clones the vanilla Play_PYRAMIDS_QUOTE chain (event, action, sound, four actor-mixers up to the root)
from the game's own Speech_Localized.bnk, gives every object a new ID, and points the sound at a
language-specific stream: <audio language folder>/<media id>.wem, encoded as Wwise IMA ADPCM.
The bank carries no speech; Chinese audio languages get the Chinese take, every other language the English one.
Writes Platforms/Windows/Audio/TsoDST_Speech.bnk, one wem per language folder, and TsoDSTBanks.ini ([InGame]).

    python tools/make_quote_bank.py [--game <Civ6 root>] [--out <mod root>] [--wav <EN 48 kHz mono wav>] [--zh-wav <ZH wav>]
"""
import argparse, os, struct, wave
import numpy as np

EVENT = "Play_SORIN_GREAT_TREE_QUOTE"            # Buildings.QuoteAudio of the wonder
BANK = "TsoDST_Speech"
INI = "TsoDSTBanks.ini"
TEMPLATE_EVENT = "Play_PYRAMIDS_QUOTE"
CODEC_ADPCM = 0x00020001                          # Wwise ADPCM codec plugin ID (vanilla streamed Vorbis is 0x00040001)
TAG = "lang"                                      # seeds the object and media IDs
LANGUAGES = ["Chinese(PRC)", "Chinese(Taiwan)", "English(US)", "French(France)", "German", "Italian", "Japanese",
             "Korean", "Polish", "Russian", "Spanish(Spain)"]       # the game's audio language folders
ZH_LANGUAGES = ("Chinese(PRC)", "Chinese(Taiwan)")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WAV = os.path.join(ROOT, ".sorin-build", "audio", "elevenlabs", "en_darren_native.wav")
ZH_WAV = os.path.join(ROOT, ".sorin-build", "audio", "elevenlabs", "zh_haoran_native_a.wav")

STEP = np.array([
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
    107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
    876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
    5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
    27086, 29794, 32767])
INDEX_STEP = np.array([-1, -1, -1, -1, 2, 4, 6, 8])


def fnv(name):
    h = 2166136261
    for c in name.lower().encode():
        h = ((h * 16777619) & 0xFFFFFFFF) ^ c
    return h


def chunks(d):
    i, out = 0, []
    while i + 8 <= len(d):
        n = struct.unpack("<I", d[i + 4:i + 8])[0]
        out.append((d[i:i + 4], d[i + 8:i + 8 + n]))
        i += 8 + n
    return out


def hirc(body):
    cnt, j, objs = struct.unpack("<I", body[:4])[0], 4, []
    for _ in range(cnt):
        t, ln = body[j], struct.unpack("<I", body[j + 1:j + 5])[0]
        objs.append((t, struct.unpack("<I", body[j + 5:j + 9])[0], body[j + 9:j + 5 + ln]))
        j += 5 + ln
    return objs


def obj(t, oid, body):
    return bytes([t]) + struct.pack("<II", len(body) + 4, oid) + body


def split_children(body, ids):
    """Actor-mixer body = node params + U32 count + child IDs; return the offset of the count."""
    for k in range(len(body) - 4, 10, -1):
        n = struct.unpack("<I", body[k:k + 4])[0]
        if 1 <= n <= 400 and k + 4 + 4 * n == len(body) and all(
                struct.unpack("<I", body[k + 4 + 4 * m:k + 8 + 4 * m])[0] in ids for m in range(n)):
            return k
    raise ValueError("no child list found")


def encode_block(x, nxt):
    """One 36-byte Wwise IMA block (mono): s16 predictor = x[0], u16 step index, 32 bytes of nibbles.
    The decoder emits the predictor plus the first 63 nibbles; every start index is tried and the
    one with the smallest squared error wins (the header index is free, nothing carries over)."""
    n = len(STEP)
    pred = np.full(n, int(x[0]), dtype=np.int64)
    idx = np.arange(n)
    err = np.zeros(n)
    nibs = np.zeros((n, 64), dtype=np.int64)
    codes = np.arange(8)
    for k, t in enumerate(list(x[1:]) + [nxt]):          # the 64th nibble is never output
        diffs = ((2 * codes[None, :] + 1) * STEP[idx][:, None]) >> 3
        want = t - pred
        m = np.abs(np.abs(want)[:, None] - diffs).argmin(axis=1)
        d = diffs[np.arange(n), m]
        neg = want < 0
        pred = np.clip(pred + np.where(neg, -d, d), -32768, 32767)
        nibs[:, k] = m | (neg.astype(np.int64) << 3)
        idx = np.clip(idx + INDEX_STEP[m], 0, n - 1)
        if k < 63:
            err += (pred - t) ** 2
    best = int(err.argmin())
    return (struct.pack("<hH", int(x[0]), best)
            + bytes(int(nibs[best, 2 * i]) | (int(nibs[best, 2 * i + 1]) << 4) for i in range(32)))


def adpcm_wem(path):
    """48 kHz mono 16-bit wav -> Wwise RIFF (fmt tag 2, 36-byte blocks, JUNK pad), as the workshop banks carry."""
    w = wave.open(path)
    assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 48000), "need 48 kHz mono 16-bit"
    s = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.int64)
    s = np.concatenate([s, np.full(-len(s) % 64, s[-1])])
    data = b"".join(encode_block(s[b:b + 64], s[b + 64] if b + 64 < len(s) else s[-1]) for b in range(0, len(s), 64))
    fmt = struct.pack("<HHIIHHHHI", 2, 1, 48000, 27000, 36, 4, 6, 0, 4)       # extra: 0 valid bits, mask 4 = centre
    body = (b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"JUNK" + struct.pack("<I", 4) + bytes(4)
            + b"data" + struct.pack("<I", len(data)) + data)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def build(template_path):
    """Return (bank bytes, info): the sound reads <language folder>/<media id>.wem, nothing is embedded."""
    event, bank_name, tag = EVENT, BANK, TAG
    ch = chunks(open(template_path, "rb").read())
    ids = {i: (t, b) for t, i, b in hirc([b for t, b in ch if t == b"HIRC"][0])}

    _, ev_b = ids[fnv(TEMPLATE_EVENT)]
    act_b = ids[struct.unpack("<I", ev_b[4:8])[0]][1]
    snd_b = ids[struct.unpack("<I", act_b[2:6])[0]][1]

    bank_id = fnv(bank_name)
    new_ev, new_act, new_snd = fnv(event), fnv("tsodst_quote_action_" + tag), fnv("tsodst_quote_sound_" + tag)
    media_id = fnv("tsodst_quote_media_" + tag) & 0x3FFFFFFF

    # the mixer chain, leaf first: parent field sits at body[7:11] (no FX, no attachment override)
    chain, cur = [], struct.unpack("<I", snd_b[21:25])[0]
    while cur in ids:
        chain.append(cur)
        cur = struct.unpack("<I", ids[cur][1][7:11])[0]
    mix_ids = [fnv("tsodst_quote_mixer%d_%s" % (n, tag)) for n in range(len(chain))]

    # Sound: stream type 1 with the language-specific bit kept from the vanilla speech sound
    out = []
    sb = bytearray(struct.pack("<IBIIB", CODEC_ADPCM, 1, media_id, 0, snd_b[13]) + snd_b[14:])
    sb[21:25] = struct.pack("<I", mix_ids[0])
    out.append(obj(2, new_snd, bytes(sb)))
    for n, old in enumerate(chain):
        b = ids[old][1]
        nb = bytearray(b[:split_children(b, ids)])
        nb[7:11] = struct.pack("<I", mix_ids[n + 1] if n + 1 < len(chain) else 0)
        out.append(obj(7, mix_ids[n], bytes(nb) + struct.pack("<II", 1, new_snd if n == 0 else mix_ids[n - 1])))
    ab = bytearray(act_b)
    ab[2:6] = struct.pack("<I", new_snd)
    ab[-4:] = struct.pack("<I", bank_id)
    out.append(obj(3, new_act, bytes(ab)))
    out.append(obj(4, new_ev, struct.pack("<II", 1, new_act)))

    hb = struct.pack("<I", len(out)) + b"".join(out)
    head = struct.pack("<II", 113, bank_id) + bytes(24)                  # 32-byte header: language 0, project 0
    bank = b"".join(t + struct.pack("<I", len(b)) + b for t, b in [(b"BKHD", head), (b"HIRC", hb)])
    return bank, dict(bank_id=bank_id, event=new_ev, media=media_id)


def check(bank):
    """Re-parse the bank and confirm every reference resolves and the chain reaches the root."""
    ch = dict((t, b) for t, b in chunks(bank))
    objs = hirc(ch[b"HIRC"])
    ids = {i: (t, b) for t, i, b in objs}
    assert len(ids) == len(objs), "duplicate IDs"
    ev = [i for t, i, b in objs if t == 4][0]
    act = struct.unpack("<I", ids[ev][1][4:8])[0]
    snd = struct.unpack("<I", ids[act][1][2:6])[0]
    assert ids[snd][0] == 2
    assert ids[snd][1][4] == 1 and ids[snd][1][13] & 1, "sound must be stream type 1, language specific"
    cur, hops = struct.unpack("<I", ids[snd][1][21:25])[0], 0
    while cur:
        t, b = ids[cur]
        k = split_children(b, ids)
        assert struct.unpack("<I", b[k:k + 4])[0] == 1
        cur, hops = struct.unpack("<I", b[7:11])[0], hops + 1
    return hops


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", default=r"D:\Games\Steam\steamapps\common\Sid Meier's Civilization VI")
    ap.add_argument("--out", default=ROOT)
    ap.add_argument("--wav", default=WAV)
    ap.add_argument("--zh-wav", default=ZH_WAV)
    a = ap.parse_args()
    audio = os.path.join(a.out, "Platforms", "Windows", "Audio")
    template = os.path.join(a.game, "Base", "Platforms", "Windows", "audio", "English(US)", "Speech_Localized.bnk")

    os.makedirs(audio, exist_ok=True)
    bank, info = build(template)
    hops = check(bank)
    open(os.path.join(audio, BANK + ".bnk"), "wb").write(bank)
    wems = {a.wav: adpcm_wem(a.wav), a.zh_wav: adpcm_wem(a.zh_wav)}
    for lang in LANGUAGES:
        os.makedirs(os.path.join(audio, lang), exist_ok=True)
        open(os.path.join(audio, lang, "%d.wem" % info["media"]), "wb").write(
            wems[a.zh_wav if lang in ZH_LANGUAGES else a.wav])
    print("%s.bnk  %d bytes  event 0x%08x  bank 0x%08x  media %d  mixers %d  + %d language wems"
          % (BANK, len(bank), info["event"], info["bank_id"], info["media"], hops, len(LANGUAGES)))

    ini = (";\r\n; Civilization 6 Banks.ini for Sorin Giant Tree\r\n;\r\n; Sections are defined like so:\r\n"
           "; Global = banks always resident\r\n; Menu = banks loaded only during main menu\r\n"
           "; InGame = banks loaded during gameplay, either 2D or 3D mode\r\n"
           "; 2D = banks loaded only during 2D mode gameplay\r\n; 3D = banks loaded only during 3D mode gameplay\r\n"
           "; FMV = banks loaded only during the intro (and outro?) FMV\r\n;\r\n\r\n"
           "[Global]\r\n\r\n[Menu]\r\n\r\n[InGame]\r\n%s\r\n\r\n[2D]\r\n\r\n[3D]\r\n\r\n[FMV]\r\n"
           % (BANK + ".bnk"))
    open(os.path.join(audio, INI), "wb").write(ini.encode("ascii"))
    print("wrote", INI)


if __name__ == "__main__":
    main()
