const $ = (id) => document.getElementById(id);
const names = {
  recovery: [
    "Recovery after a loss",
    "One tick early",
    "After a loss at tick 5, the faulty register keeps one bit. Four good frames later it reopens the gate 10 ms before the counter does.",
  ],
  early: [
    "Early enable",
    "A short recovery window",
    "The rewrite tests the fourth bit. The reference requires five accepted frames.",
  ],
  late: [
    "Late enable",
    "One tick late",
    "The rewrite tests the register before shifting in the current frame. It misses the fifth good sample.",
  ],
  "warm-reset": [
    "Warm reset",
    "A stale bit survives reset",
    "The first frame is missing. The register keeps a one after the rejection and overcounts the next streak.",
  ],
  hold: [
    "Hold through a fault",
    "A streak crosses a rejection",
    "The register freezes its old streak on rejection. The counter clears its streak and begins again.",
  ],
  rebase: [
    "Save rejected inputs",
    "A rejected baseline",
    "The candidate saves a rejected frame. The next arrival is tested against a sequence the reference never accepted.",
  ],
  unsigned: [
    "Unsigned comparison",
    "When larger means older",
    "Starting at zero, 4,294,967,295 is one step backward modulo 2³². Ordinary unsigned comparison accepts it.",
  ],
  duplicate: [
    "Repeated sequence",
    "A duplicate slips through",
    "The faulty order check treats the same sequence number as progress whenever the capture tick advances.",
  ],
  "half-range": [
    "Half-range boundary",
    "An ambiguous distance",
    "A distance of exactly 2³¹ is outside the allowed forward half of a 32-bit sequence. One inclusive comparison changes the verdict.",
  ],
  "equal-time": [
    "Equal capture tick",
    "A timestamp repeats",
    "The sequence advances, but both samples were captured on the same tick. The reference requires strictly increasing captures.",
  ],
  "mask-order": [
    "Hidden reason",
    "Same state, different reason",
    "The sample is missing and out of order. Both gates close, but the rewrite drops one bit from the rejection mask.",
  ],
};
const flags = (m) =>
  m === 0
    ? "accepted"
    : [m & 1 ? "missing" : "", m & 2 ? "expired" : "", m & 4 ? "order" : ""]
        .filter(Boolean)
        .join(" + ");
const pretty = (s) => s[0] + s.slice(1).toLowerCase();
const number = (n) => n.toLocaleString("en-US", { maximumFractionDigits: 1 });
let replay, trial, frames, index, size, rows, repair, edited, timer;
let all = false,
  sample = 195;
