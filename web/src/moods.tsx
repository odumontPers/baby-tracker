import type { Mood } from "./api";

export type Tracked = Exclude<Mood, "none">;

interface Style {
  id: Tracked;
  label: string;
  eyes: string;
  mouth: string;
  tears?: string;
  solid?: boolean;
}

/** Colours live in index.css (`[data-mood]`), where night mode can dim them. */
export const MOODS: Style[] = [
  { id: "sleeping", label: "Sleeping", eyes: "M11 22q4.5 4 9 0M28 22q4.5 4 9 0", mouth: "M21 32h6" },
  { id: "happy", label: "Awake, happy", eyes: "M16 19v3M32 19v3", mouth: "M15 28q9 10 18 0" },
  { id: "restless", label: "Awake, restless", eyes: "M12 15l7 2M36 15l-7 2M16 22v2M32 22v2", mouth: "M15 33q3-4 6 0t6 0t6 0" },
  { id: "crying", label: "Awake, crying", eyes: "M11 20q4.5-4 9 0M28 20q4.5-4 9 0", mouth: "M17 36q7-9 14 0", tears: "M35 24q-4 6 0 7q4-1 0-7z" },
  { id: "inconsolable", label: "Inconsolable", eyes: "M13 15l6 4l-6 4M35 15l-6 4l6 4", mouth: "M16 37q8-17 16 0z", solid: true, tears: "M12 27q-4 6 0 7q4-1 0-7zM36 27q-4 6 0 7q4-1 0-7z" },
  { id: "feeding", label: "Feeding", eyes: "M18 20h12v15a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3zM17 20v-4h14v4", mouth: "M21 16q0-7 3-7t3 7M18 27h5M18 32h5" },
];

export const moodStyle = (id: Mood) => MOODS.find((m) => m.id === id)!;

export function Face({ mood, size }: { mood: Tracked; size: number }) {
  const m = moodStyle(mood);
  return (
    <svg className="face" width={size} height={size} viewBox="0 0 48 48" aria-hidden="true" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <circle className="disc" cx="24" cy="24" r="23" />
      <path className="ink" d={m.eyes} strokeWidth="2.6" />
      <path className={m.solid ? "ink solid" : "ink"} d={m.mouth} strokeWidth="2.6" />
      {m.tears && <path className="tears" d={m.tears} />}
    </svg>
  );
}

export function MoodGrid({ active, onPick, small }: { active: Mood | null; onPick: (m: Tracked) => void; small?: boolean }) {
  return (
    <div className={small ? "moods small" : "moods"}>
      {MOODS.map((m) => (
        <button key={m.id} type="button" data-mood={m.id} aria-pressed={active === m.id} onClick={() => onPick(m.id)}>
          <Face mood={m.id} size={small ? 44 : 66} />
          <span>{m.label}</span>
        </button>
      ))}
    </div>
  );
}
