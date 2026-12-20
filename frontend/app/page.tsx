"use client";
import { useState, useEffect, useCallback } from "react";
import {
  Plus,
  Sparkles,
  Search,
  ArrowRight,
  ListFilter,
  Check,
  ChevronDown,
} from "lucide-react";
import Link from "next/link";
import { useBoard } from "./shell";
import { Git, Pixel } from "./art";
import { api, Row } from "./types";
import { Money, Status, Deadline } from "./board";
const tabs = [
  "All bounties",
  "Needs my vote",
  "Funding",
  "Open",
  "In review",
  "Paid",
];
const sortNames = ["Newest first", "Deadline", "Highest reward"];
export default function Home() {
  const { user, mine, sign } = useBoard();
  const [rows, set] = useState<Row[]>(),
    [tab, select] = useState(0),
    [query, search] = useState(""),
    [sort, order] = useState(0),
    [menu, toggle] = useState(false),
    [time, stamp] = useState(0),
    [err, error] = useState("");
  const load = useCallback(async () => {
    try {
      set(await api("/bounties"));
      stamp(Date.now() / 1000);
      error("");
    } catch (e) {
      error((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, [load]);
  const list = (rows || []).filter(
    (t) =>
      (!mine || t.mine) &&
      (t.title + " " + t.repo).toLowerCase().includes(query.toLowerCase()),
  );
  function group(i: number) {
    return list.filter(
      (t) =>
        !i ||
        (i === 1
          ? t.round?.can_vote
          : t.state === ["", "", "funding", "open", "review", "paid"][i]),
    );
  }
  const result = group(tab).sort((a, b) =>
    sort === 2
      ? b.target - a.target
      : sort === 1
        ? (a.deadline || Infinity) - (b.deadline || Infinity)
        : b.created - a.created,
  );
  return (
    <>
      <section className="hero">
        <h1>{mine ? "My work" : "Bounty board"}</h1>
        <p>
          {mine
            ? "Track your proposals, applications and contributions."
            : "Propose, fund, and review open-source work with Zcash."}
        </p>
        <div className="flex flex-wrap gap-3">
          {user ? (
            <Link href="/bounties/new" className="btn primary">
              <Plus />
              Propose a bounty
            </Link>
          ) : (
            <button className="btn primary" onClick={sign}>
              Sign in to propose
            </button>
          )}
          <Link className="btn" href="/ai-review">
            <Sparkles /> AI review example
          </Link>
        </div>
      </section>
      <section className="toolbar">
        <div className="tabs">
          {tabs.map((s, i) => (
            <button
              key={s}
              aria-pressed={i === tab}
              className={tab === i ? "active" : ""}
              onClick={() => select(i)}
            >
              {s}
              <span>{group(i).length}</span>
            </button>
          ))}
        </div>
        <div className="flex gap-2 items-center">
          <div className="search">
            <Search />
            <input
              aria-label="Search bounties"
              placeholder="Search bounties…"
              type="search"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </div>
          <div
            className="relative"
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) toggle(false);
            }}
          >
            <button
              className="btn sort"
              aria-label="Sort bounties"
              title={sortNames[sort]}
              onClick={() => toggle(!menu)}
            >
              <ListFilter />
              <ChevronDown />
            </button>
            {menu && (
              <div className="menu">
                {sortNames.map((s, i) => (
                  <button
                    key={s}
                    onClick={() => {
                      order(i);
                      toggle(false);
                    }}
                  >
                    {s}
                    {i === sort && <Check />}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>
      <div className="panel list">
        {err ? (
          <div className="center">
            {err}
            <button className="btn" onClick={load}>
              Retry
            </button>
          </div>
        ) : !rows ? (
          <p className="center">Loading board…</p>
        ) : !result.length ? (
          <div className="center">
            <h2>No matching bounties</h2>
            <button
              className="btn"
              onClick={() => {
                select(0);
                search("");
              }}
            >
              Clear filters
            </button>
          </div>
        ) : (
          <>
            <div className="line heading">
              <span>Bounty</span>
              <span>Status</span>
              <span>Funding</span>
              <span>Deadline</span>
              <span>Action</span>
            </div>
            {result.map((t) => (
              <Link key={t.id} href={"/bounties/" + t.id} className="line row">
                <div className="name">
                  <Pixel n={t.icon} />
                  <div>
                    <strong>{t.title}</strong>
                    <small>
                      <Git />
                      {t.repo}
                    </small>
                  </div>
                </div>
                <Status value={t.state} />
                <Money t={t} />
                <Deadline value={t.deadline} time={time} />
                <span className="action">
                  {t.round?.can_vote
                    ? t.state === "voting"
                      ? "Vote"
                      : "Review"
                    : t.state === "funding"
                      ? "Contribute"
                      : t.state === "open" &&
                          user?.role === "Developer" &&
                          !t.applied
                        ? "Apply"
                        : "View"}
                  <ArrowRight />
                </span>
              </Link>
            ))}
          </>
        )}
      </div>
    </>
  );
}
