"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useRef,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  PanelsTopLeft,
  FolderKanban,
  ChevronDown,
  BookOpen,
  FlaskConical,
  X,
  LogOut,
  Check,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Logo, Pixel } from "./art";
import { api, date, User } from "./types";
type Context = User & {
  sign: () => void;
  how: () => void;
  mine: boolean;
  sim: boolean;
};
const Ctx = createContext<Context | null>(null);
export function useBoard() {
  return useContext(Ctx)!;
}

function WalletStatus() {
  const [height, setHeight] = useState<number>();
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    api<{ mode: string; ready: boolean; height: number | null }>(
      "/wallets/status",
    )
      .then((data) => {
        if (data.mode !== "testnet" || !data.ready || !data.height) {
          throw Error("Testnet is unavailable. Refresh the board.");
        }
        if (active) setHeight(data.height);
      })
      .catch((e: Error) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [refresh]);
  return (
    <section className="soft" aria-live="polite">
      <div className="flex items-center gap-2">
        <ShieldCheck />
        <h3>Zcash Testnet</h3>
      </div>
      {height ? (
        <>
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="status open">
              <Check /> Wallets connected
            </span>
            <small>Block {height.toLocaleString("en-US")}</small>
          </div>
          <p>
            The treasury and AI service use separate watch-only wallets. All
            payments are signed outside ZecBounty.
          </p>
        </>
      ) : error ? (
        <p className="notice">{error}</p>
      ) : (
        <p>Checking both wallets…</p>
      )}
      <button
        className="btn"
        disabled={!height && !error}
        onClick={() => {
          setHeight(undefined);
          setError("");
          setRefresh((n) => n + 1);
        }}
      >
        Check again
      </button>
    </section>
  );
}

