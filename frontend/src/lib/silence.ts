/** How often the microphone's level is read. */
const TICK_MS = 100;
/** A microphone opens with a few empty or clicking frames: they are no room. */
const WARM_UP_MS = 300;
/** The quietest level (RMS, 0 to 1) that can be a voice, in a silent room. */
const MIN_VOICE = 0.01;
/** A voice is this much louder than the quietest moment heard so far. */
const OVER_ROOM = 2.5;
/** Louder than this is no room but somebody already talking. */
const LOUDEST_ROOM = 0.04;

/**
 * Calls `onSilence` once, when somebody has spoken and then been quiet for
 * `seconds`. Before the first word nothing counts, so thinking is free. Returns
 * the function that stops listening.
 *
 * Without Web Audio, or while the browser keeps it suspended, it hears nothing
 * and never fires: the tap and the time limit still end the recording.
 */
export function onceSilent(stream: MediaStream, seconds: number, onSilence: () => void): () => void {
  if (typeof AudioContext === "undefined") return () => undefined;
  const audio = new AudioContext();
  void audio.resume().catch(() => undefined);
  const analyser = audio.createAnalyser();
  audio.createMediaStreamSource(stream).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);

  let elapsed = 0;
  let room = LOUDEST_ROOM;
  const levels: number[] = [];
  const needed = Math.ceil((seconds * 1000) / TICK_MS);

  const timer = setInterval(() => {
    elapsed += TICK_MS;
    if (elapsed <= WARM_UP_MS) return;
    analyser.getFloatTimeDomainData(samples);
    const level = Math.sqrt(samples.reduce((sum, s) => sum + s * s, 0) / samples.length);
    room = Math.min(room, level);
    levels.push(level);
    // Every level is judged again with what is known of the room by now: to
    // somebody who speaks at once, the first pause is what shows it.
    const voice = Math.max(MIN_VOICE, room * OVER_ROOM);
    const isVoice = (heard: number) => heard > voice;
    if (!levels.some(isVoice) || levels.slice(-needed).some(isVoice)) return;
    stop();
    onSilence();
  }, TICK_MS);

  const stop = () => {
    clearInterval(timer);
    if (audio.state !== "closed") void audio.close().catch(() => undefined);
  };
  return stop;
}
