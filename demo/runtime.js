// The only transition implementation in the browser is the compiled C code.
function createReplay(bytes, variants) {
  const module = new WebAssembly.Module(bytes);
  if (WebAssembly.Module.imports(module).length !== 0)
    throw Error("Unexpected Wasm imports");
  const api = new WebAssembly.Instance(module).exports;
  api._initialize();
  const labels = ["WAITING", "ACTIVE", "DEGRADED"];
  return function replay(frames, windowSize, variant) {
    if (
      !Number.isInteger(windowSize) ||
      windowSize < 1 ||
      windowSize > 100 ||
      !api.begin_trace(windowSize, variants.indexOf(variant))
    ) {
      throw RangeError("Unknown variant or invalid window");
    }
    return frames.map(({ seq, stamp, missing }, tick) => {
      if (
        typeof missing !== "boolean" ||
        ![seq, stamp].every((n) => Number.isInteger(n) && n >= 0 && n < 2 ** 32)
      ) {
        throw RangeError("Invalid sensor field");
      }
      const result = api.run_sample(seq, stamp, Number(missing));
      if (result < 0) throw RangeError("Capture outside the 0–3 tick range");
      const left = [labels[result & 255], (result >>> 8) & 255];
      const right = [labels[(result >>> 16) & 255], result >>> 24];
      const bits =
        (BigInt.asUintN(64, api.high_bits()) << 64n) |
        BigInt.asUintN(64, api.low_bits());
      return {
        tick,
        input: { seq, stamp, missing },
        streak: api.streak(),
        register: BigInt.asUintN(windowSize, bits)
          .toString(2)
          .padStart(windowSize, "0"),
        left,
        right,
        different: left[0] !== right[0] || left[1] !== right[1],
      };
    });
  };
}

if (typeof module !== "undefined") module.exports = createReplay;
