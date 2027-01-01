import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Day } from "./api";

const POLL_MS = 5000;

/** The day being viewed, refreshed so both phones stay in step. `null` date means today. */
export function useDay(date: string | null) {
  const [day, setDay] = useState<Day | null>(null);
  const [offline, setOffline] = useState(false);
  const latest = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++latest.current;
    try {
      const next = await api.day(date ?? undefined);
      if (seq !== latest.current) return; // an older, slower answer
      setDay(next);
      setOffline(false);
    } catch {
      if (seq === latest.current) setOffline(true);
    }
  }, [date]);

  useEffect(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), POLL_MS);
    const wake = () => void refresh();
    document.addEventListener("visibilitychange", wake);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", wake);
    };
  }, [refresh]);

  return { day, offline, refresh };
}
