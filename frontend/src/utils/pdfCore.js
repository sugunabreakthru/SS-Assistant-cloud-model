import * as echarts from "echarts";

// Landscape A4 dimensions (pt) — matches wide multi-column Dashboard & Analytics layouts
export const PAGE_W = 841.89;
export const PAGE_H = 595.28;
export const MARGIN_X = 30;
export const MARGIN_TOP = 26;
export const MARGIN_BOTTOM = 30;
export const CONTENT_W = PAGE_W - MARGIN_X * 2;

const textEncoder = new TextEncoder();

export function hexToRgb(hex) {
  const clean = String(hex || "#0f172a").replace("#", "").trim();
  const full =
    clean.length === 3
      ? clean
          .split("")
          .map((c) => c + c)
          .join("")
      : clean.padEnd(6, "0").slice(0, 6);
  const n = parseInt(full, 16);
  if (Number.isNaN(n)) return [0.06, 0.09, 0.16];
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

export function toPdfAscii(input) {
  return String(input ?? "")
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/\u20B9/g, "Rs.")
    .replace(/\u25B2/g, "+")
    .replace(/\u25BC/g, "-")
    .replace(/\u2022/g, "|")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/[^\x20-\x7E]/g, " ");
}

export function pdfStr(input) {
  return `(${toPdfAscii(input)
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)")})`;
}

export function fmtNum(val, decimals = 0) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "0";
  return n.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function measureTextWidth(text, fontSize, bold = false) {
  const s = toPdfAscii(text);
  let units = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if ("iIl1.,|!':; ".includes(ch)) units += 0.29;
    else if ("mwMW@%".includes(ch)) units += 0.83;
    else if (ch >= "0" && ch <= "9") units += 0.56;
    else if (ch >= "A" && ch <= "Z") units += 0.67;
    else units += 0.51;
  }
  return units * fontSize * (bold ? 1.05 : 1.0);
}

export function fitText(text, maxWidth, fontSize, bold = false) {
  const clean = toPdfAscii(text).trim();
  if (!clean) return "";
  if (maxWidth <= 4) return "";
  if (measureTextWidth(clean, fontSize, bold) <= maxWidth) return clean;
  let cut = clean;
  while (cut.length > 1 && measureTextWidth(`${cut}...`, fontSize, bold) > maxWidth) {
    cut = cut.slice(0, -1);
  }
  return `${cut}...`;
}

export function wrapText(text, maxWidth, fontSize, bold = false) {
  const words = toPdfAscii(text).split(/\s+/).filter(Boolean);
  if (!words.length) return [""];
  const lines = [];
  let current = "";
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (!current || measureTextWidth(candidate, fontSize, bold) <= maxWidth) {
      current = candidate;
    } else {
      lines.push(current);
      current = fitText(word, maxWidth, fontSize, bold);
    }
  }
  if (current) lines.push(current);
  return lines;
}

export function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

/**
 * Parses a JPEG data URL into raw bytes and extracts pixel dimensions from SOF markers.
 */
export function parseJpegDataUrl(dataUrl) {
  if (!dataUrl || typeof dataUrl !== "string") return null;
  const commaIdx = dataUrl.indexOf(",");
  if (commaIdx === -1) return null;
  const b64 = dataUrl.slice(commaIdx + 1);
  const binStr = atob(b64);
  const bytes = new Uint8Array(binStr.length);
  for (let i = 0; i < binStr.length; i++) {
    bytes[i] = binStr.charCodeAt(i);
  }

  // Verify JPEG SOI (0xFF 0xD8)
  if (bytes.length < 4 || bytes[0] !== 0xff || bytes[1] !== 0xd8) {
    return null;
  }

  let width = 0;
  let height = 0;
  let offset = 2;
  while (offset + 4 < bytes.length) {
    if (bytes[offset] !== 0xff) {
      offset += 1;
      continue;
    }
    const marker = bytes[offset + 1];
    // Skip padding 0xFF bytes or standalone markers
    if (marker === 0xff) {
      offset += 1;
      continue;
    }
    if (marker === 0xd8 || marker === 0xd9 || (marker >= 0xd0 && marker <= 0xd7) || marker === 0x01) {
      offset += 2;
      continue;
    }
    if (offset + 4 >= bytes.length) break;
    const segLen = (bytes[offset + 2] << 8) | bytes[offset + 3];
    // SOF0..SOF3, SOF5..SOF7, SOF9..SOF11, SOF13..SOF15
    if (
      (marker >= 0xc0 && marker <= 0xc3) ||
      (marker >= 0xc5 && marker <= 0xc7) ||
      (marker >= 0xc9 && marker <= 0xcb) ||
      (marker >= 0xcd && marker <= 0xcf)
    ) {
      if (offset + 9 <= bytes.length) {
        height = (bytes[offset + 5] << 8) | bytes[offset + 6];
        width = (bytes[offset + 7] << 8) | bytes[offset + 8];
      }
      break;
    }
    if (segLen < 2) break;
    offset += 2 + segLen;
  }

  if (!width || !height) return null;
  return { bytes, width, height };
}

