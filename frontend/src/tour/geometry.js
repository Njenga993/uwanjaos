// Pure layout maths for the tour popover, kept apart so it is easy to check.

export function padRect(rect, pad) {
  return {
    top: rect.top - pad,
    left: rect.left - pad,
    right: rect.right + pad,
    bottom: rect.bottom + pad,
    width: rect.width + pad * 2,
    height: rect.height + pad * 2,
  };
}

const clamp = (value, low, high) => Math.max(low, Math.min(value, high));

// Where to put the popover (size = {w, h}) beside the highlighted rect, inside a
// viewport of vw x vh. No rect means a centred card.
export function placePopover(rect, size, vw, vh, gap = 14, margin = 12) {
  const w = Math.min(size.w, vw - margin * 2);
  const h = Math.min(size.h, vh - margin * 2);

  if (!rect) {
    return {
      side: "center",
      left: Math.round((vw - w) / 2),
      top: Math.round(Math.max(margin, (vh - h) / 2)),
    };
  }

  const room = {
    bottom: vh - margin - rect.bottom - gap,
    top: rect.top - margin - gap,
    right: vw - margin - rect.right - gap,
    left: rect.left - margin - gap,
  };
  const fits = {
    bottom: room.bottom >= h,
    top: room.top >= h,
    right: room.right >= w,
    left: room.left >= w,
  };

  // Something narrow on the left edge (the sidebar) reads best with the card beside it.
  const beside = rect.right < vw * 0.35 && rect.height < vh * 0.6;
  const order = beside ? ["right", "bottom", "top", "left"] : ["bottom", "top", "right", "left"];
  const side = order.find((s) => fits[s]);

  const centreX = rect.left + rect.width / 2 - w / 2;
  const centreY = rect.top + rect.height / 2 - h / 2;

  if (side === "bottom") return { side, left: Math.round(clamp(centreX, margin, vw - w - margin)), top: Math.round(rect.bottom + gap) };
  if (side === "top") return { side, left: Math.round(clamp(centreX, margin, vw - w - margin)), top: Math.round(rect.top - gap - h) };
  if (side === "right") return { side, left: Math.round(rect.right + gap), top: Math.round(clamp(centreY, margin, vh - h - margin)) };
  if (side === "left") return { side, left: Math.round(rect.left - gap - w), top: Math.round(clamp(centreY, margin, vh - h - margin)) };

  // A very tall target leaves no room beside it: sit the card at the bottom of the screen.
  return { side: "over", left: Math.round(clamp(centreX, margin, vw - w - margin)), top: Math.round(vh - h - margin) };
}
