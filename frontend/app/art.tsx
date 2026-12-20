const shapes = [
  [
    "....kkkkk....",
    "..kkwwwwwkk..",
    ".kwyaaaaaywk.",
    ".kyaaaaaaayk.",
    "kwyaakaaayayk",
    "kyaakkkkkaayk",
    "kyaaakkkaaayk",
    "kyaakkkaaaayk",
    "kyaakkkkkaayk",
    ".kyaakaaaayk.",
    ".kyyaaaaayyk.",
    "..kkyyyyykk..",
    "....kkkkk....",
  ],
  [
    ".............",
    "..kkkkkkkk...",
    "..kwaaaaak...",
    "..kadddddk...",
    "kkkkkkkkkkkk.",
    "kwaaaaaaaaak.",
    "kaaaaaakkkkkk",
    "kaddddkwwwwwk",
    "kaddddkwkwwak",
    "kaddddkaaaaak",
    "kadddddkkkkkk",
    "kkkkkkkkkkkk.",
    ".............",
  ],
  [
    ".....kkk.....",
    "...kkwwwkk...",
    ".kkwwwaaawkk.",
    ".kwkkwaaakkd.",
    ".kaawkkkkaak.",
    ".kaaakwkaddk.",
    ".kddakwkaddk.",
    ".kddakwkaddk.",
    ".kddakwkaddk.",
    "..kkakwkddk..",
    "....kkwkkk...",
    "......kk.....",
    ".............",
  ],
  [
    ".kkkkkkkkkk..",
    "kwwwwwwwwwak.",
    "kwaaaaaaaaak.",
    "kawwwwwwwaak.",
    "kaaaaaaaaaak.",
    "kawwwwwaaaak.",
    "kaaaaaaaaddk.",
    "kadddddddddk.",
    ".kkkakkkkkk..",
    "...kdk.......",
    "...kk........",
  ],
  [
    "kkkkk...kkkkk",
    "kwwwk.k.kwwwk",
    "kwkwk...kwkwk",
    "kwwwk.k.kwwwk",
    "kkkkk.a.kkkkk",
    "......ka.....",
    "ka.kk.ka.kakk",
    "......ak..ka.",
    "kkkkk.kak..ak",
    "kwwwk...kk.a.",
    "kwkwk.k..akk.",
    "kwwwk.akk...k",
    "kkkkk...k.kak",
  ],
  [
    "....kkkkk....",
    "...kwwaaak...",
    "...kaaaadk...",
    "..kwwaaaadk..",
    "..kaaaaaadk..",
    ".kaaaaaaaadk.",
    ".kdddddddddk.",
    "kkkkkkkkkkkkk",
    ".....kwk.....",
    "...kkkwkkk...",
    "..kaaaaaadk..",
    "..kkkkkkkkk..",
  ],
  [
    ".............",
    "..kkkkkkkkk..",
    ".kwwwwwwwwak.",
    ".kakkkkkkawk.",
    ".kaaaaaaaawk.",
    ".kakkkkaaaak.",
    ".kaaaaaaaaak.",
    ".kakkkkkkawk.",
    ".kaaaaaaaadk.",
    ".kakkkaddddk.",
    ".kdddddddddk.",
    "..kkkkkkkkk..",
  ],
  [
    ".kkkkkkkkkk..",
    ".kwwwwwwwak..",
    ".kwkaaaaawk..",
    ".kwaakaawak..",
    ".kawwwwwaak..",
    ".kawwwaaaak..",
    ".kaaaaddddk..",
    ".kkkkkkkkkk..",
    "...kddk......",
    "...kddk......",
    "...kkkk......",
  ],
];
const colors = [
  ["#fff0c8", "#ffcc29", "#f19611"],
  ["#e7e2ff", "#ae94ff", "#7956d4"],
  ["#d9f2ff", "#7bc3fa", "#4285ca"],
  ["#d9f6e7", "#56d59a", "#259573"],
  ["#ffe1d7", "#ff9164", "#ed7047"],
  ["#ffebc6", "#ffce60", "#f5942d"],
  ["#e9edff", "#8ea9ef", "#567dcd"],
  ["#e2f4f2", "#74d0bd", "#329882"],
];
export function Pixel({
  n = 0,
  avatar = false,
}: {
  n?: number;
  avatar?: boolean;
}) {
  const [bg, a, d] = colors[n % 8];
  const pal: Record<string, string> = {
    k: "#261e21",
    a,
    d,
    y: d,
    w: "#fff9eb",
    s: "#f4b580",
    f: "#cb7747",
    b: "#432721",
  };
  const lines = avatar
    ? [
        "....bbbbb....",
        "...bbkkbbk...",
        "..bkkkkbbbk..",
        "..kkkkkkbbk..",
        "..kkssssksk..",
        "..ksssssssk..",
        "..bsskskssk..",
        "..bbsfssfsb..",
        "..kbbsffsbk..",
        ".bkkkasakkkb.",
        "bkkaawaawaakk",
        "kkaaaawwaaaak",
        "kaddaaaaddddk",
      ]
    : shapes[n % 8];
  return (
    <span className={avatar ? "avatar" : "pixel"} style={{ background: bg }}>
      <svg aria-hidden viewBox="0 0 13 13" shapeRendering="crispEdges">
        {lines.map((row, y) =>
          row
            .split("")
            .map(
              (v, x) =>
                v != "." && (
                  <rect
                    key={x + "-" + y}
                    x={x}
                    y={y}
                    width={1}
                    height={1}
                    fill={pal[v]}
                  />
                ),
            ),
        )}
      </svg>
    </span>
  );
}
export function Logo() {
  return (
    <svg aria-hidden width="34" height="34" viewBox="0 0 40 40">
      <rect
        x="2"
        y="2"
        width="36"
        height="36"
        rx="11"
        fill="#ffc529"
        stroke="#211d16"
        strokeWidth="2.5"
      />
      <path
        d="M20 7v5m0 16v5M11 12h17L12 28h17"
        fill="none"
        stroke="#211d16"
        strokeWidth="4.4"
      />
    </svg>
  );
}
export function Git() {
  return (
    <svg
      width="14"
      height="14"
      aria-hidden
      viewBox="0 0 24 24"
      fill="currentColor"
    >
      <path d="M12 1a11 11 0 0 0-3.48 21.43c.55.1.75-.24.75-.54v-2.06c-3.06.65-3.7-1.3-3.7-1.3-.5-1.28-1.23-1.62-1.23-1.62-1-.68.08-.66.08-.66 1.1.08 1.68 1.14 1.68 1.14.98 1.7 2.6 1.22 3.22.94a2.3 2.3 0 0 1 .7-1.48c-2.44-.28-5-1.22-5-5.44 0-1.2.43-2.18 1.13-2.95-.11-.29-.49-1.4.11-2.91 0 0 .93-.3 3.02 1.12a10.6 10.6 0 0 1 5.51 0c2.1-1.42 3.02-1.12 3.02-1.12.6 1.51.22 2.62.1 2.91.72.77 1.14 1.75 1.14 2.95 0 4.23-2.58 5.16-5.02 5.43.4.34.74 1 .74 2.03v3.02c0 .3.2.65.76.54A11 11 0 0 0 12 1Z" />
    </svg>
  );
}