/**
 * Synchronously renders an ECharts option in an offscreen canvas at high DPI
 * and returns parsed JPEG info ready for embedding in PdfDocBuilder.
 */
export function renderEChartToJpeg(
  option,
  { width = 520, height = 285, pixelRatio = 3, quality = 0.96, backgroundColor = "#ffffff" } = {}
) {
  if (!option || typeof document === "undefined") return null;
  const host = document.createElement("div");
  host.style.cssText = `position:fixed;left:-99999px;top:0;width:${width}px;height:${height}px;pointer-events:none;opacity:0;`;
  document.body.appendChild(host);

  let chart = null;
  try {
    chart = echarts.init(host, null, { renderer: "canvas", width, height });
    chart.setOption({ ...option, animation: false }, true);
    const canvas = chart.renderToCanvas({ pixelRatio, backgroundColor });
    const dataUrl = canvas.toDataURL("image/jpeg", quality);
    return parseJpegDataUrl(dataUrl);
  } catch {
    return null;
  } finally {
    if (chart) {
      try {
        chart.dispose();
      } catch {}
    }
    host.remove();
  }
}

function concatUint8Arrays(chunks) {
  let total = 0;
  for (const c of chunks) total += c.length;
  const out = new Uint8Array(total);
  let pos = 0;
  for (const c of chunks) {
    out.set(c, pos);
    pos += c.length;
  }
  return out;
}

export class PdfDocBuilder {
  constructor() {
    this.pages = [];
    this.images = []; // { name, bytes, width, height }
    this.cmds = [];
    this.pageImages = new Set();
    this.y = PAGE_H - MARGIN_TOP;
    this.newPage();
  }

  newPage() {
    if (this.cmds.length) {
      this.pages.push({ cmds: this.cmds, imageNames: Array.from(this.pageImages) });
    }
    this.cmds = [];
    this.pageImages = new Set();
    this.y = PAGE_H - MARGIN_TOP;
  }

  ensureSpace(heightNeeded) {
    if (this.y - heightNeeded < MARGIN_BOTTOM) {
      this.newPage();
      return true;
    }
    return false;
  }

  registerJpeg(jpegInfo) {
    if (!jpegInfo || !jpegInfo.bytes || !jpegInfo.width || !jpegInfo.height) return null;
    const idx = this.images.length + 1;
    const name = `Im${idx}`;
    this.images.push({ name, ...jpegInfo });
    return name;
  }

  drawJpeg(jpegInfo, x, yTop, w, h) {
    const name = this.registerJpeg(jpegInfo);
    if (!name) return false;
    this.pageImages.add(name);
    const yBottom = yTop - h;
    this.cmds.push(
      "q",
      `${w.toFixed(2)} 0 0 ${h.toFixed(2)} ${x.toFixed(2)} ${yBottom.toFixed(2)} cm`,
      `/${name} Do`,
      "Q"
    );
    return true;
  }

  rectFill(x, yTop, w, h, rgb) {
    const [r, g, b] = rgb;
    this.cmds.push(
      `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg`,
      `${x.toFixed(2)} ${(yTop - h).toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re f`
    );
  }

