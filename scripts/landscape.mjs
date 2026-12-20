// Draw a crisp pixel landscape on a 480 x 80 grid. Deterministic, no remote assets.
import { writeFileSync } from "node:fs";
let s = 9283;
function rand() {
  s = (1664525 * s + 1013904223) >>> 0;
  return s / 4294967296;
}
let a = [];
function rect(x, y, w, h, c) {
  a.push(
    '<path fill="' +
      c +
      '" d="M' +
      [Math.floor(x), Math.floor(y)].join(" ") +
      "h" +
      w +
      "v" +
      h +
      "h-" +
      w +
      'Z"/>',
  );
}
function disk(x, y, r, c) {
  for (let i = -r; i <= r; i++) {
    let l = Math.round(Math.sqrt(r * r - i * i));
    rect(x - l, y + i, 2 * l, 1, c);
  }
}
function cloud(x, y, w, c) {
  for (let k = 0; k < 7; k++) {
    let z = Math.floor(rand() * w * 0.27 + 2);
    rect(
      x + (k * w) / 8,
      y - (k % 3) - z * 0.22,
      z,
      Math.ceil(z * 0.22) + (k % 3),
      c,
    );
  }
  rect(x - 4, y, w + 5, 1, c);
  rect(x - 9, y + 2, 11, 1, c);
  rect(x + w - 13, y + 3, 21, 1, c);
}
function tree(x, y, h, c) {
  rect(x, y - h, 1, h, c);
  for (let v = 3; v < h * 0.94; v++) {
    let z = Math.ceil(h / 6);
    let w = Math.floor(0.12 * v + (v % z) * 0.46);
    rect(x - w, y - h + v, 2 * w + 1, 1, c);
  }
}
function ridge(points, shade, light, trees = 0) {
  let heights = {},
    l = 0;
  for (let x = points[0][0]; x < 480; x++) {
    while (x > points[l + 1][0]) l++;
    let [x1, y1] = points[l],
      [x2, y2] = points[l + 1];
    let h = Math.round(
      y1 +
        ((y2 - y1) * (x - x1)) / (x2 - x1) +
        Math.sin(x * 0.19) * 0.85 +
        rand() * 1.9,
    );
    heights[x] = h;
    rect(x, h, 1, 90 - h, shade);
    if (light && y2 < y1) {
      let dep = Math.floor((x - x1) * 0.38 + rand() * 3);
      rect(x, h, 1, dep, light);
      if (rand() > 0.35) rect(x, h + dep + 2, 1, Math.ceil(rand() * 3), light);
    }
    if (light && rand() > 0.36) rect(x, h, 1, 1, light);
    if (trees && rand() > 0.43)
      tree(x, h + 2, Math.floor(rand() * trees) + 4, shade);
  }
  return heights;
}
rect(0, 0, 480, 80, "url(#sky)");
disk(331, 36, 27, "#ffe698");
disk(331, 36, 23, "#ffeda9");
disk(331, 36, 19, "#fff9d5");
for (let [x, y, w] of [
  [180, 29, 25],
  [236, 16, 34],
  [275, 32, 47],
  [348, 13, 32],
  [405, 31, 38],
  [443, 10, 35],
  [180, 52, 45],
  [303, 42, 45],
])
  cloud(x, y, w, "#fff6d8");
