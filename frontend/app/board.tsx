import {
  Clock3,
  Vote,
  HandCoins,
  Code2,
  ScanEye,
  BadgeCheck,
  Timer,
} from "lucide-react";
import { state, Row, amount, date } from "./types";
export function Status({ value }: { value: string }) {
  const I =
    (
      {
        voting: Vote,
        funding: HandCoins,
        open: Code2,
        review: ScanEye,
        paid: BadgeCheck,
      } as Record<string, typeof Vote>
    )[value] || Timer;
  return (
    <span className={"status " + value}>
      <I />
      {state[value]}
    </span>
  );
}
export function Money({ t }: { t: Row }) {
  const pct = Math.min(100, Math.round((t.funded * 100) / t.target));
  return (
    <div className="money">
      <div>
        {amount(t.funded)} <span>/ {amount(t.target)} TAZ</span>
      </div>
      <div className="track">
        <b style={{ width: pct + "%" }} />
      </div>
    </div>
  );
}
export function Deadline({ value, time }: { value: number; time: number }) {
  if (!value) return <small>—</small>;
  const h = Math.ceil((value - time) / 3600);
  return (
    <span className={"deadline " + (h <= 24 ? "soon" : "")} title={date(value)}>
      <Clock3 />
      {h <= 0 ? "Ended" : h <= 24 ? h + "h left" : Math.ceil(h / 24) + "d left"}
    </span>
  );
}
