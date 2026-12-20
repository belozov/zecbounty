"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, Sparkles, FileCode2, ClipboardCheck } from "lucide-react";
import { Findings } from "../review";
import sample from "./example.json";

export default function AIExample() {
  const [amount, setAmount] = useState("0.25");
  const [offline, setOffline] = useState(false);
  const { result, criteria, files } = sample;
  const count = result.findings.filter((f) => f.status === "supported").length;
  return (
    <>
      <Link className="back" href="/">
        <ArrowLeft /> Bounty board
      </Link>
      <div className="detail">
        <div className="stack">
          <section className="panel blockPanel">
            <div className="flex flex-wrap gap-2 items-center justify-between">
              <span className="caps flex gap-2 items-center">
                <Sparkles /> Overpay AI review
              </span>
              <span className="status paid">Saved example</span>
            </div>
            <h1>ZEC transfer preview in KZT</h1>
            <p>
              Overpay analyzed a sample transfer form. ZecBounty checked every
              quote against the file. Only {count} of {result.findings.length}{" "}
              criteria had matching evidence.
            </p>
            <Findings criteria={criteria} result={result} />
          </section>
        </div>
        <div className="stack">
          <section className="panel blockPanel">
            <h2 className="flex gap-2 items-center">
              <ClipboardCheck /> Check the result
            </h2>
            <p>
              Try the same inputs as the sample. The fixed rate is 40,000 KZT
              per ZEC.
            </p>
            <label>
              Amount in ZEC
              <input
                type="number"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
              />
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={offline}
                onChange={(e) => setOffline(e.target.checked)}
              />
              Rate unavailable
            </label>
            <output className="soft font-semibold text-lg" aria-live="polite">
              {offline
                ? "Rate unavailable"
                : (Number(amount) * 40000).toLocaleString("en-US") +
                  " KZT · Demo FX"}
            </output>
            <div className="notice">
              <strong>Check C2.</strong> The model thought the preview showed
              the update time. The sample stores 10:30 UTC but only displays the
              source. The model’s quote failed verification.
            </div>
            <details>
              <summary>
                <FileCode2 className="inline mr-1" /> Inspect transfer.html
              </summary>
              <pre className="mt-3">{files["transfer.html"]}</pre>
            </details>
          </section>
          <section className="panel blockPanel">
            <h3>Review details</h3>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-3">
              <dt className="subtle">Model</dt>
              <dd className="text-right">{result.model}</dd>
              <dt className="subtle">Overpay charge</dt>
              <dd className="text-right font-semibold">${result.cost}</dd>
              <dt className="subtle">Date (UTC)</dt>
              <dd className="text-right">{sample.date}</dd>
            </dl>
            <hr />
            <small>
              One real model request on example code. No Zcash payment was made.
              Reopening this report is free.
            </small>
          </section>
        </div>
      </div>
    </>
  );
}
