# Bounded Non-Blocking Timeout Architecture

- Replaced ephemeral context-managed pools with a bounded reusable `ThreadPoolExecutor(max_workers=5)` in `ReasoningCoordinator` guarded by `concurrent.futures.wait(..., return_when=FIRST_COMPLETED)` against a single monotonic request deadline, per-engine inflight cap (`SHED_BACKPRESSURE`), and `cancel_ev` + `exec_token` late-result rejection.
- Explicit engineering honesty: CPython OS threads running blocking native code cannot be forcibly killed; `fut.cancel()` only prevents queued execution, while running threads finish safely on a bounded pool and their late outputs are discarded before touching any session state.
