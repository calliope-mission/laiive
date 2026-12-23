---
status: active
step: urgent-product-fix
next: owner tries it on a phone and in a noisy room, then release
---
# Voice sends itself

Owner, 2026-12-23: the mic stops by itself after 1 second, the audio is transcribed and the text
is sent without a tap. The reader sees the transcript as their message in the chat, and corrects
it there with a next message if it is wrong.

## Steps
- [x] 1. The recording ends after 1 second of silence, once a voice was heard
      (`frontend/src/lib/silence.ts`). A tap still ends it, and so do the 60 seconds.
- [x] 2. In the chat the transcript is sent at once. A typed draft goes in front of it. If a
      reply is streaming by then, the text waits in the field instead of being lost.
- [ ] 3. Owner check on a phone and in a noisy room.

## Decisions
- "After 1 second" is read as one second of silence, not a recording of one second.
- Cost: a pause of a second in the middle of a sentence sends the first half.
- The level that counts as a voice follows the room: 2.5 times the quietest moment heard.
  Measured on three synthetic phrases (0.7 to 5.7 s) at 16 mixes of volume, noise and start: it
  stops 0.4 to 1 s after the voice, except where the noise is nearly as loud as the voice (0.03
  against 0.04). There it may never stop by itself (the tap and the 60 seconds remain) or cut a
  long phrase short. No real voice or phone was measured.
- The promoter's submit page keeps its two taps (owner, 2026-12-23): full control matters more
  there, where a note is long, has pauses and becomes an event.
