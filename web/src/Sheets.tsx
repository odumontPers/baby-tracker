import { useEffect, useState, type ReactNode } from "react";
import { exportUrl, type Feed, type Mood, type MoodSpan } from "./api";
import { digits } from "./Enter";
import { MoodGrid, moodStyle } from "./moods";
import { addDays } from "./time";

function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="overlay">
      <button type="button" className="scrim" aria-label="Close" onClick={onClose} />
      <div className="sheet" role="dialog" aria-modal="true" aria-label={title}>
        <header>
          <h2>{title}</h2>
          <button type="button" className="chip" onClick={onClose}>Cancel</button>
        </header>
        {children}
      </div>
    </div>
  );
}

interface EditProps {
  fmtTime: (at: number) => string;
  onClose: () => void;
}

export function AddFeedSheet({ amount, at, onAdd, onClose }: {
  amount: number;
  at: string | null;
  onAdd: (minutes: number) => void;
  onClose: () => void;
}) {
  const [minutes, setMinutes] = useState("15");
  const value = Number(minutes) || 0;
  const set = (n: number) => setMinutes(String(Math.min(180, Math.max(1, n))));
  return (
    <Sheet title="How long did the feed take?" onClose={onClose}>
      <p className="soft">{amount} ml{at ? ` at ${at}` : " now"}</p>
      <div className="dial">
        <button type="button" className="round" aria-label="5 minutes less" onClick={() => set(value - 5)}>−</button>
        <label>
          <input
            type="text"
            inputMode="numeric"
            aria-label="Minutes"
            value={minutes}
            onChange={(e) => setMinutes(e.target.value.replace(/\D/g, "").slice(0, 3))}
          />
          <span>min</span>
        </label>
        <button type="button" className="round" aria-label="5 minutes more" onClick={() => set(value + 5)}>+</button>
      </div>
      <div className="presets">
        {[5, 10, 15, 20, 30].map((m) => (
          <button key={m} type="button" className="chip" aria-pressed={value === m} onClick={() => set(m)}>
            {m}
          </button>
        ))}
      </div>
      <div className="actions">
        <button type="button" className="secondary" onClick={() => onAdd(0)}>Skip</button>
        <button type="button" className="primary" disabled={!value || value > 180} onClick={() => onAdd(value)}>Add feed</button>
      </div>
    </Sheet>
  );
}

export function FeedSheet({ feed, fmtTime, onClose, onSave, onDelete }: EditProps & {
  feed: Feed;
  onSave: (patch: { ml?: number; time?: string }) => void;
  onDelete: () => void;
}) {
  const [ml, setMl] = useState(String(feed.ml));
  const [time, setTime] = useState(fmtTime(feed.at));
  // Only changed fields are sent, so an untouched value can't overwrite the other phone's edit.
  const save = () =>
    onSave({
      ...(Number(ml) !== feed.ml && { ml: Number(ml) }),
      ...(time !== fmtTime(feed.at) && { time }),
    });
  return (
    <Sheet title="Edit food" onClose={onClose}>
      <label className="input-row">Millilitres
        <input type="text" inputMode="numeric" value={ml} onChange={(e) => setMl(digits(e.target.value))} />
      </label>
      <label className="input-row">Given at
        <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
      </label>
      <p className="soft">The daily total updates when you save.</p>
      <div className="actions">
        <button type="button" className="danger" onClick={onDelete}>Delete</button>
        <button type="button" className="primary" disabled={!Number(ml) || !time} onClick={save}>Save</button>
      </div>
    </Sheet>
  );
}

export function MoodSheet({ entry, fmtTime, onClose, onSave, onDelete }: EditProps & {
  entry: MoodSpan;
  onSave: (patch: { mood?: Mood; time?: string }) => void;
  onDelete: () => void;
}) {
  const [mood, setMood] = useState<Mood>(entry.mood);
  const [time, setTime] = useState(fmtTime(entry.at));
  const save = () =>
    onSave({
      ...(mood !== entry.mood && { mood }),
      ...(time !== fmtTime(entry.at) && { time }),
    });
  return (
    <Sheet title="Edit mood" onClose={onClose}>
      <MoodGrid active={mood} onPick={setMood} small />
      <label className="input-row">Started at
        <input type="time" value={time} onChange={(e) => setTime(e.target.value)} />
      </label>
      <p className="soft">
        {entry.until === null ? "Still going." : `Ends at ${fmtTime(entry.until)}.`}
        {mood !== "none" && mood !== entry.mood ? ` Changes to ${moodStyle(mood).label.toLowerCase()}.` : ""}
      </p>
      <div className="actions">
        <button type="button" className="danger" onClick={onDelete}>Delete</button>
        <button type="button" className="primary" disabled={!time} onClick={save}>Save</button>
      </div>
    </Sheet>
  );
}

export function ExportSheet({ today, onClose }: { today: string; onClose: () => void }) {
  const [first, setFirst] = useState(addDays(today, -1));
  const [last, setLast] = useState(today);
  const [csv, setCsv] = useState<string | null>(null);
  const valid = Boolean(first && last && first <= last);

  useEffect(() => {
    setCsv(null);
    if (!valid) return;
    const abort = new AbortController();
    fetch(exportUrl(first, last), { signal: abort.signal })
      .then((r) => (r.ok ? r.text() : null))
      .then(setCsv)
      .catch(() => {});
    return () => abort.abort();
  }, [first, last, valid]);

  const rows = csv?.trim().split("\n") ?? [];
  const count = (type: string) => rows.filter((r) => r.startsWith(`${type},`)).length;

  return (
    <Sheet title="Export" onClose={onClose}>
      <div className="two">
        <label>From<input type="date" value={first} max={today} onChange={(e) => setFirst(e.target.value)} /></label>
        <label>To<input type="date" value={last} max={today} onChange={(e) => setLast(e.target.value)} /></label>
      </div>
      <div className="preview">
        <strong>{!valid ? "'To' is before 'From'" : csv === null ? "Loading…" : `${count("food")} feeds and ${count("mood")} moods`}</strong>
        <pre>{rows.slice(0, 5).join("\n") + (rows.length > 5 ? "\n…" : "")}</pre>
      </div>
      {valid && <a className="primary" href={exportUrl(first, last)} download>Download CSV</a>}
    </Sheet>
  );
}
