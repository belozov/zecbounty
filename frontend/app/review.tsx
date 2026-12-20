import type { Submission } from "./types";
import { Check, Search, AlertTriangle } from "lucide-react";

type Result = NonNullable<Submission["review"]["result"]>;

export function Findings({
  criteria,
  result,
  source,
}: {
  criteria: Record<string, string>;
  result: Result;
  source?: { repo: string; head: string };
}) {
  return (
    <>
      {result.findings.map((f) => {
        const verified = f.status === "supported";
        const conflict = f.status === "discrepancy";
        const Icon = verified ? Check : conflict ? AlertTriangle : Search;
        return (
          <div className="soft" key={f.criterion_id}>
            <div className="flex items-center justify-between gap-2">
              <span className="tag">{f.criterion_id}</span>
              <span
                className={
                  "status " +
                  (verified ? "open" : conflict ? "funding" : "review")
                }
              >
                <Icon />
                {f.status.replaceAll("_", " ")}
              </span>
            </div>
            <strong>{criteria[f.criterion_id]}</strong>
            <p>{f.reason}</p>
            {f.path && (
              <>
                {source ? (
                  <a
                    className="underline"
                    href={
                      "https://github.com/" +
                      source.repo +
                      "/blob/" +
                      source.head +
                      "/" +
                      f.path.split("/").map(encodeURIComponent).join("/")
                    }
                    target="_blank"
                    rel="noreferrer"
                  >
                    {f.path}
                  </a>
                ) : (
                  <code>{f.path}</code>
                )}
                <pre>{f.excerpt}</pre>
              </>
            )}
            {f.manual_check && <div>Manual check · {f.manual_check}</div>}
          </div>
        );
      })}
    </>
  );
}
