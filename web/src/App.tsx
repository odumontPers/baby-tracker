import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Feed, type Mood, type MoodSpan, type When } from "./api";
import { Enter } from "./Enter";
import { moodStyle, type Tracked } from "./moods";
import { AddFeedSheet, ExportSheet, FeedSheet, MoodSheet } from "./Sheets";
import { formatter } from "./time";
import { useDay } from "./useDay";
import { Food, Moods } from "./Views";

type Open =
  | { kind: "add-feed" }
  | { kind: "feed"; feed: Feed }
  | { kind: "mood"; entry: MoodSpan }
  | { kind: "export" }
  | null;
type Undo = () => Promise<unknown>;
interface Toast {
  text: string;
  undo?: Undo;
}

const SCREENS = [
  ["enter", "Enter"],
  ["food", "Food"],
  ["moods", "Moods"],
] as const;

export function App() {
  const [date, setDate] = useState<string | null>(null);
  const { day, offline, refresh } = useDay(date);
  const [ml, setMl] = useState<string | null>(null);
  const [at, setAt] = useState<string | null>(null);
  const [open, setOpen] = useState<Open>(null);
  const [toast, setToast] = useState<Toast | null>(null);
  const [screen, setScreen] = useState<string>("enter");
  const scroller = useRef<HTMLElement>(null);
  const busy = useRef(false);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  /** One write at a time, so a double tap can't log a feed twice. */
  const write = useCallback(
    async (action: () => Promise<Toast>) => {
      if (busy.current) return;
      busy.current = true;
      try {
        setToast(await action());
        setOpen(null);
      } catch (e) {
        setToast({ text: (e as Error).message });
      } finally {
        busy.current = false;
        void refresh();
      }
    },
    [refresh],
  );

  if (!day) {
    return <p className="loading">{offline ? "Can't reach the server. Retrying…" : "Loading…"}</p>;
  }

  const fmt = formatter(day.tz);
  // The day query may be showing another date; entries always go to "now" or the chosen time.
  const amount = ml ?? String(day.last_ml ?? 120);
  const when: When = at ? { time: at } : {};
  const back = (unix: number): When => ({ date: fmt.date(unix), time: fmt.time(unix) });

  const addFeed = (minutes?: number) =>
    write(async () => {
      const feed = await api.addFeed(Number(amount), when, minutes);
      setMl(null);
      setAt(null);
      const feeding = minutes ? `, feeding since ${fmt.time(feed.at - minutes * 60)}` : "";
      return { text: `Added ${feed.ml} ml at ${fmt.time(feed.at)}${feeding}`, undo: () => api.deleteFeed(feed.id) };
    });

  const pickMood = (picked: Tracked) =>
    write(async () => {
      const stop = !at && day.current?.mood === picked;
      const mood: Mood = stop ? "none" : picked;
      const { entry, replaced } = await api.addMood(mood, when);
      setAt(null);
      const label = moodStyle(picked).label;
      return {
        text: stop ? `${label} stopped` : `${label} from ${fmt.time(entry.at)}`,
        undo: async () => {
          await api.deleteMood(entry.id);
          if (replaced) await api.addMood(replaced.mood, back(replaced.at));
        },
      };
    });

  const undo = (action: Undo) =>
    write(async () => {
      await action();
      return { text: "Undone" };
    });

  const go = (id: string) => {
    const el = document.getElementById(id);
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    scroller.current?.scrollTo({ top: el?.offsetTop ?? 0, behavior: still ? "auto" : "smooth" });
  };

  const onScroll = () => {
    const box = scroller.current!;
    const y = box.scrollTop + box.clientHeight / 2;
    const current = SCREENS.filter(([id]) => (document.getElementById(id)?.offsetTop ?? 0) <= y).at(-1);
    setScreen(current?.[0] ?? "enter");
  };

  const nav = { day, fmtTime: fmt.time, setDate };

  return (
    <div className="app">
      <main ref={scroller} onScroll={onScroll}>
        {offline && <div className="offline" role="status">Offline. Showing what was last loaded.</div>}
        <Enter day={day} ml={amount} setMl={setMl} at={at} setAt={setAt} fmtTime={fmt.time} onAdd={() => setOpen({ kind: "add-feed" })} onMood={pickMood} />
        <Food {...nav} onEdit={(feed) => setOpen({ kind: "feed", feed })} />
        <Moods {...nav} onEdit={(entry) => setOpen({ kind: "mood", entry })} onExport={() => setOpen({ kind: "export" })} />
      </main>
      <nav aria-label="Screens">
        {SCREENS.map(([id, label]) => (
          <button key={id} type="button" aria-current={screen === id ? "page" : undefined} onClick={() => go(id)}>{label}</button>
        ))}
      </nav>

      {toast && !open && (
        <div className="toast" role="status">
          <span>{toast.text}</span>
          {toast.undo && <button type="button" onClick={() => undo(toast.undo!)}>Undo</button>}
        </div>
      )}

      {open?.kind === "add-feed" && (
        <AddFeedSheet
          amount={Number(amount)}
          at={at}
          onClose={() => setOpen(null)}
          onAdd={(minutes) => addFeed(minutes || undefined)}
        />
      )}
      {open?.kind === "feed" && (
        <FeedSheet
          feed={open.feed}
          fmtTime={fmt.time}
          onClose={() => setOpen(null)}
          onSave={(patch) =>
            write(async () => {
              const old = open.feed;
              await api.editFeed(old.id, patch);
              return { text: "Saved", undo: () => api.editFeed(old.id, { ml: old.ml, ...back(old.at) }) };
            })
          }
          onDelete={() =>
            write(async () => {
              const old = open.feed;
              await api.deleteFeed(old.id);
              return { text: "Deleted", undo: () => api.addFeed(old.ml, back(old.at), old.minutes ?? undefined) };
            })
          }
        />
      )}
      {open?.kind === "mood" && (
        <MoodSheet
          entry={open.entry}
          fmtTime={fmt.time}
          onClose={() => setOpen(null)}
          onSave={(patch) =>
            write(async () => {
              const old = open.entry;
              await api.editMood(old.id, patch);
              return { text: "Saved", undo: () => api.editMood(old.id, { mood: old.mood, ...back(old.at) }) };
            })
          }
          onDelete={() =>
            write(async () => {
              const old = open.entry;
              await api.deleteMood(old.id);
              return { text: "Deleted", undo: () => api.addMood(old.mood, back(old.at)) };
            })
          }
        />
      )}
      {open?.kind === "export" && <ExportSheet today={day.today} onClose={() => setOpen(null)} />}
    </div>
  );
}
