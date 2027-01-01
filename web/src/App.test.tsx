import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { Day } from "./api";
import { App } from "./App";
import { addDays, duration, formatter } from "./time";

const day: Day = {
  date: "2027-01-01",
  today: "2027-01-01",
  tz: "Europe/Brussels",
  now: 1798809600,
  start: 1798758000,
  end: 1798844400,
  feeds: [{ id: 1, at: 1798790000, ml: 110, minutes: null }],
  moods: [{ id: 2, at: 1798795000, mood: "happy", until: null }],
  current: { id: 2, at: 1798795000, mood: "happy" },
  last_ml: 110,
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

function server() {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method !== "POST") return json(day);
    const body = JSON.parse(init.body as string);
    return url === "/api/feeds"
      ? json({ id: 9, at: day.now, ml: body.ml }, 201)
      : json({ entry: { id: 10, at: day.now, mood: body.mood }, replaced: null }, 201);
  });
  vi.stubGlobal("fetch", fetch);
  return () => fetch.mock.calls.filter(([, i]) => i?.method === "POST").map(([u, i]) => [u, JSON.parse(i!.body as string)]);
}

afterEach(() => vi.unstubAllGlobals());

test("adds the last amount by default after asking the feed duration", async () => {
  const posts = server();
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Add 110 ml" }));
  const dialog = await screen.findByRole("dialog", { name: "How long did the feed take?" });
  fireEvent.change(within(dialog).getByLabelText("Minutes"), { target: { value: "20" } });
  fireEvent.click(within(dialog).getByRole("button", { name: "Add feed" }));
  await screen.findByText(/Added 110 ml/);
  expect(posts()).toEqual([["/api/feeds", { ml: 110, minutes: 20 }]]);
});

test("skipping the duration adds only the feed", async () => {
  const posts = server();
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Add 110 ml" }));
  fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
  await waitFor(() => expect(posts()).toEqual([["/api/feeds", { ml: 110 }]]));
});

test("tapping the running mood stops it", async () => {
  const posts = server();
  render(<App />);
  const happy = await screen.findByRole("button", { name: "Awake, happy", pressed: true });
  fireEvent.click(happy);
  await waitFor(() => expect(posts()).toEqual([["/api/moods", { mood: "none" }]]));
});

test("formats in the server's time zone", () => {
  expect(formatter("Europe/Brussels").time(day.start)).toBe("00:00");
  expect(formatter("Europe/Brussels").date(day.start)).toBe("2027-01-01");
  expect(addDays("2027-01-01", -1)).toBe("2026-12-31");
  expect(duration(5400)).toBe("1 h 30 min");
});