  rectStroke(x, yTop, w, h, rgb, lineWidth = 0.75) {
    const [r, g, b] = rgb;
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG`,
      `${x.toFixed(2)} ${(yTop - h).toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re S`
    );
  }

  _roundedRectPath(x, yTop, w, h, r) {
    const rad = Math.max(0, Math.min(r, w / 2, h / 2));
    if (rad <= 0.1) {
      this.cmds.push(`${x.toFixed(2)} ${(yTop - h).toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re`);
      return;
    }
    const k = 0.5522847498 * rad;
    const yBot = yTop - h;
    const xRight = x + w;
    this.cmds.push(
      `${(x + rad).toFixed(2)} ${yTop.toFixed(2)} m`,
      `${(xRight - rad).toFixed(2)} ${yTop.toFixed(2)} l`,
      `${(xRight - rad + k).toFixed(2)} ${yTop.toFixed(2)} ${xRight.toFixed(2)} ${(yTop - rad + k).toFixed(2)} ${xRight.toFixed(2)} ${(yTop - rad).toFixed(2)} c`,
      `${xRight.toFixed(2)} ${(yBot + rad).toFixed(2)} l`,
      `${xRight.toFixed(2)} ${(yBot + rad - k).toFixed(2)} ${(xRight - rad + k).toFixed(2)} ${yBot.toFixed(2)} ${(xRight - rad).toFixed(2)} ${yBot.toFixed(2)} c`,
      `${(x + rad).toFixed(2)} ${yBot.toFixed(2)} l`,
      `${(x + rad - k).toFixed(2)} ${yBot.toFixed(2)} ${x.toFixed(2)} ${(yBot + rad - k).toFixed(2)} ${x.toFixed(2)} ${(yBot + rad).toFixed(2)} c`,
      `${x.toFixed(2)} ${(yTop - rad).toFixed(2)} l`,
      `${x.toFixed(2)} ${(yTop - rad + k).toFixed(2)} ${(x + rad - k).toFixed(2)} ${yTop.toFixed(2)} ${(x + rad).toFixed(2)} ${yTop.toFixed(2)} c`
    );
  }

  roundedRectFill(x, yTop, w, h, r, rgb) {
    const [cr, cg, cb] = rgb;
    this.cmds.push(`${cr.toFixed(3)} ${cg.toFixed(3)} ${cb.toFixed(3)} rg`);
    this._roundedRectPath(x, yTop, w, h, r);
    this.cmds.push("f");
  }

  roundedRectStroke(x, yTop, w, h, r, rgb, lineWidth = 0.75) {
    const [cr, cg, cb] = rgb;
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${cr.toFixed(3)} ${cg.toFixed(3)} ${cb.toFixed(3)} RG`
    );
    this._roundedRectPath(x, yTop, w, h, r);
    this.cmds.push("S");
  }

  roundedCard(x, yTop, w, h, r, fillRgb, strokeRgb, lineWidth = 0.8) {
    const [fr, fg, fb] = fillRgb;
    const [sr, sg, sb] = strokeRgb;
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${fr.toFixed(3)} ${fg.toFixed(3)} ${fb.toFixed(3)} rg`,
      `${sr.toFixed(3)} ${sg.toFixed(3)} ${sb.toFixed(3)} RG`
    );
    this._roundedRectPath(x, yTop, w, h, r);
    this.cmds.push("B");
  }

  line(x1, y1, x2, y2, rgb, lineWidth = 0.6, dashed = false) {
    const [r, g, b] = rgb;
    if (dashed) this.cmds.push("[3 2] 0 d");
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG`,
      `${x1.toFixed(2)} ${y1.toFixed(2)} m ${x2.toFixed(2)} ${y2.toFixed(2)} l S`
    );
    if (dashed) this.cmds.push("[] 0 d");
  }

