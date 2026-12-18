# Environments and voices

A theme puts the [polymeter interlock](polymeter-interlock.md) in a place (rain, a jungle, a city
street) and can add a voice above it (a choir, a soft solo singer, whispers). Everything is
synthesized in `scripts/textures.py` and `scripts/voices.py`: no samples, no recordings, no words.

## Environments

An environment is a scene built from parts with their own timing, so it never sounds looped:

| Part | How it's made | Timing |
|---|---|---|
| rain | pink-noise hiss + thousands of tiny pitched droplets + occasional big drops on leaves | droplets at random (Poisson) times, intensity drifts slowly |
| thunder | low brown noise with 2–4 rolls in each strike | every 70–160 s |
| waves | low and high noise bands; the high band only at the crest | a swell every 7–12 s |
| wind | two noise bands with their own gusts, plus a faint whistle that drifts | gusts over 6–9 s |
| insects | crickets: pulse-chirps on a 4–5 kHz tone; cicadas: buzzing swells over 10–20 s | each insect keeps its own rate |
| birds | a few *individuals*, each with one song type (whistle, chirp run, trill, whoop, two-note call), a pitch and a place | sing at random times, often repeat themselves |
| frogs | low pulsed croaks in groups, and a chorus of high peeps | croakers every 3–15 s, peepers on and off |
| city | traffic bed, cars passing across the stereo field with a pitch drop, horns, far sirens, metal clatter, a crowd murmur | cars ~0.2/s, horns ~0.05/s, sirens every few minutes |

Scenes: `rain`, `rainforest`, `jungle`, `night`, `wind`, `ocean`, `city`, `city_chaos`, `city_rain`.

Rules:

- **Fixed individuals, random times.** A listener's ear accepts randomness in *when* things happen,
  but notices if every bird sounds different. A small cast of birds, each with its own song and
  place, sounds like a real place.
- **Rare events carry a lot.** One horn or one thunder roll every minute or two adds more interest
  than doubling the rain. This is the main knob for [entertainment level](entertainment-level.md).
- **The environment owns the edges.** A theme opens with the place alone, the music grows in it,
  and the place is what's left at the end.

## Voices

A voice is a glottal source (a soft saw with vibrato that arrives late, slow pitch drift and breath
noise) through five formant filters for a vowel (a, e, i, o, u; soprano, alto or tenor tables).

| Style | What it does | Where |
|---|---|---|
| `choir` | 3 chord tones from the current harmony, 3 detuned singers each, slow attack, held for the window | atmospheric, distant choirs |
| `solo` | a short phrase of 3 notes, each lasting whole cycles, gliding between chord tones | soft vocals over a busy scene |
| `whisper` | the solo phrase on noise only: breath shaped into vowels | night, very close and quiet |
| murmur | many speech-like voices with random vowels and falling pitch, far away (part of `city`) | a crowd that never says anything |

Rules:

- **Voices sing chord tones of the current window**, in a range picked per preset, and phrases
  start and last on whole cycles. The voice stays on the polymeter like everything else.
- **Vowels, never words.** It keeps the voice an instrument and avoids drawing attention.
- **Reverb is part of the voice.** Choirs sit in rooms near 0.97 with 60–70% wet; a solo over a city
  is drier (0.85, 40%) so it's not lost in the traffic.

## Theme form

| Position | Change |
|---|---|
| start | the environment alone |
| 5% / 10% / 15% | bed, then anchor, then the interlock and percussion |
| 25% | voice, sparkle and air |
| 48% | the music thins and the voice rests: the place comes forward |
| 58% | everything back |
| 82% | voice, sparkle and percussion leave |
| 90% | anchor and interlock leave; it ends as it began |

Like the beatless form, every change is snapped to a realignment and crossfaded over one.

## Soft percussion

`perc` adds a shaker on the 16-step grid (accent pattern over 4 steps) and log drums on cycle slots
(root and fifth of the window). It's the softest way to add pulse without a kick.
