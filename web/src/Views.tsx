import type { Day, Feed, MoodSpan } from "./api";
import { Face, MOODS, moodStyle, type Tracked } from "./moods";
import { addDays, dayName, duration } from "./time";

interface Nav {
  day: Day;
  fmtTime: (at: number) => string;
  setDate: (date: string | null) => void;
}

function DayButtons({ day, setDate }: Nav) {
  const go = (n: number) => {
    const next = addDays(day.date, n);
    setDate(next >= day.today ? null : next);
  };
  return (
    <>
      <button type="button" className="round small" aria-label="Previous day" onClick={() => go(-1)}>‹</button>
      <button type="button" className="round small" aria-label="Next day" disabled={day.date === day.today} onClick={() => go(1)}>›</button>
    </>
  );
}

export function Food({ onEdit, ...nav }: Nav & { onEdit: (f: Feed) => void }) {
  const { day, fmtTime } = nav;
  const total = day.feeds.reduce((n, f) => n + f.ml, 0);
  const full = Math.max(160, ...day.feeds.map((f) => f.ml));
  const last = day.feeds.at(-1);
  return (
    <section className="screen" id="food">
      <div className="field flat">
        <header>
          <h2>{dayName(day.date, day.today)}</h2>
          <div className="row"><DayButtons {...nav} /></div>
        </header>
        <div>
          <div className="total"><span data-testid="total">{total}</span><small>ml</small></div>
          <div>{last ? `${day.feeds.length} ${day.feeds.length === 1 ? "feed" : "feeds"}, last at ${fmtTime(last.at)}` : "No feeds yet"}</div>
        </div>
        <div className="bottles">
          {day.feeds.map((f) => (
            <button key={f.id} type="button" aria-label={`Edit ${f.ml} ml at ${fmtTime(f.at)}`} onClick={() => onEdit(f)}>
              <i className="teat" />
              <i className="cap" />
              <i className="glass"><i style={{ height: `${(f.ml / full) * 100}%` }} /></i>
              <b>{f.ml}</b>
              <small>{fmtTime(f.at)}</small>
            </button>
          ))}
        </div>
      </div>
      <div className="body">
        {[...day.feeds].reverse().map((f) => (
          <button key={f.id} type="button" className="line" onClick={() => onEdit(f)}>
            <span className="soft when">{fmtTime(f.at)}</span>
            <strong>{f.ml} ml</strong>
            <span className="soft">Edit</span>
          </button>
        ))}
      </div>
    </section>
  );
}

export function Moods({ onEdit, onExport, ...nav }: Nav & { onEdit: (m: MoodSpan) => void; onExport: () => void }) {
  const { day, fmtTime } = nav;
  const isToday = day.date === day.today;
  const end = Math.max(isToday ? Math.min(day.now, day.end) : day.end, day.start + 60);
  const span = end - day.start;
  const clipped = day.moods.map((m) => ({ m, a: Math.max(m.at, day.start), b: Math.min(m.until ?? day.now, end) }));
  const hours = span / 3600;
  const step = hours > 16 ? 6 : hours > 8 ? 4 : 2;
  const ticks = [];
  for (let t = 0; t < span * 0.85; t += step * 3600) ticks.push(t);
  return (
    <section className="screen body" id="moods">
      <header>
        <h2>{dayName(day.date, day.today)}</h2>
        <div className="row">
          <button type="button" className="chip" onClick={onExport}>Export</button>
          <DayButtons {...nav} />
        </div>
      </header>
      <div className="lanes">
        {MOODS.map((style) => {
          const mine = clipped.filter((c) => c.m.mood === style.id);
          const sum = mine.reduce((n, c) => n + Math.max(0, c.b - c.a), 0);
          return (
            <div key={style.id} data-mood={style.id}>
              <div className="lane-head">
                <span>{style.label}</span>
                <span className="soft">{mine.length ? duration(sum) : "None"}</span>
              </div>
              <div className="lane">
                {mine.map((c) => (
                  <button
                    key={c.m.id}
                    type="button"
                    aria-label={`Edit ${style.label} from ${fmtTime(c.m.at)}`}
                    style={{ left: `min(${((c.a - day.start) / span) * 100}%, 100% - 5px)`, width: `${((c.b - c.a) / span) * 100}%` }}
                    onClick={() => onEdit(c.m)}
                  />
                ))}
              </div>
            </div>
          );
        })}
        <div className="ticks soft">
          {ticks.map((t) => (
            <span key={t} style={{ left: `${(t / span) * 100}%`, transform: t ? "translateX(-50%)" : undefined }}>
              {fmtTime(day.start + t)}
            </span>
          ))}
          <span style={{ right: 0 }}>{isToday ? "Now" : "24:00"}</span>
        </div>
      </div>
      <div>
        {[...day.moods].reverse().map((m) => {
          const mood = m.mood as Tracked;
          return (
            <button key={m.id} type="button" className="line" data-mood={mood} onClick={() => onEdit(m)}>
              <Face mood={mood} size={36} />
              <span className="grow">
                <strong>{moodStyle(mood).label}</strong>
                <span className="soft range">
                  {fmtTime(m.at)}
                  {m.at < day.start ? " the day before" : ""}
                  {m.until === null ? ", still going" : ` to ${fmtTime(m.until)}`}
                </span>
              </span>
              <span className="soft">{duration((m.until ?? day.now) - m.at)}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