  circleFill(cx, cy, r, rgb, strokeRgb = null, lineWidth = 0.8) {
    const k = 0.5522847498 * r;
    const [fr, fg, fb] = rgb;
    this.cmds.push(`${fr.toFixed(3)} ${fg.toFixed(3)} ${fb.toFixed(3)} rg`);
    if (strokeRgb) {
      const [sr, sg, sb] = strokeRgb;
      this.cmds.push(
        `${lineWidth.toFixed(2)} w`,
        `${sr.toFixed(3)} ${sg.toFixed(3)} ${sb.toFixed(3)} RG`
      );
    }
    this.cmds.push(
      `${(cx + r).toFixed(2)} ${cy.toFixed(2)} m`,
      `${(cx + r).toFixed(2)} ${(cy + k).toFixed(2)} ${(cx + k).toFixed(2)} ${(cy + r).toFixed(2)} ${cx.toFixed(2)} ${(cy + r).toFixed(2)} c`,
      `${(cx - k).toFixed(2)} ${(cy + r).toFixed(2)} ${(cx - r).toFixed(2)} ${(cy + k).toFixed(2)} ${(cx - r).toFixed(2)} ${cy.toFixed(2)} c`,
      `${(cx - r).toFixed(2)} ${(cy - k).toFixed(2)} ${(cx - k).toFixed(2)} ${(cy - r).toFixed(2)} ${cx.toFixed(2)} ${(cy - r).toFixed(2)} c`,
      `${(cx + k).toFixed(2)} ${(cy - r).toFixed(2)} ${(cx + r).toFixed(2)} ${(cy - k).toFixed(2)} ${(cx + r).toFixed(2)} ${cy.toFixed(2)} c`,
      strokeRgb ? "B" : "f"
    );
  }

