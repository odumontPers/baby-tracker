import type { Day } from "./api";
import { MoodGrid, type Tracked } from "./moods";

interface Props {
  day: Day;
  ml: string;
  setMl: (v: string) => void;
  /** null means "now" */
  at: string | null;
  setAt: (v: string | null) => void;
  fmtTime: (at: number) => string;
  onAdd: () => void;
  onMood: (m: Tracked) => void;
}

export const digits = (v: string) => v.replace(/\D/g, "").slice(0, 3);

export function Enter({ day, ml, setMl, at, setAt, fmtTime, onAdd, onMood }: Props) {
  const amount = Number(ml) || 0;
  const step = (d: number) => setMl(String(Math.min(990, Math.max(0, amount + d))));
  return (
    <section className="screen" id="enter">
      <div className="field">
        <header>
          <h1>Food</h1>
          {at === null ? (
            <button type="button" className="chip" onClick={() => setAt(fmtTime(day.now))}>
              Now, {fmtTime(day.now)}
            </button>
          ) : (
            <div className="row">
              <input type="time" className="chip solid" aria-label="Time to log at" value={at} onChange={(e) => setAt(e.target.value)} />
              <button type="button" className="chip" onClick={() => setAt(null)}>Now</button>
            </div>
          )}
        </header>
        <div className="amount">
          <button type="button" className="round" aria-label="10 ml less" onClick={() => step(-10)}>−</button>
          <label>
            <input type="text" inputMode="numeric" aria-label="Millilitres" value={ml} onChange={(e) => setMl(digits(e.target.value))} />
            <span>ml</span>
          </label>
          <button type="button" className="round" aria-label="10 ml more" onClick={() => step(10)}>+</button>
        </div>
        <button type="button" className="primary" disabled={!amount} onClick={onAdd}>
          Add {amount} ml{at ? ` at ${at}` : ""}
        </button>
      </div>
      <div className="body grow">
        <header>
          <h2>Mood</h2>
          <span className="soft">
            {at ? `Starts at ${at}` : day.current ? `Since ${fmtTime(day.current.at)}` : "Nothing running"}
          </span>
        </header>
        <MoodGrid active={day.current?.mood ?? null} onPick={onMood} />
      </div>
    </section>
  );
}
