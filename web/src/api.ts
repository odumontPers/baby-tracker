import type { components } from "./schema";

type S = components["schemas"];
export type Day = S["Day"];
export type Feed = S["Feed"];
export type MoodEntry = S["MoodEntry"];
export type MoodSpan = S["MoodSpan"];
export type Mood = S["MoodEntry"]["mood"];
export type When = { date?: string; time?: string };

async function call<T>(method: string, url: string, body?: object): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Can't reach the server. Nothing was saved.");
  }
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : "That didn't save. Try again.");
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const exportUrl = (first: string, last: string) => `/api/export.csv?first=${first}&last=${last}`;

export const api = {
  day: (date?: string) => call<Day>("GET", date ? `/api/day?date=${date}` : "/api/day"),
  addFeed: (ml: number, when: When, minutes?: number) =>
    call<Feed>("POST", "/api/feeds", { ml, ...when, ...(minutes ? { minutes } : {}) }),
  editFeed: (id: number, patch: { ml?: number } & When) => call<Feed>("PATCH", `/api/feeds/${id}`, patch),
  deleteFeed: (id: number) => call<void>("DELETE", `/api/feeds/${id}`),
  addMood: (mood: Mood, when: When) => call<S["MoodAdded"]>("POST", "/api/moods", { mood, ...when }),
  editMood: (id: number, patch: { mood?: Mood } & When) => call<MoodEntry>("PATCH", `/api/moods/${id}`, patch),
  deleteMood: (id: number) => call<void>("DELETE", `/api/moods/${id}`),
};