  circleStroke(cx, cy, r, rgb, lineWidth = 1.0) {
    const k = 0.5522847498 * r;
    const [sr, sg, sb] = rgb;
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${sr.toFixed(3)} ${sg.toFixed(3)} ${sb.toFixed(3)} RG`,
      `${(cx + r).toFixed(2)} ${cy.toFixed(2)} m`,
      `${(cx + r).toFixed(2)} ${(cy + k).toFixed(2)} ${(cx + k).toFixed(2)} ${(cy + r).toFixed(2)} ${cx.toFixed(2)} ${(cy + r).toFixed(2)} c`,
      `${(cx - k).toFixed(2)} ${(cy + r).toFixed(2)} ${(cx - r).toFixed(2)} ${(cy + k).toFixed(2)} ${(cx - r).toFixed(2)} ${cy.toFixed(2)} c`,
      `${(cx - r).toFixed(2)} ${(cy - k).toFixed(2)} ${(cx - k).toFixed(2)} ${(cy - r).toFixed(2)} ${cx.toFixed(2)} ${(cy - r).toFixed(2)} c`,
      `${(cx + k).toFixed(2)} ${(cy - r).toFixed(2)} ${(cx + r).toFixed(2)} ${(cy - k).toFixed(2)} ${(cx + r).toFixed(2)} ${cy.toFixed(2)} c`,
      "S"
    );
  }

  polygon(points, fillRgb, strokeRgb = null, lineWidth = 0.9) {
    if (!points || points.length < 3) return;
    if (fillRgb) {
      const [fr, fg, fb] = fillRgb;
      this.cmds.push(`${fr.toFixed(3)} ${fg.toFixed(3)} ${fb.toFixed(3)} rg`);
    }
    if (strokeRgb) {
      const [sr, sg, sb] = strokeRgb;
      this.cmds.push(
        `${lineWidth.toFixed(2)} w`,
        `${sr.toFixed(3)} ${sg.toFixed(3)} ${sb.toFixed(3)} RG`
      );
    }
    this.cmds.push(`${points[0][0].toFixed(2)} ${points[0][1].toFixed(2)} m`);
    for (let i = 1; i < points.length; i++) {
      this.cmds.push(`${points[i][0].toFixed(2)} ${points[i][1].toFixed(2)} l`);
    }
    this.cmds.push("h");
    this.cmds.push(fillRgb && strokeRgb ? "B" : fillRgb ? "f" : "S");
  }

  bezierCurve(x0, y0, x1, y1, x2, y2, x3, y3, rgb, lineWidth = 0.9) {
    const [r, g, b] = rgb;
    this.cmds.push(
      `${lineWidth.toFixed(2)} w`,
      `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG`,
      `${x0.toFixed(2)} ${y0.toFixed(2)} m`,
      `${x1.toFixed(2)} ${y1.toFixed(2)} ${x2.toFixed(2)} ${y2.toFixed(2)} ${x3.toFixed(2)} ${y3.toFixed(2)} c S`
    );
  }

  text(
    txt,
    x,
    yBaseline,
    { size = 9.0, bold = false, color = [0.06, 0.09, 0.16], align = "left", boxW = 0 } = {}
  ) {
    const safe = toPdfAscii(txt);
    if (!safe) return;
    const fontRef = bold ? "/F2" : "/F1";
    const [r, g, b] = color;
    let drawX = x;
    if (align === "right" && boxW > 0) {
      drawX = x + boxW - measureTextWidth(safe, size, bold);
    } else if (align === "center" && boxW > 0) {
      drawX = x + (boxW - measureTextWidth(safe, size, bold)) / 2;
    }
    this.cmds.push(
      "BT",
      `${fontRef} ${size.toFixed(2)} Tf`,
      `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg`,
      `1 0 0 1 ${drawX.toFixed(2)} ${yBaseline.toFixed(2)} Tm`,
      `${pdfStr(safe)} Tj`,
      "ET"
    );
  }

  pill(
    txt,
    x,
    yTop,
    {
      h = 14,
      padX = 6,
      r = 4,
      bgRgb = [0.94, 0.96, 0.98],
      borderRgb = null,
      textRgb = [0.15, 0.2, 0.3],
      fontSize = 7.2,
      bold = true,
      fixedW = 0,
    } = {}
  ) {
    const safe = toPdfAscii(txt);
    const w = fixedW > 0 ? fixedW : measureTextWidth(safe, fontSize, bold) + padX * 2;
    if (borderRgb) {
      this.roundedCard(x, yTop, w, h, r, bgRgb, borderRgb, 0.65);
    } else {
      this.roundedRectFill(x, yTop, w, h, r, bgRgb);
    }
    this.text(safe, x, yTop - h / 2 - fontSize * 0.34, {
      size: fontSize,
      bold,
      color: textRgb,
      align: "center",
      boxW: w,
    });
    return { w, h };
  }

  drawBanner({ title, meta, generated }) {
    const bannerH = 44;
    this.roundedRectFill(MARGIN_X, this.y, CONTENT_W, bannerH, 6, [0.075, 0.114, 0.2]);
    this.rectFill(MARGIN_X, this.y, CONTENT_W, 3.2, [0.941, 0.353, 0.133]);
    this.text(title, MARGIN_X + 14, this.y - 19, {
      size: 12.5,
      bold: true,
      color: [1, 1, 1],
    });
    this.text(fitText(meta, CONTENT_W - 180, 8.2), MARGIN_X + 14, this.y - 34, {
      size: 8.2,
      color: [0.8, 0.85, 0.92],
    });
    if (generated) {
      this.text(generated, MARGIN_X, this.y - 19, {
        size: 7.5,
        color: [0.68, 0.75, 0.84],
        align: "right",
        boxW: CONTENT_W - 14,
      });
    }
    this.y -= bannerH + 10;
  }

  sectionTitle(title, subtitle = "", badge = null) {
    this.ensureSpace(38);
    this.y -= 4;
    this.rectFill(MARGIN_X, this.y, 3.5, 13, [0.941, 0.353, 0.133]);
    this.text(title, MARGIN_X + 9, this.y - 10, {
      size: 10.5,
      bold: true,
      color: [0.059, 0.09, 0.165],
    });
    if (badge && badge.text) {
      const titleW = measureTextWidth(title, 10.5, true);
      this.pill(badge.text, MARGIN_X + 16 + titleW, this.y + 1, {
        h: 13.5,
        padX: 6,
        r: 3.5,
        bgRgb: badge.bgRgb || [0.937, 0.965, 1],
        borderRgb: badge.borderRgb || [0.749, 0.859, 0.996],
        textRgb: badge.textRgb || [0.114, 0.306, 0.847],
        fontSize: 6.9,
      });
    }
    if (subtitle) {
      this.text(subtitle, MARGIN_X + 10, this.y - 10, {
        size: 8.2,
        color: [0.39, 0.45, 0.55],
        align: "right",
        boxW: CONTENT_W - 12,
      });
    }
    this.y -= 17;
  }

  table(
    columns,
    rows,
    {
      startX = MARGIN_X,
      totalW = CONTENT_W,
      headerH = 19,
      rowH = 16.5,
      fontSize = 8.0,
      headerFontSize = 7.8,
      padX = 4.5,
      rowBgFn = null,
      footerRow = null,
      keepHeaderWithRows = true,
      groupDividerCols = null,
    } = {}
  ) {
    const dividerOffsets = [];
    if (Array.isArray(groupDividerCols) && groupDividerCols.length > 0) {
      const divSet = new Set(groupDividerCols);
      let accX = startX;
      columns.forEach((col, ci) => {
        if (divSet.has(ci)) dividerOffsets.push(accX);
        accX += col.w;
      });
    }

    const drawHeader = () => {
      this.rectFill(startX, this.y, totalW, headerH, [0.955, 0.968, 0.982]);
      this.rectStroke(startX, this.y, totalW, headerH, [0.83, 0.87, 0.92], 0.55);
      let cx = startX;
      for (const col of columns) {
        const label = fitText(col.label, col.w - padX * 2, headerFontSize, true);
        this.text(label, cx + padX, this.y - headerH / 2 - headerFontSize * 0.34, {
          size: headerFontSize,
          bold: true,
          color: [0.24, 0.3, 0.39],
          align: col.align || "left",
          boxW: col.w - padX * 2,
        });
        cx += col.w;
      }
      for (const dx of dividerOffsets) {
        this.line(dx, this.y, dx, this.y - headerH, [0.8, 0.85, 0.9], 0.55);
      }
      this.y -= headerH;
    };

    if (keepHeaderWithRows) {
      this.ensureSpace(headerH + rowH);
    }
    drawHeader();

    const renderDataRow = (row, idx, isFooter = false) => {
      if (this.y - rowH < MARGIN_BOTTOM) {
        this.newPage();
        drawHeader();
      }
      const bg = isFooter
        ? [0.937, 0.957, 0.98]
        : rowBgFn
          ? rowBgFn(row, idx)
          : idx % 2 === 1
            ? [0.985, 0.99, 0.996]
            : null;
      if (bg) {
        this.rectFill(startX, this.y, totalW, rowH, bg);
      }
      this.line(
        startX,
        this.y - rowH,
        startX + totalW,
        this.y - rowH,
        isFooter ? [0.78, 0.83, 0.9] : [0.89, 0.92, 0.95],
        isFooter ? 0.65 : 0.42
      );
      for (const dx of dividerOffsets) {
        this.line(dx, this.y, dx, this.y - rowH, [0.82, 0.86, 0.91], 0.5);
      }
      let cx = startX;
      columns.forEach((col, ci) => {
        const cell = row[ci];
        if (cell && typeof cell === "object" && cell.pill) {
          const pillW = Math.min(col.w - padX * 2, Math.max(36, measureTextWidth(cell.text, fontSize - 0.6, true) + 10));
          const px =
            (col.align || "left") === "right"
              ? cx + col.w - padX - pillW
              : (col.align || "left") === "center"
                ? cx + (col.w - pillW) / 2
                : cx + padX;
          this.pill(cell.text, px, this.y - (rowH - 12.5) / 2, {
            h: 12.5,
            r: 3,
            fixedW: pillW,
            bgRgb: cell.bgRgb,
            borderRgb: cell.borderRgb || null,
            textRgb: cell.textRgb,
            fontSize: fontSize - 0.7,
            bold: true,
          });
        } else {
          const val = cell && typeof cell === "object" ? cell.text : cell ?? "";
          const isBold = isFooter || Boolean(col.bold) || Boolean(cell && cell.bold);
          const color = (cell && cell.color) || [0.09, 0.13, 0.21];
          const txt = fitText(val, col.w - padX * 2, fontSize, isBold);
          this.text(txt, cx + padX, this.y - rowH / 2 - fontSize * 0.34, {
            size: fontSize,
            bold: isBold,
            color,
            align: col.align || "left",
            boxW: col.w - padX * 2,
          });
        }
        cx += col.w;
      });
      this.y -= rowH;
    };

    rows.forEach((row, idx) => renderDataRow(row, idx, false));
    if (footerRow) {
      renderDataRow(footerRow, rows.length, true);
    }
    this.y -= 8;
  }

  toPdfUint8Array(footerPrefix = "Sakthi Sugars") {
    if (this.cmds.length || this.pages.length === 0) {
      this.pages.push({ cmds: this.cmds, imageNames: Array.from(this.pageImages) });
    }
    const totalPages = this.pages.length;

    // Append footers to each page's command stream
    this.pages.forEach((page, idx) => {
      const savedCmds = this.cmds;
      this.cmds = page.cmds;
      this.line(MARGIN_X, MARGIN_BOTTOM - 9, MARGIN_X + CONTENT_W, MARGIN_BOTTOM - 9, [0.84, 0.87, 0.91], 0.5);
      this.text(footerPrefix, MARGIN_X, MARGIN_BOTTOM - 20, {
        size: 7.8,
        color: [0.42, 0.48, 0.57],
      });
      this.text(`Page ${idx + 1} of ${totalPages}`, MARGIN_X, MARGIN_BOTTOM - 20, {
        size: 7.8,
        color: [0.42, 0.48, 0.57],
        align: "right",
        boxW: CONTENT_W,
      });
      this.cmds = savedCmds;
    });

    // Build PDF objects as Uint8Array parts so binary JPEG XObjects keep exact byte offsets
    // 1: Catalog, 2: Pages, 3: Helvetica, 4: Helvetica-Bold
    const objChunks = new Array(4);
    objChunks[0] = textEncoder.encode("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n");
    objChunks[1] = new Uint8Array(0); // placeholder for object 2
    objChunks[2] = textEncoder.encode("3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n");
    objChunks[3] = textEncoder.encode("4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n");

    let nextId = 5;
    const imageObjMap = new Map();
    for (const img of this.images) {
      const imgId = nextId++;
      imageObjMap.set(img.name, imgId);
      const header = textEncoder.encode(
        `${imgId} 0 obj\n<< /Type /XObject /Subtype /Image /Width ${img.width} /Height ${img.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${img.bytes.length} >>\nstream\n`
      );
      const footer = textEncoder.encode("\nendstream\nendobj\n");
      objChunks.push(concatUint8Arrays([header, img.bytes, footer]));
    }

    const pageObjIds = [];
    for (const page of this.pages) {
      const streamBody = page.cmds.join("\n") + "\n";
      const streamBytes = textEncoder.encode(streamBody);
      const contentId = nextId++;
      const pageId = nextId++;

      objChunks.push(
        textEncoder.encode(
          `${contentId} 0 obj\n<< /Length ${streamBytes.length} >>\nstream\n${streamBody}endstream\nendobj\n`
        )
      );

      const xobjEntries = page.imageNames
        .filter((name) => imageObjMap.has(name))
        .map((name) => `/${name} ${imageObjMap.get(name)} 0 R`)
        .join(" ");
      const xobjDict = xobjEntries ? ` /XObject << ${xobjEntries} >>` : "";

      objChunks.push(
        textEncoder.encode(
          `${pageId} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W.toFixed(2)} ${PAGE_H.toFixed(2)}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >>${xobjDict} >> /Contents ${contentId} 0 R >>\nendobj\n`
        )
      );
      pageObjIds.push(pageId);
    }

    objChunks[1] = textEncoder.encode(
      `2 0 obj\n<< /Type /Pages /Kids [${pageObjIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pageObjIds.length} >>\nendobj\n`
    );

    const parts = [textEncoder.encode("%PDF-1.4\n")];
    let byteCursor = parts[0].length;
    const offsets = [0];

    for (const chunk of objChunks) {
      offsets.push(byteCursor);
      parts.push(chunk);
      byteCursor += chunk.length;
    }

    const xrefStart = byteCursor;
    let xref = `xref\n0 ${objChunks.length + 1}\n`;
    xref += "0000000000 65535 f \n";
    for (let i = 1; i <= objChunks.length; i++) {
      xref += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
    }
    xref += `trailer\n<< /Size ${objChunks.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF\n`;
    parts.push(textEncoder.encode(xref));

    return concatUint8Arrays(parts);
  }
}
