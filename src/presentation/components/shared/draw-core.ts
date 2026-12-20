// Each ribbon is a family of projected curves with a shared waist.
// Draw in groups to keep the number of canvas compositing operations bounded.
export function mountCore(
  el: HTMLCanvasElement,
  compact: boolean,
  selected: { current: number | null },
) {
  const ctx = el.getContext("2d");
  if (!ctx) return;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const low = navigator.hardwareConcurrency <= 4;
  const palette = getComputedStyle(el);
  const colors = ["electric", "ice", "violet", "sky"].map((key) =>
    palette.getPropertyValue("--" + key).trim(),
  );
  let visible = false,
    frame = 0,
    last = 0,
    time = 0,
    width = 0,
    height = 0,
    x = 0,
    y = 0,
    tx = 0,
    ty = 0;
  let frameBudget = low ? 45 : 16;
  const alpha = [1, 1, 1, 1];
  function draw(now: number) {
    if (!ctx) return;
    frame = 0;
    if (!visible || document.hidden) return;
    const still = motion.matches || compact || el.dataset.paused === "true";
    if (!still) frame = requestAnimationFrame(draw);
    if (!still && last && now - last < frameBudget) return;
    const started = performance.now();
    time += still ? 0 : Math.min(64, now - last) * 0.00032;
    last = now;
    x += (tx - x) * 0.065;
    y += (ty - y) * 0.065;
    ctx.clearRect(0, 0, width, height);
    const center = width * (0.5 + x * 0.045);
    const mid = height * (0.52 + y * 0.09);
    const lines = low || compact ? 24 : 42;
    const samples = Math.min(220, Math.ceil(width / (low ? 9 : 6)));
    ctx.globalCompositeOperation = "lighter";
    const glow = ctx.createRadialGradient(center, mid, 0, center, mid, height * 0.62);
    glow.addColorStop(0, "#95ecffcc");
    glow.addColorStop(0.04, "#48beff88");
    glow.addColorStop(0.27, "#135ffd38");
    glow.addColorStop(1, "#064eff00");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, width, height);
    colors.forEach((color, k) => {
      const target = selected.current === null || selected.current === k ? 1 : 0.1;
      const weight = (alpha[k] = still ? target : alpha[k]! + (target - alpha[k]!) * 0.15);
      const phase = [0, 1.25, 3.25, 4.8][k]! + 0.45 * Math.sin(time + k);
      const points = [];
      for (let i = 0; i <= samples; i++) {
        const u = i / samples,
          r = (u - center / width) * 2;
        const fold = Math.sin(r * 3.88);
        const a = phase + 2.3 * r + 0.28 * Math.cos(5 * r - time);
        const offset =
          0.29 * fold * Math.cos(a) + 0.08 * Math.sin(r * 7.6) * Math.sin(phase + time);
        const twist =
          0.16 * Math.sin(r * 4.2) * Math.sin(a + 2 * r + time * 0.7) +
          0.028 * Math.cos(7 * r + phase);
        const bend = 0.09 * Math.sin(6 * r + time + k) * fold;
        points.push([u * width, mid + height * offset, height * twist, height * bend] as const);
      }
      ctx.strokeStyle = color;
      for (let group = 0; group < 5; group++) {
        ctx.beginPath();
        const haze = group < 2;
        const count = haze ? 1 : lines / 3;
        for (let j = 0; j < count; j++) {
          const f = haze ? -0.86 : (2 * ((group - 2) * count + j)) / lines - 1;
          let first = true;
          for (const [px, py, slope, bow] of points) {
            const v = py + slope * f + bow * f * f;
            if (first) ctx.moveTo(px, v);
            else ctx.lineTo(px, v);
            first = false;
          }
        }
        ctx.lineWidth = [23, 6, 1.04, 0.72, 0.64][group]!;
        ctx.globalAlpha = weight * [0.036, 0.09, 0.52, 0.29, 0.21][group]!;
        ctx.stroke();
      }
    });
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
    // Leave time for input and rendering when the line work is expensive.
    if (!low && !still) frameBudget = performance.now() - started > 8 ? 30 : 16;
  }
  function refresh() {
    cancelAnimationFrame(frame);
    last = 0;
    frame = requestAnimationFrame(draw);
  }
  const resize = new ResizeObserver(() => {
    width = el.clientWidth;
    height = el.clientHeight;
    const ratio = Math.min(devicePixelRatio, low ? 1 : 1.5);
    el.width = width * ratio;
    el.height = height * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    refresh();
  });
  const view = new IntersectionObserver(([e]) => {
    visible = !!e?.isIntersecting;
    refresh();
  });
  function move(e: PointerEvent) {
    if (!motion.matches && !compact && el.dataset.paused !== "true") {
      tx = e.offsetX / width - 0.5;
      ty = e.offsetY / height - 0.5;
    }
  }
  function reset() {
    tx = ty = 0;
  }
  resize.observe(el);
  view.observe(el);
  el.addEventListener("pointermove", move);
  el.addEventListener("pointerleave", reset);
  el.addEventListener("highlight", refresh);
  motion.addEventListener("change", refresh);
  document.addEventListener("visibilitychange", refresh);
  return () => {
    cancelAnimationFrame(frame);
    resize.disconnect();
    view.disconnect();
    el.removeEventListener("pointermove", move);
    el.removeEventListener("pointerleave", reset);
    el.removeEventListener("highlight", refresh);
    motion.removeEventListener("change", refresh);
    document.removeEventListener("visibilitychange", refresh);
  };
}
