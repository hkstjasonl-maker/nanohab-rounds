import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";

const prefersReducedMotion = () =>
  typeof window !== "undefined" &&
  window.matchMedia &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Drives the avatar mouth from a viseme timeline. Voice is opt-in; if speech is
// off we still animate a light "talking" shimmer so the loop reads as speech.
export function useSpeech(voiceOn) {
  const [viseme, setViseme] = useState(0);
  const [speaking, setSpeaking] = useState(false);
  const timers = useRef([]);
  const audioRef = useRef(null);

  const clear = useCallback(() => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
  }, []);

  useEffect(() => clear, [clear]);

  // Animate a line. Returns a promise that resolves when "speaking" ends.
  const speak = useCallback(
    async (text) => {
      clear();
      setSpeaking(true);

      if (prefersReducedMotion()) {
        // No motion: hold an open mouth briefly, then rest.
        setViseme(1);
        await new Promise((r) => (timers.current.push(setTimeout(r, 600))));
        setViseme(0);
        setSpeaking(false);
        return;
      }

      let visemes;
      try {
        const res = await api.speech(text);
        visemes = res.visemes;
        if (voiceOn && res.audioUrl) {
          audioRef.current = new Audio(res.audioUrl);
          audioRef.current.play().catch(() => {});
        }
      } catch {
        visemes = synthLocal(text);
      }

      const end = visemes.length ? visemes[visemes.length - 1].offsetMs + 120 : 400;
      visemes.forEach((v) => {
        timers.current.push(setTimeout(() => setViseme(v.visemeId), v.offsetMs));
      });
      await new Promise((r) => timers.current.push(setTimeout(r, end)));
      setViseme(0);
      setSpeaking(false);
    },
    [clear, voiceOn]
  );

  return { viseme, speaking, speak, stop: clear };
}

// Fallback timeline if the backend speech endpoint is unreachable.
function synthLocal(text) {
  const out = [];
  let t = 0;
  for (const ch of text.toLowerCase()) {
    const shape = "aend".includes(ch) ? 1 : "iou".includes(ch) ? 2 : "mbp".includes(ch) ? 4 : 6;
    out.push({ offsetMs: t, visemeId: ch === " " ? 0 : shape });
    t += 55;
  }
  out.push({ offsetMs: t, visemeId: 0 });
  return out;
}
