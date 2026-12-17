// The logo: a 7-square pixel bird on a 4 x 4 grid, one rect per horizontal run, the
// same colours everywhere; src/app/icon.svg draws the same rects, and src/app/favicon.ico
// (for clients that ask for /favicon.ico directly) holds the same grid at 16 and 32 px.

import { readFileSync } from "node:fs";
import path from "node:path";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { PIXEL_BIRD_RECTS, PixelBird } from "./pixel-bird";

const GRID = ["..GK", ".GG.", "RR..", "R..."];
const FILL: Record<string, string> = { G: "#1A9A72", K: "#B2812A", R: "#D8642A" };
const APP = path.resolve(__dirname, "../app");

function cells(rects: readonly { x: number; y: number; w: number; fill: string }[]): Map<string, string> {
  const out = new Map<string, string>();
  for (const r of rects) {
    for (let x = r.x; x < r.x + r.w; x++) {
      const key = `${x},${r.y}`;
      expect(out.has(key), `cell ${key} drawn twice`).toBe(false);
      out.set(key, r.fill.toUpperCase());
    }
  }
  return out;
}

describe("PixelBird", () => {
  it("renders a decorative crisp 4 x 4 svg", () => {
    const html = renderToStaticMarkup(createElement(PixelBird, { size: 24 }));
    expect(html).toContain('viewBox="0 0 4 4"');
    expect(html).toContain('shape-rendering="crispEdges"');
    expect(html).toContain('aria-hidden="true"');
    expect(html).toContain('width="24"');
    expect(html.match(/<rect /g)).toHaveLength(5);
  });

  it("draws exactly the grid's 7 cells, with no overlap", () => {
    const want = new Map<string, string>();
    GRID.forEach((row, y) =>
      [...row].forEach((c, x) => {
        if (c !== ".") want.set(`${x},${y}`, FILL[c]);
      }),
    );
    const got = cells(PIXEL_BIRD_RECTS);
    expect(got.size).toBe(7);
    expect(Object.fromEntries(got)).toEqual(Object.fromEntries(want));
  });

  it("uses only the three logo colours: 3 green, 1 beak, 3 rufous", () => {
    const counts: Record<string, number> = {};
    for (const fill of cells(PIXEL_BIRD_RECTS).values()) counts[fill] = (counts[fill] ?? 0) + 1;
    expect(counts).toEqual({ "#1A9A72": 3, "#B2812A": 1, "#D8642A": 3 });
  });
});

describe("site icon", () => {
  it("src/app/icon.svg draws the same rects as PIXEL_BIRD_RECTS", () => {
    const svg = readFileSync(path.join(APP, "icon.svg"), "utf8");
    expect(svg).toContain('viewBox="0 0 4 4"');
    expect(svg).toContain('shape-rendering="crispEdges"');
    const rects = [...svg.matchAll(/<rect\s+([^>]*?)\/?>/g)].map((m) => {
      const attr = (name: string) => m[1].match(new RegExp(`${name}="([^"]+)"`))?.[1];
      expect(attr("height")).toBe("1");
      return { x: Number(attr("x")), y: Number(attr("y")), w: Number(attr("width")), fill: attr("fill")! };
    });
    expect(rects).toEqual(PIXEL_BIRD_RECTS.map((r) => ({ ...r })));
  });

  it("src/app/favicon.ico is the same bird at 16 and 32 px, transparent elsewhere", () => {
    const ico = readFileSync(path.join(APP, "favicon.ico"));
    expect([ico.readUInt16LE(0), ico.readUInt16LE(2)]).toEqual([0, 1]); // reserved, type icon
    const count = ico.readUInt16LE(4);
    const sizes: number[] = [];
    for (let i = 0; i < count; i++) {
      const e = 6 + 16 * i;
      const n = ico[e] || 256;
      const off = ico.readUInt32LE(e + 12);
      sizes.push(n);
      // A 32bpp BMP (BITMAPINFOHEADER, height doubled for the AND mask), rows bottom-up, BGRA.
      expect(ico.readUInt32LE(off), `entry ${n}`).toBe(40);
      expect([ico.readInt32LE(off + 4), ico.readInt32LE(off + 8), ico.readUInt16LE(off + 14)]).toEqual([n, 2 * n, 32]);
      const px = off + 40;
      for (let y = 0; y < n; y++) {
        for (let x = 0; x < n; x++) {
          const o = px + ((n - 1 - y) * n + x) * 4;
          const c = GRID[Math.floor((y * 4) / n)][Math.floor((x * 4) / n)];
          const rgba = [ico[o + 2], ico[o + 1], ico[o], ico[o + 3]];
          const want =
            c === "."
              ? [0, 0, 0, 0]
              : [...[1, 3, 5].map((k) => parseInt(FILL[c].slice(k, k + 2), 16)), 255];
          expect(rgba, `${n}px at ${x},${y}`).toEqual(want);
        }
      }
    }
    expect(sizes).toEqual([16, 32]);
  });
});