export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
      aria-label={title}
    >
      <div className="modalBody">
        <div className="flex items-center justify-between gap-2">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [account, setAccount] = useState<User>(),
    [panel, set] = useState(""),
    [err, error] = useState(""),
    [code, token] = useState(""),
    [view, change] = useState(false);
  const load = useCallback(async () => {
    try {
      let data = await api<User>("/me");
      if (
        !data.user &&
        data.mode === "fixture" &&
        data.members.length &&
        !sessionStorage.getItem("guest")
      ) {
        await api("/sim/login", { user: "a" });
        data = await api<User>("/me");
      }
      setAccount(data);
      error("");
    } catch (e) {
      error((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function auth(url: string, body?: object) {
    try {
      await api(url, body, body ? "POST" : "DELETE");
      if (!body) sessionStorage.setItem("guest", "1");
      await load();
      set("");
      token("");
    } catch (e) {
      error((e as Error).message);
    }
  }
  if (!account)
    return (
      <main className="center">
        {err ? (
          <>
            <p>{err}</p>
            <button onClick={load}>Retry</button>
          </>
        ) : (
          "Loading ZecBounty…"
        )}
      </main>
    );
  const { user, members, overpay } = account,
    sim = account.mode === "fixture",
    mine = path === "/" && view;
  return (
    <Ctx.Provider
      value={{
        ...account,
        sim,
        mine,
        sign: () => set("Account"),
        how: () => set("How it works"),
      }}
    >
      <header>
        <div className="wrap top">
          <Link href="/" onClick={() => change(false)} className="logo">
            <Logo />
            ZecBounty
          </Link>
          <nav>
            <Link
              href="/"
              onClick={() => change(false)}
              className={!mine ? "active" : ""}
            >
              <PanelsTopLeft />
              Board
            </Link>
            <Link
              href="/"
              className={mine ? "active" : ""}
              onClick={() => {
                if (!user) set("Account");
                else change(true);
              }}
            >
              <FolderKanban />
              My work
            </Link>
            <button onClick={() => set("How it works")}>
              <BookOpen />
              How it works
            </button>
          </nav>
          <div className="tools">
            <button
              className="mode"
              title={
                sim ? "No network payments or AI charges" : "Test coins only"
              }
              onClick={() => {
                set("Network");
                void load();
              }}
            >
              {sim ? <FlaskConical /> : <ShieldCheck />}
              {sim ? "Simulation" : "Testnet"}
            </button>
            <button
              className="identity"
              aria-label="Account"
              onClick={() => set("Account")}
            >
              {user ? (
                <>
                  <Pixel
                    avatar
                    n={members.findIndex((m) => m.id === user.id)}
                  />
                  <span>
                    {user.name}
                    <small>{user.role}</small>
                  </span>
                  <ChevronDown />
                </>
              ) : (
                "Sign in"
              )}
            </button>
          </div>
        </div>
      </header>
      <main className="wrap" key={user?.id || "guest"}>
        {children}
      </main>
      <footer className="wrap">
        {sim
          ? "Simulation · No network payments or AI charges"
          : "Zcash Testnet · Test coins only"}
        <button onClick={() => set("How it works")}>How it works</button>
      </footer>
      {panel && (
        <Modal
          title={panel}
          close={() => {
            set("");
            error("");
          }}
        >
          {panel === "Account" ? (
            <>
              {sim && (
                <>
                  <p>
                    Switch demo accounts to try each role. Votes and balances
                    persist between sessions.
                  </p>
                  {members.map((m, i) => (
                    <button
                      className="account"
                      key={m.id}
                      onClick={() => auth("/sim/login", { user: m.id })}
                    >
                      <Pixel avatar n={i} />
                      {m.name}
                      <small>{m.role}</small>
                      {user?.id === m.id && <Check />}
                    </button>
                  ))}
                </>
              )}
              {user ? (
                <button
                  className="btn"
                  onClick={() => auth("/sessions/current")}
                >
                  <LogOut />
                  Sign out
                </button>
              ) : (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    auth("/sessions/redeem", { token: code });
                  }}
                >
                  <label>
                    Single-use invitation
                    <input
                      type="password"
                      autoComplete="off"
                      value={code}
                      onChange={(e) => token(e.target.value)}
                      required
                    />
                  </label>
                  <button className="btn primary">Sign in</button>
                </form>
              )}
              {err && <p className="error">{err}</p>}
            </>
          ) : panel === "Network" ? (
            <>
              <p>
                {sim
                  ? "Simulation · Payments and reviews on this board are local examples. They use no Overpay credits."
                  : "Testnet payments use TAZ with no monetary value. A shared AI review can spend real service credits via Overpay."}
              </p>
              {!sim &&
                (user ? (
                  <WalletStatus />
                ) : (
                  <button className="btn" onClick={() => set("Account")}>
                    Sign in to check wallets
                  </button>
                ))}
              {overpay && (
                <section className="soft">
                  <div className="flex items-center gap-2">
                    <Sparkles />
                    <h3>Overpay AI review</h3>
                  </div>
                  <div className="flex gap-2 flex-wrap items-center">
                    <span
                      className={
                        "status " + (overpay.authenticated ? "open" : "funding")
                      }
                    >
                      {overpay.authenticated
                        ? "API access verified"
                        : "Access check failed"}
                    </span>
                    <small>{date(overpay.checked)}</small>
                  </div>
                  <div className="flex gap-2 flex-wrap items-center">
                    <span
                      className={
                        "status " +
                        (overpay.inference === "delivered" ? "open" : "funding")
                      }
                    >
                      {
                        {
                          delivered: "Test report delivered",
                          untested: "Model untested",
                          unavailable: "Model unavailable at last test",
                          attention: "Test needs attention",
                        }[overpay.inference]
                      }
                    </span>
                    {overpay.tested && <small>{date(overpay.tested)}</small>}
                  </div>
                  <small>Model · {overpay.model}</small>
                  <p>
                    These are saved service checks. Opening this panel never
                    starts an order.
                  </p>
                </section>
              )}
            </>
          ) : (
            <>
              <p>
                <strong>1. Propose work.</strong> Set the reward and define
                measurable requirements. Two of three council members must agree
                to start funding.
              </p>
              <p>
                <strong>2. Pool the reward.</strong> Send shielded
                contributions. Once the target is reached, the treasurer selects
                a developer.
              </p>
              <p>
                <strong>3. Review a commit.</strong> Inspect the GitHub changes.
                Anyone can sponsor an optional AI report through Overpay. Two
                council votes accept the work or request changes.
              </p>
              <p>
                <strong>4. Pay the developer.</strong> The treasurer signs in a
                separate wallet. ZecBounty checks the transfer. Votes are
                private to the app operator, who can inspect the database.
              </p>
              {sim && (
                <div className="notice">
                  Use Account to switch between Amina, Daniyar, Mira (treasurer)
                  and Arman (developer). All payments and reports are simulated.
                </div>
              )}
            </>
          )}
        </Modal>
      )}
    </Ctx.Provider>
  );
}
