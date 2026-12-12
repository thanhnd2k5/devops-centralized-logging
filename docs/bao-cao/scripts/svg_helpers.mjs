/**
 * Shared SVG primitives for academic technical diagrams (monochrome-first default,
 * customizable via PALETTE or per-primitive options). Compatible with render_diagrams.mjs.
 */

export const PALETTE = {
  bg: "#FFFFFF",
  ink: "#000000",
  stroke: "#000000",
  strokeMuted: "#374151",
  borderLight: "#9CA3AF",
  fillTint: "#F3F4F6",
  fillStrong: "#E5E7EB",
  textMuted: "#1F2937",
};

export function esc(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function svgDoc(width, height, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" style="display:block;">
  <defs>
    <style>
      text { font-family: "Segoe UI", Arial, Helvetica, sans-serif; }
      .halo { paint-order: stroke; stroke: #FFFFFF; stroke-width: 7px; stroke-linejoin: round; }
      .halo-sm { paint-order: stroke; stroke: #FFFFFF; stroke-width: 5px; stroke-linejoin: round; }
    </style>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9.2 5 L 0 8.8 z" fill="${PALETTE.stroke}"/>
    </marker>
    <marker id="arrow-muted" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9.2 5 L 0 8.8 z" fill="${PALETTE.strokeMuted}"/>
    </marker>
    <marker id="arrow-open" viewBox="0 0 12 12" refX="10.5" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
      <path d="M 1.5 1.5 L 10.5 6 L 1.5 10.5" fill="none" stroke="${PALETTE.strokeMuted}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="${width}" height="${height}" fill="${PALETTE.bg}"/>
  ${body}
</svg>`;
}

/** Build a diagram spec object ready for render_diagrams.mjs. */
export function buildSvgDiagram({ name, width, height, body, scale = 2 }) {
  return {
    name,
    width,
    scale,
    body: svgDoc(width, height, body),
  };
}

export function textLines(cx, cy, lines, {
  size = 13,
  weight = 400,
  fill = PALETTE.ink,
  lineHeight = 1.32,
  anchor = "middle",
  cls = "",
  style = "",
} = {}) {
  const arr = Array.isArray(lines) ? lines : String(lines).split("\n");
  const step = size * lineHeight;
  const startY = cy - ((arr.length - 1) * step) / 2;
  const clsAttr = cls ? ` class="${cls}"` : "";
  const styleAttr = style ? ` ${style}` : "";
  return arr
    .map((line, i) => {
      const y = (startY + i * step).toFixed(1);
      return `<text x="${cx}" y="${y}" text-anchor="${anchor}" dominant-baseline="central" font-size="${size}" font-weight="${weight}" fill="${fill}"${clsAttr}${styleAttr}>${esc(line)}</text>`;
    })
    .join("\n");
}

export function polyline(pts, {
  stroke = PALETTE.stroke,
  width = 1.6,
  dashed = false,
  markerEnd = "",
  markerStart = "",
} = {}) {
  const d = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p[0]} ${p[1]}`).join(" ");
  const dashAttr = dashed ? ' stroke-dasharray="6 4"' : "";
  const endAttr = markerEnd ? ` marker-end="url(#${markerEnd})"` : "";
  const startAttr = markerStart ? ` marker-start="url(#${markerStart})"` : "";
  return `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round"${dashAttr}${startAttr}${endAttr}/>`;
}

export function drawActor(cx, cy, labelLines, {
  stroke = PALETTE.stroke,
  scale = 1,
} = {}) {
  const r = 10 * scale;
  const headCy = cy - 26 * scale;
  const neckY = headCy + r;
  const torsoEnd = neckY + 21 * scale;
  const armY = neckY + 7 * scale;
  const armSpan = 14 * scale;
  const legSpan = 12 * scale;
  const footY = torsoEnd + 16 * scale;
  const labelY = footY + 15 * scale;

  return `
  <g>
    <circle cx="${cx}" cy="${headCy}" r="${r}" fill="#FFFFFF" stroke="${stroke}" stroke-width="1.8"/>
    <line x1="${cx}" y1="${neckY}" x2="${cx}" y2="${torsoEnd}" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round"/>
    <line x1="${cx - armSpan}" y1="${armY}" x2="${cx + armSpan}" y2="${armY}" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round"/>
    <line x1="${cx}" y1="${torsoEnd}" x2="${cx - legSpan}" y2="${footY}" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round"/>
    <line x1="${cx}" y1="${torsoEnd}" x2="${cx + legSpan}" y2="${footY}" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round"/>
    ${textLines(cx, labelY, labelLines, { size: 13.5, weight: 700, fill: PALETTE.ink, lineHeight: 1.25 })}
  </g>`;
}

export function drawUseCase(cx, cy, rx, ry, labelLines, {
  fill = "#FFFFFF",
  stroke = PALETTE.stroke,
  strokeWidth = 1.6,
  fontSize = 13,
  fontWeight = 500,
} = {}) {
  return `
  <g>
    <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}"/>
    ${textLines(cx, cy, labelLines, { size: fontSize, weight: fontWeight, fill: PALETTE.ink, lineHeight: 1.25 })}
  </g>`;
}

export function drawPackage(x, y, w, h, title, {
  tabW = 200,
  tabH = 26,
  fill = "#FFFFFF",
  tabFill = "#FFFFFF",
  stroke = PALETTE.stroke,
} = {}) {
  return `
  <g>
    <path d="M ${x} ${y + 3} Q ${x} ${y} ${x + 3} ${y} L ${x + tabW - 10} ${y} L ${x + tabW} ${y + tabH} L ${x} ${y + tabH} Z" fill="${tabFill}" stroke="${stroke}" stroke-width="1.3"/>
    <rect x="${x}" y="${y + tabH}" width="${w}" height="${h - tabH}" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/>
    <text x="${x + 12}" y="${y + tabH / 2}" dominant-baseline="central" font-size="13" font-weight="700" fill="${PALETTE.ink}">${esc(title)}</text>
  </g>`;
}

export function drawFlowRect(cx, cy, w, h, lines, {
  rx = 4,
  fill = "#FFFFFF",
  stroke = PALETTE.stroke,
  strokeWidth = 1.6,
  fontSize = 13.5,
  fontWeight = 500,
  textFill = PALETTE.ink,
  dashed = false,
} = {}) {
  const x = cx - w / 2;
  const y = cy - h / 2;
  const dashAttr = dashed ? ' stroke-dasharray="6 4"' : "";
  return `
  <g>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}"${dashAttr}/>
    ${textLines(cx, cy, lines, { size: fontSize, weight: fontWeight, fill: textFill, lineHeight: 1.32 })}
  </g>`;
}

export function drawDiamond(cx, cy, w, h, lines, {
  fill = "#FFFFFF",
  stroke = PALETTE.stroke,
  strokeWidth = 1.6,
  fontSize = 13,
  fontWeight = 600,
} = {}) {
  const hw = w / 2;
  const hh = h / 2;
  const pts = `${cx},${cy - hh} ${cx + hw},${cy} ${cx},${cy + hh} ${cx - hw},${cy}`;
  return `
  <g>
    <polygon points="${pts}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}" stroke-linejoin="round"/>
    ${textLines(cx, cy, lines, { size: fontSize, weight: fontWeight, fill: PALETTE.ink, lineHeight: 1.25 })}
  </g>`;
}

/** Render edge label with white stroke halo so text crossing connector lines stays crisp. */
export function drawEdgeLabel(cx, cy, lines, {
  size = 12,
  weight = 600,
  fill = PALETTE.ink,
  cls = "halo",
} = {}) {
  return textLines(cx, cy, lines, {
    size,
    weight,
    fill,
    lineHeight: 1.2,
    cls,
  });
}
