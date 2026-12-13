// The logo: a 7-square pixel bird on a 4 x 4 grid, no tile, the same colours on every
// background. Rows (G green, K beak, R rufous, . empty): "..GK", ".GG.", "RR..", "R...".
// One rect per horizontal run. src/app/icon.svg holds the same rects (a test checks).

export interface PixelRect {
  x: number;
  y: number;
  w: number;
  fill: string;
}

export const PIXEL_BIRD_GREEN = "#1A9A72";
export const PIXEL_BIRD_BEAK = "#B2812A";
export const PIXEL_BIRD_RUFOUS = "#D8642A";

export const PIXEL_BIRD_RECTS: readonly PixelRect[] = [
  { x: 2, y: 0, w: 1, fill: PIXEL_BIRD_GREEN },
  { x: 3, y: 0, w: 1, fill: PIXEL_BIRD_BEAK },
  { x: 1, y: 1, w: 2, fill: PIXEL_BIRD_GREEN },
  { x: 0, y: 2, w: 2, fill: PIXEL_BIRD_RUFOUS },
  { x: 0, y: 3, w: 1, fill: PIXEL_BIRD_RUFOUS },
];

/** Render at a multiple of 4 px so each cell lands on whole pixels. Decorative. */
export function PixelBird({ size = 24, className }: { size?: number; className?: string }) {
  return (
    <svg
      viewBox="0 0 4 4"
      width={size}
      height={size}
      shapeRendering="crispEdges"
      aria-hidden="true"
      focusable="false"
      className={className}
    >
      {PIXEL_BIRD_RECTS.map((r) => (
        <rect key={`${r.x},${r.y}`} x={r.x} y={r.y} width={r.w} height={1} fill={r.fill} />
      ))}
    </svg>
  );
}