ridge(
  [
    [155, 75],
    [211, 55],
    [222, 59],
    [258, 36],
    [274, 46],
    [296, 33],
    [318, 47],
    [334, 41],
    [349, 45],
    [367, 32],
    [409, 51],
    [437, 33],
    [449, 36],
    [480, 13],
  ],
  "#ffc565",
  "#ffe69d",
);
ridge(
  [
    [132, 83],
    [204, 61],
    [229, 66],
    [275, 42],
    [307, 62],
    [322, 48],
    [339, 54],
    [372, 39],
    [414, 55],
    [451, 36],
    [480, 50],
  ],
  "#ee9950",
  "#ffbc5b",
);
ridge(
  [
    [142, 86],
    [209, 68],
    [248, 57],
    [280, 68],
    [298, 55],
    [320, 61],
    [343, 51],
    [355, 54],
    [392, 43],
    [417, 53],
    [440, 43],
    [480, 39],
  ],
  "#c96d39",
  "#f7943a",
);
ridge(
  [
    [185, 86],
    [250, 76],
    [275, 64],
    [319, 77],
    [374, 50],
    [403, 60],
    [438, 57],
    [480, 44],
  ],
  "#99482e",
  null,
  4,
);
ridge(
  [
    [190, 83],
    [230, 76],
    [263, 68],
    [319, 83],
    [356, 67],
    [387, 45],
    [405, 47],
    [449, 63],
    [480, 46],
  ],
  "#552f29",
  null,
  6,
);
let heights = ridge(
  [
    [255, 90],
    [320, 81],
    [335, 76],
    [352, 70],
    [352 + 8, 61],
    [373, 57],
    [380, 48],
    [388, 47],
    [395, 38],
    [411, 38],
    [415, 47],
    [424, 49],
    [431, 58],
    [443, 63],
    [457, 67],
    [476, 61],
    [480, 61],
  ],
  "#2b2022",
  "#57312b",
);
for (let x = 328; x < 418; x++) {
  let y = heights[x];
  rect(x, y - 1, 1, rand() < 0.5 ? 2 : 1, "#f9ad38");
  if (rand() > 0.6) rect(x, y + 2, 1, 2, "#a5522f");
}
for (let [x, y, h] of [
  [276, 85, 18],
  [264, 85, 25],
  [246, 82, 15],
  [295, 90, 20],
  [339, 81, 15],
  [350, 76, 11],
  [366, 61, 14],
  [379, 55, 12],
  [423, 53, 17],
  [438, 72, 24],
  [447, 74, 15],
  [457, 73, 31],
  [472, 76, 50],
  [478, 77, 33],
  [460, 84, 38],
  [433, 80, 18],
])
  tree(x, y, h, "#2b2022");
for (let [x, y] of [
  [290, 16],
  [299, 11],
  [307, 20],
  [361, 25],
  [353, 22],
]) {
  rect(x, y, 2, 1, "#593523");
  rect(x + 2, y + 1, 2, 1, "#593523");
  rect(x + 4, y, 2, 1, "#593523");
}
// A gold flag at the summit, outlined by hand.
rect(400, 8, 2, 31, "#261f22");
rect(399, 8, 4, 2, "#261f22");
for (let x = 0; x < 22; x++) {
  let y = 11 + Math.round(1.3 * Math.sin(-x * 0.26));
  rect(402 + x, y, 1, 15, "#261f22");
  if (x < 21) rect(402 + x, y + 1, 1, 13, "#ffbf13");
}
rect(407, 13, 7, 2, "#231d1c");
rect(407, 19, 7, 2, "#231d1c");
for (let i = 0; i < 4; i++) rect(411 - i, 15 + i, 2, 1, "#231d1c");
rect(410, 12, 1, 1, "#231d1c");
rect(410, 21, 1, 1, "#231d1c");
rect(0, 0, 480, 80, "url(#haze)");
writeFileSync(
  "frontend/public/ridge.svg",
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 80" shape-rendering="crispEdges" preserveAspectRatio="none"><defs><linearGradient id="sky" x1="0%" y1="0%" x2="0%" y2="100%"><stop stop-color="#ffce63"/><stop offset="0.75" stop-color="#fff1be"/></linearGradient><linearGradient id="haze"><stop offset=".31" stop-color="#fff6df"/><stop offset=".44" stop-color="#fff6df" stop-opacity=".95"/><stop offset=".63" stop-color="#fff6df" stop-opacity="0"/></linearGradient></defs>' +
    a.join("") +
    "</svg>",
);
