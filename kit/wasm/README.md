# The WASI probe module

`hello.wasm` is a 115 KB WASI module built from `hello.c` with wasi-sdk 34:

```
clang --sysroot=$WASI_SDK/share/wasi-sysroot -o hello.wasm hello.c
```

It exists so every seat can answer one question with one command: **does a WASI runtime execute here?**
`wasmedge hello.wasm` printing `wasi-ok` is the positive control; a missing runtime, an unsupported
architecture, or a broken sysroot each produce a different failure, and each failure is a finding.

`xcheck.py --cases` and `--file` treat output from a nonzero runtime exit as
unscored, even if it contains a recognizable label; malformed or extra
output is also unscored; only the token with an optional newline is accepted.
Inputs containing NUL or over 65535 UTF-8 bytes are
unscored because the current scorer cannot process them completely. `--file` can report
runtime invariance only when every row is scored and the unrounded agreement
meets the threshold. Run the comparator
regressions with `python3 -m unittest -q test_xcheck` from this directory.

WasmEdge publishes builds for x86_64 and aarch64 (manylinux, macOS, no Windows bundle at 0.18.1) — so
riscv64 (uConsole) and armv7 (PocketCHIP) are unsupported-architecture findings, not test failures.
