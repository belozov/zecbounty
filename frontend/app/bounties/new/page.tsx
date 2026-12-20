"use client";
import { useRouter } from "next/navigation";
import { ArrowLeft, Plus, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Modal, useBoard } from "../../shell";
import { api } from "../../types";
const local = (days: number) => {
  const t = new Date(Date.now() + days * 86400000);
  return new Date(t.getTime() - t.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
};
const initial = {
  title: "",
  description: "",
  repo: "",
  issue: "",
  criteria: [""],
  target: "0.03",
  window: 48,
  council: ["a", "b", "c"],
  vote_by: local(2),
  fund_by: local(5),
  work_by: local(14),
};
const preset = {
  ...initial,
  title: "Show a KZT equivalent on a Zcash transfer form",
  description:
    "Help people in Kazakhstan check the value of their transfer before sending Zcash. Use a supplied demonstration rate.",
  repo: "zec-labs/wallet",
  criteria: [
    "At 40,000 KZT per ZEC, 0.25 ZEC displays 10,000 KZT.",
    "Display both rate source and last update time.",
    "Show “Rate unavailable” and preserve the original ZEC amount if the rate is missing.",
  ],
};
export default function Create() {
  const { user, members, sim, sign } = useBoard(),
    router = useRouter();
  const [f, set] = useState(initial),
    [err, error] = useState(""),
    [preview, show] = useState(false),
    [saving, save] = useState(false);
  const times = ["vote_by", "fund_by", "work_by"] as const;
  const dates = {
    vote_by: "Proposal vote ends",
    fund_by: "Funding closes",
    work_by: "Work due",
  };
  function check(e: React.FormEvent) {
    e.preventDefault();
    error("");
    if (f.council.length !== 3) return error("Choose three council members.");
    if (!(
      local(0) < f.vote_by &&
      f.vote_by < f.fund_by &&
      f.fund_by < f.work_by
    ))
      return error("Use future deadlines in chronological order.");
    show(true);
  }
  async function submit() {
    save(true);
    try {
      const result = await api<{ id: string }>("/bounties", {
        ...f,
        ...Object.fromEntries(times.map((k) => [k, Date.parse(f[k]) / 1000])),
        agreed: true,
      });
      router.push("/bounties/" + result.id);
    } catch (e) {
      error((e as Error).message);
      save(false);
      show(false);
    }
  }
  if (!user)
    return (
      <button onClick={sign} className="btn primary">
        Sign in to propose
      </button>
    );
  return (
    <div className="mx-auto max-w-3xl">
      <Link href="/" className="back">
        <ArrowLeft /> Board
      </Link>
      <div className="flex flex-wrap gap-3 items-center justify-between mb-6">
        <h1>Propose a bounty</h1>
        {sim && (
          <button className="btn" onClick={() => set(preset)}>
            Use KZT example
          </button>
        )}
      </div>
      <form onSubmit={check}>
        <section className="panel blockPanel">
          <h2>Describe the work</h2>
          <label>
            Title
            <input
              required
              minLength={4}
              maxLength={110}
              placeholder="What should change?"
              value={f.title}
              onChange={(e) => set({ ...f, title: e.target.value })}
            />
          </label>
          <div className="grid sm:grid-cols-2 gap-4">
            <label>
              GitHub repository
              <input
                required
                placeholder="owner/repository"
                value={f.repo}
                onChange={(e) => set({ ...f, repo: e.target.value })}
              />
            </label>
            <label>
              GitHub issue (optional)
              <input
                type="url"
                placeholder="https://github.com/…"
                value={f.issue}
                onChange={(e) => set({ ...f, issue: e.target.value })}
              />
            </label>
          </div>
          <label>
            Description
            <textarea
              required
              minLength={5}
              maxLength={2000}
              placeholder="Who will benefit and how?"
              value={f.description}
              onChange={(e) => set({ ...f, description: e.target.value })}
            />
          </label>
          <h3>Acceptance criteria</h3>
          {f.criteria.map((c, i) => (
            <div key={i} className="flex gap-2 items-center">
              <input
                className="field"
                aria-label={"Criterion " + (i + 1)}
                required
                minLength={3}
                maxLength={350}
                value={c}
                placeholder="A specific, testable requirement"
                onChange={(e) =>
                  set({
                    ...f,
                    criteria: f.criteria.map((v, k) =>
                      k === i ? e.target.value : v,
                    ),
                  })
                }
              />
              {f.criteria.length > 1 && (
                <button
                  type="button"
                  className="icon"
                  aria-label="Remove criterion"
                  onClick={() =>
                    set({
                      ...f,
                      criteria: f.criteria.filter((_, k) => k !== i),
                    })
                  }
                >
                  <X />
                </button>
              )}
            </div>
          ))}
          {f.criteria.length < 8 && (
            <button
              type="button"
              className="btn"
              onClick={() => set({ ...f, criteria: [...f.criteria, ""] })}
            >
              <Plus /> Add criterion
            </button>
          )}
        </section>
        <section className="panel blockPanel">
          <h2>Reward and schedule</h2>
          <p>
            TAZ are Zcash test coins. Dates are in{" "}
            {Intl.DateTimeFormat().resolvedOptions().timeZone}.
          </p>
          <div className="grid sm:grid-cols-2 gap-4">
            <label>
              Reward (TAZ)
              <input
                inputMode="decimal"
                value={f.target}
                required
                onChange={(e) => set({ ...f, target: e.target.value })}
              />
            </label>
            {times.map((k) => (
              <label key={k}>
                {dates[k]}
                <input
                  type="datetime-local"
                  required
                  value={f[k]}
                  onChange={(e) => set({ ...f, [k]: e.target.value })}
                />
              </label>
            ))}
            <label>
              Review window (hours)
              <input
                type="number"
                required
                min={1}
                max={720}
                value={f.window}
                onChange={(e) => set({ ...f, window: Number(e.target.value) })}
              />
            </label>
          </div>
          <h3>Choose three council members</h3>
          <p>
            Two votes decide each round. Leave one developer outside the
            council.
          </p>
          {members.map((m) => (
            <label key={m.id} className="check">
              <input
                type="checkbox"
                checked={f.council.includes(m.id)}
                onChange={(e) =>
                  set({
                    ...f,
                    council: e.target.checked
                      ? [...f.council, m.id]
                      : f.council.filter((k) => k !== m.id),
                  })
                }
              />
              {m.name} · {m.role}
            </label>
          ))}
        </section>
        {err && (
          <p role="alert" className="error">
            {err}
          </p>
        )}
        <button className="btn primary self-end">Preview proposal</button>
      </form>
      {preview && (
        <Modal title="Review locked terms" close={() => show(false)}>
          <h3>{f.title}</h3>
          <p>
            {f.repo} · {f.target} TAZ
          </p>
          <p>{f.description}</p>
          {f.criteria.map((c, i) => (
            <div key={i}>
              C{i + 1} · {c}
            </div>
          ))}
          <div>
            Two of{" "}
            {members
              .filter((m) => f.council.includes(m.id))
              .map((m) => m.name)
              .join(", ")}{" "}
            must agree.
          </div>
          <div>
            {times.map((k) => (
              <small key={k}>
                {dates[k]} · {f[k].replace("T", " ")}
              </small>
            ))}
            <small>Each review lasts {f.window} hours.</small>
          </div>
          <div className="notice">
            Publishing freezes these terms. The treasury covers network fees
            separately. Excess, late or unsuccessful funding is settled manually
            with the treasurer.
          </div>
          <button className="btn primary" disabled={saving} onClick={submit}>
            {saving ? "Publishing…" : "Publish for vote"}
          </button>
        </Modal>
      )}
    </div>
  );
}