const keyOf = (t) => (t.scenario === "recovery" ? "recovery" : t.variant);
const caseName = (t) => names[keyOf(t)][0];
function stop() {
  clearInterval(timer);
  timer = null;
  $("play").textContent = "Replay";
}
function setTrial() {
  stop();
  trial = DATA.traces[Number($("scenario").value)];
  frames = trial.trace.map((r) => ({ ...r.input }));
  size = trial.window;
  repair = false;
  edited = false;
  index = frames.length - 1;
  evaluate();
}
function evaluate() {
  rows = replay(frames, size, repair ? "register" : trial.variant);
  const [, title, explanation] = names[keyOf(trial)];
  $("caseTitle").textContent = repair
    ? "Clean rewrite"
    : edited
      ? "Edited trace"
      : title;
  $("explain").textContent = repair
    ? "The reference counter and the clean register now receive the same inputs. Agreement here covers this trace. See Proof for the induction argument."
    : edited
      ? "The " +
        caseName(trial).toLowerCase() +
        " fault is enabled on your modified inputs. The original trace is available through Reset trace."
      : explanation;
  $("extend").disabled = frames.length >= 120;
  const first = rows.findIndex((r) => r.different);
  $("first").disabled = first < 0;
  $("first").classList.toggle("ok", first < 0);
  $("first").textContent =
    first < 0 ? "Agree on trace" : "Mismatch · tick " + first + " ↘";
  $("first").onclick = () => seek(first);
  $("tick").max = rows.length - 1;
  $("provenance").textContent =
    edited || repair
      ? "Custom C replay. This run makes no minimality or proof claim."
      : "Shortest Z3 witness · " +
        rows.length +
        " ticks · " +
        (trial.scenario === "recovery"
          ? "one-loss scenario"
          : "unrestricted packet order") +
        " · window " +
        size;
  render();
}
function seek(i) {
  stop();
  index = Math.min(rows.length - 1, Math.max(0, +i));
  render();
}
function bitStrip(r) {
  const str = r.register;
  if (str.length > 6)
    return (
      '<span title="' +
      str +
      '">' +
      (str.includes("0") ? str.length - 1 - str.lastIndexOf("0") : str.length) +
      "/" +
      size +
      "</span>"
    );
  return [...str]
    .map((b) => '<span class="bit ' + (b === "1" ? "on" : "") + '"></span>')
    .join("");
}
function render() {
  const row = rows[index];
  $("prev").disabled = index === 0;
  $("next").disabled = index === rows.length - 1;
  $("tickLabel").textContent = "Tick " + index;
  $("tick").value = index;
  const timing = $("timing");
  const available = $("scope").clientWidth;
  const labelWidth = available < 550 ? 82 : 108;
  const cellWidth = frames.some((f) => f.seq >= 1000000000) ? 88 : 69;
  const count = Math.max(
    1,
    Math.floor((available - labelWidth - 32) / cellWidth),
  );
  const offset = Math.max(
    0,
    Math.min(index - Math.floor(count / 2), rows.length - count),
  );
  const display = rows.slice(offset, offset + count);
  timing.style.gridTemplateColumns =
    labelWidth + "px repeat(" + display.length + ", minmax(0, 1fr))";
  timing.style.minWidth = "0";
  const formatState = ([phase]) =>
    '<span class="state ' +
    phase.toLowerCase() +
    '">' +
    pretty(phase) +
    "</span>";
  const tracks = [
    [
      "Tick",
      (r) =>
        '<span class="tmark">' + String(r.tick).padStart(2, "0") + "</span>",
    ],
    ["Sequence", (r) => '<span class="seq">' + r.input.seq + "</span>"],
    [
      "Sensor",
      (r) =>
        r.input.missing ? '<span class="orange">Missing</span>' : "Present",
    ],
    ["Counter", (r) => formatState(r.left)],
    ["Streak", (r) => r.streak + "/" + size],
    ["Register", (r) => formatState(r.right)],
    [size <= 6 ? "Low bits" : "Trailing 1s", bitStrip],
    ["Flags · L/R", (r) => r.left[1] + " / " + r.right[1]],
  ];
  timing.innerHTML = tracks
    .map(
      ([name, draw]) =>
        '<div class="cell label">' +
        name +
        "</div>" +
        display
          .map(
            (r) =>
              '<div data-index="' +
              r.tick +
              '" class="cell' +
              (r.tick === index ? " focus" : "") +
              (r.different ? " hot" : "") +
              '">' +
              draw(r) +
              "</div>",
          )
          .join(""),
    )
    .join("");
  const out = (name, [phase, mask], info, changed) =>
    '<div><span class="key">' +
    name +
    '</span><b class="value ' +
    (changed ? "bad" : phase === "ACTIVE" ? "good" : "") +
    '">' +
    pretty(phase) +
    "</b><small>" +
    info +
    "<br>Mask " +
    mask +
    " · " +
    flags(mask) +
    "</small></div>";
  const summary = row.different
    ? row.left[0] === row.right[0]
      ? "The states agree, but the rejection flags differ. A diagnostic consumer can observe this mismatch."
      : "The health states differ. " +
        (row.left[0] === "ACTIVE" || row.right[0] === "ACTIVE"
          ? "Only the " +
            (row.left[0] === "ACTIVE" ? "counter" : "register") +
            " permits a command."
          : "Both gates still inhibit commands.")
    : "The observed state and rejection mask agree on this tick. Internal storage can still differ.";
  $("detail").innerHTML =
    '<div class="split"><h2>Tick ' +
    index +
    " · " +
    index * 10 +
    ' ms</h2><button class="link" id="repair">' +
    (repair ? "Restore fault" : "Try clean rewrite") +
    '</button></div><div class="outputs">' +
    out(
      "Reference · counter",
      row.left,
      row.streak + " of " + size + " frames",
      false,
    ) +
    out(
      repair ? "Clean register" : "Faulty register",
      row.right,
      row.register,
      row.different,
    ) +
    "</div><p>" +
    summary +
    "</p>";
  $("repair").onclick = () => {
    stop();
    repair = !repair;
    evaluate();
    $("repair").focus({ preventScroll: true });
  };
  $("seq").value = row.input.seq;
  $("age").value = index + 4 - row.input.stamp;
  $("windowSize").value = size;
  $("missing").checked = row.input.missing;
}
function recording() {
  const start = all ? 0 : 145,
    end = all ? 599 : 225;
  const control = $("sample");
  sample = Math.max(start, Math.min(sample, end));
  control.min = start;
  control.max = end;
  control.value = sample;
  $("back").disabled = sample === start;
  $("forward").disabled = sample === end;
  $("time").textContent = (sample / 100).toFixed(2) + " s";
  $("zoom").textContent = all ? "Zoom to dropout" : "Show all 6 seconds";
  const W = Math.max(295, $("graph").clientWidth),
    L = 55,
    R = W - 24;
  const x = (t) => L + ((t - start) / (end - start)) * (R - L);
  const y = (n) => 195 - (n / 2500) * 165;
  const text = (a, b, s, align = "middle", fill = "#b1c8dd") =>
    '<text x="' +
    a +
    '" y="' +
    b +
    '" fill="' +
    fill +
    '" text-anchor="' +
    align +
    '" font-size="12" font-family="monospace">' +
    s +
    "</text>";
  const line = (a, b, c, d, color = "#324c62") =>
    '<path d="M' +
    a +
    " " +
    b +
    "L" +
    c +
    " " +
    d +
    '" stroke="' +
    color +
    '"/>';
  let svg =
    '<svg role="img" aria-label="Simulated torque over time, with inhibited intervals shaded" viewBox="0 0 ' +
    W +
    ' 266">';
  for (let n = 0; n <= 2500; n += 500)
    svg += line(L, y(n), R, y(n)) + text(L - 8, y(n) + 4, n, "end");
  const nt = W < 520 ? 3 : 8;
  for (let i = 0; i <= nt; i++) {
    const t = Math.round(start + ((end - start) * i) / nt);
    svg += text(x(t), 249, (t / 100).toFixed(2));
  }
  for (let i = start; i <= end; i++) {
    const left = i === start ? L : x(i - 0.5),
      right = i === end ? R : x(i + 0.5);
    const closed = DATA.record[i][2] !== 1;
    svg +=
      '<rect x="' +
      left +
      '" y="207" width="' +
      (right - left + 0.25) +
      '" height="15" fill="' +
      (closed ? "#e48752" : "#328779") +
      '"/>';
    if (closed)
      svg +=
        '<rect x="' +
        left +
        '" y="23" width="' +
        (right - left + 0.25) +
        '" height="172" fill="#d987501c"/>';
  }
  svg += text(L - 8, 219, "Gate", "end") + text(9, 249, "sec", "start");
  const t = DATA.record[sample];
  for (const k of [0, 1]) {
    const col = k ? "#63e2c6" : "#ffb279";
    const pts = DATA.record
      .slice(start, end + 1)
      .map((d, i) => x(i + start) + "," + y(d[k]))
      .join(" ");
    svg +=
      '<polyline points="' +
      pts +
      '" fill="none" stroke="' +
      col +
      '" stroke-width="2.5"/>';
    svg +=
      '<circle cx="' +
      x(sample) +
      '" cy="' +
      y(t[k]) +
      '" r="5" fill="' +
      col +
      '"/>';
  }
  svg += line(x(sample), 16, x(sample), 226, "#fff");
  $("graph").innerHTML = svg + "</svg>";
  $("graph").onclick = (e) => {
    sample =
      start +
      Math.round(
        ((end - start) *
          (e.clientX - $("graph").getBoundingClientRect().left - L)) /
          (R - L),
      );
    recording();
  };
  $("reading").innerHTML = [
    ["State", ["Waiting", "Active", "Degraded"][t[2]]],
    ["Requested", number(t[0]) + " N·m"],
    ["Commanded", number(t[1]) + " N·m"],
    ["Mask", t[3] + " · " + flags(t[3])],
    ["Age", number(t[4]) + " ms"],
  ]
    .map(
      ([a, b]) =>
        '<div><span class="key">' +
        a +
        '</span><b class="value">' +
        b +
        "</b></div>",
    )
    .join("");
  document
    .querySelectorAll("[data-jump]")
    .forEach((b) => b.setAttribute("aria-pressed", +b.dataset.jump === sample));
}
function relation() {
  const n = +$("n").value;
  $("streak").max = n;
  const k = +$("streak").value;
  $("relation").innerHTML =
    "Threshold " +
    n +
    " &nbsp; / &nbsp; streak " +
    k +
    " &nbsp; / &nbsp; " +
    (n === k ? "enabled" : "inhibited") +
    '<div class="bitstring">' +
    "0".repeat(n - k) +
    "1".repeat(k) +
    "</div>Low " +
    n +
    " bits = 2<sup>" +
    k +
    "</sup> − 1";
}
function route() {
  stop();
  const id = ["proof", "recording"].includes(location.hash.slice(1))
    ? location.hash.slice(1)
    : "faults";
  document
    .querySelectorAll("main section[id]")
    .forEach((el) => (el.hidden = el.id !== id));
  document
    .querySelectorAll("nav a")
    .forEach((a) =>
      a.hash === "#" + id
        ? a.setAttribute("aria-current", "page")
        : a.removeAttribute("aria-current"),
    );
  if (id === "recording") recording();
  else if (id === "proof") relation();
  else render();
  window.scrollTo(0, 0);
}
function init() {
  replay = createReplay(
    Uint8Array.from(atob(BINARY), (c) => c.charCodeAt(0)),
    DATA.variants,
  );
  DATA.traces.forEach((t, i) =>
    $("scenario").add(
      new Option(
        (i === 0 ? "Demo" : String(i).padStart(2, "0")) + " · " + caseName(t),
        i,
      ),
    ),
  );
  $("scenario").onchange = setTrial;
  $("reset").onclick = setTrial;
  $("extend").onclick = () => {
    stop();
    edited = true;
    frames.push({
      seq: (frames.at(-1).seq + 1) >>> 0,
      stamp: frames.length + 4,
      missing: false,
    });
    index = frames.length - 1;
    evaluate();
  };
  $("timing").onclick = (e) => {
    const el = e.target.closest("[data-index]");
    if (el) seek(el.dataset.index);
  };
  $("prev").onclick = () => seek(index - 1);
  $("next").onclick = () => seek(index + 1);
  $("tick").oninput = (e) => seek(e.target.value);
  $("play").onclick = () => {
    if (timer) {
      stop();
      return;
    }
    if (index === rows.length - 1) index = 0;
    render();
    $("play").textContent = "Pause";
    timer = setInterval(() => {
      index++;
      render();
      if (index >= rows.length - 1) stop();
    }, 550);
  };
  $("edit").onfocusin = stop;
  $("edit").onsubmit = (e) => {
    e.preventDefault();
    stop();
    edited = true;
    frames[index] = {
      seq: +$("seq").value,
      stamp: index + 4 - Number($("age").value),
      missing: $("missing").checked,
    };
    size = +$("windowSize").value;
    evaluate();
  };
  $("zoom").onclick = () => {
    all = !all;
    recording();
  };
  $("sample").oninput = (e) => {
    sample = +e.target.value;
    recording();
  };
  $("back").onclick = () => {
    sample--;
    recording();
  };
  $("forward").onclick = () => {
    sample++;
    recording();
  };
  document.querySelectorAll("[data-jump]").forEach(
    (b) =>
      (b.onclick = () => {
        sample = +b.dataset.jump;
        all = sample < 145;
        recording();
      }),
  );
  $("n").oninput = relation;
  $("streak").oninput = relation;
  window.onhashchange = route;
  window.onresize = () => {
    if (!$("recording").hidden) recording();
    else if (!$("faults").hidden) render();
  };
  document.addEventListener("keydown", (e) => {
    if (/INPUT|SELECT|BUTTON/.test(e.target.tagName)) return;
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    if (!$("faults").hidden) seek(index + d);
    else if (!$("recording").hidden) {
      sample += d;
      recording();
    }
  });
  setTrial();
  route();
}
try {
  init();
} catch (error) {
  $("error").hidden = false;
  $("error").textContent =
    "Could not start the local replay. Use a browser with WebAssembly support. " +
    error.message;
  throw error;
}
