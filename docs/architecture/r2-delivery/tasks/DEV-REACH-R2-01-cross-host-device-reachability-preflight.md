---
type: Issue
id: "DEV-REACH-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["PERF-R2-02"]
owner_gate: false
status: Deferred
---
# DEV-REACH-R2-01. Cross-host physical device reachability preflight gate (`DEV-REACH-01`) across all `(executing_host -> target_device)` combinations

**[user requirement, 2026-12-28 UTC; Deferred to R2 after `PERF-R2-02`, gating `REL-R2-01` and `R3-00a`; [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)]**
Implement blocking gate **`DEV-REACH-01`**: a deterministic preflight verifier
that checks BEFORE dispatching any delivery ticket or starting any physical
device measurement whether every physical device required by that ticket is
available locally on the executing host OR reachable via an authorized host
bridge (for example, `floor-mobile` `iPad Air M3` directly reachable from
`floor-mac` via USB/localNetwork `devicectl`, or from `linux-opt-host` via an
SSH/Rex bridge to `floor-mac`; `floor-android` via `adb`; `floor-linux` and
`floor-windows` locally or via SSH/Rex) across **all `(executing_host ->
target_device)` combinations**, failing closed before an agent burns turns or
produces incomplete evidence.

## Read first

- [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
  and [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)
- [`device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
- [`device-lab-readiness.yaml`](../../specs/device-lab-readiness.yaml)
- [Task PERF-R2-02](PERF-R2-02-engine-configuration-performance-matrix.md)
- [Gate `DEV-REACH-01` in section 20.3](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Cross-host reachability preflight CLI (`device_reachability_check.py`):**
   - Implement `.agents/skills/verify-unpolar-architecture/scripts/device_reachability_check.py`
     (and wire `cargo xtask opt-trial --check-reachability` in
     `unpolar-inference` to enforce the same contract) reading
     [`docs/specs/device-reachability.example.yaml`](../../specs/device-reachability.example.yaml)
     and a local untracked bridge-host inventory (`~/.config/unpolar/device-bridges.yaml`,
     strictly outside git per privacy invariant A1 — zero IPs, UDIDs, or
     credentials in repository files).
   - For any ticket ID (or explicit `--devices <d1,d2,...>` list) and current
     `--host <floor-mac|linux-opt-host|floor-linux|floor-windows>` (auto-detected
     by default), first check **`execution_host` match** (explicitly verifying
     whether a ticket is launched on Mac `floor-mac` vs Linux `linux-opt-host`
     — returning `wrong_execution_host` fail-closed if e.g. a Linux-only
     screening ticket `R3-02`..`R3-05` is launched on Mac or an Apple-only
     Metal/iPad ticket `R3-06`/`R3-07b`/`R3-08` is launched on bare Linux),
     then resolve EVERY `required_devices` entry across the full
     `(executing_host -> target_device)` matrix and run live non-interactive
     probes:
     - **`local_self`:** verify OS, architecture, hardware model/ISA, and GUI
       session (for `floor-mac` Metal/Safari) match the registered floor device;
     - **`direct_attached` (`floor-mac -> floor-mobile` / `floor-mobile-second`):**
       run `xcrun devicectl list devices --json-output`, confirming physical
       non-simulator device (`pairingState=paired`,
       `developerModeStatus=enabled`, `unlockedSinceBoot=true`, DDI usable);
     - **`direct_attached` (`* -> floor-android`):** run `adb devices -l` +
       `adb shell getprop ro.product.cpu.abi`, confirming authorized physical
       `arm64-v8a` device (explicitly rejecting `emulator-*`);
     - **`remote_bridge` / `remote_bridge_chained` (e.g., `linux-opt-host ->
       floor-mac -> floor-mobile`):** verify non-interactive SSH/Rex transport
       to `<bridge_host>` AND execute the target's `local_probe` on
       `<bridge_host>`, returning `reachable_via_bridge:<bridge_host>` ONLY
       when both hops succeed;
     - **Android deferral compatibility (`R4-01`):** honor
       `optional_if_r4_01_deferred: true` on `floor-android` (reading `R4-01`'s
       recorded deferral state in addition to `R4-01` removing `floor-android`
       from `R4-05`/`R4-08` `required_devices`) so an owner-deferred Android
       never blocks `R4-05`, `R4-08`, or desktop R4 closure;
     - **`execution_host: "any_with_bridge"` mode:** accept any executing host
       with `can_execute_agents: true` provided every device in
       `required_devices` resolves to `reachable_local` or
       `reachable_via_bridge:<host>`, while exact host IDs (`floor-mac`,
       `linux-opt-host`, etc.) enforce strict host matching
       (`wrong_execution_host` otherwise);
     - **Lock check:** inspect the target's exclusive lock (`tools/device-lock`
       or `tools/bench-lock`) and report `locked_busy` cleanly without stealing
       locks.
   - Emit deterministic JSON (`executing_host`, `expected_execution_host`,
     `ticket_id`, `overall_status: ready|blocked|busy`, `checked_at_utc`,
     per-device `status` in `{reachable_local, reachable_via_bridge:<host>,
     locked_busy, unreachable_offline, wrong_execution_host,
     host_cannot_drive_target}`, `bridge_host`, `lock_state`, and actionable
     `next_owner_actions`). Exit `0` ONLY when `execution_host` matches AND
     every required device is `reachable_local` or
     `reachable_via_bridge:<host>`.
2. **Supervisor & ticket-selector integration:**
   - Integrate `DEV-REACH-01` preflight into `next_ticket.py` (`--check-devices`),
     `r1_supervisor.py` / R2 delivery runner, and R3's `next-ticket-r3`
     (`R3-00a`), plus `cargo xtask opt-trial --check-reachability`, so tickets
     requiring unreachable physical hardware are automatically held/flagged
     `blocked (DEV-REACH-01)` before spawning an agent session, while
     non-device or locally-satisfiable tracks continue uninterrupted.
   - Never silently substitute iOS Simulator, Android Emulator, or an
     unowned/wrong-class device (`forbid_simulator_or_emulator_substitution: true`).
3. **Full matrix unit & seeded negative tests (`@task-DEV-REACH-R2-01`):**
   - Add deterministic unit tests covering ALL `(executing_host × target_device)`
     combinations (`4 hosts × 7 devices = 28` pairs) with mocked probe runners,
     proving:
     - `floor-mac -> floor-mobile` returns `reachable_local` when paired/unlocked
       and `unreachable_offline` when Wi-Fi/USB is off or locked;
     - `linux-opt-host -> floor-mobile` returns `reachable_via_bridge:floor-mac`
       when SSH/Rex bridge + Mac `devicectl` succeed, `unreachable_offline`
       when either hop fails, and `host_cannot_drive_target` when no `floor-mac`
       bridge is configured;
     - `floor-windows` / `floor-linux` / `floor-android` combinations resolve
       accurately and reject simulators/emulators (`emulator-5554`,
       `iOS Simulator`);
     - `locked_busy` exits non-zero with retryable status when a lock is held;
     - Android deferral regression test: when `R4-01` records Android as
       owner-deferred, `floor-android` (`optional_if_r4_01_deferred: true`) is
       skipped cleanly rather than blocking `R4-05` or `R4-08`;
     - `execution_host: "any_with_bridge"` allows any capable host when all
       `required_devices` are reachable via local/bridge probes and fails
       closed when any required bridge is offline;
     - privacy check confirms zero UDIDs, IP addresses, or credentials leak
       into JSON reports or git-tracked files.

## Verification and acceptance

- Unit tests cover all `28` `(executing_host -> target_device)` matrix cells
  plus all 6 status codes (`reachable_local`, `reachable_via_bridge:<host>`,
  `locked_busy`, `unreachable_offline`, `wrong_execution_host`,
  `host_cannot_drive_target`), Linux-vs-Mac ticket dispatch guards, and
  simulator/emulator rejection.
- Live preflight on `floor-mac` verifies `floor-mac` (`reachable_local`) and
  `floor-mobile` (`iPad Air M3`, `reachable_local` when connected,
  `unreachable_offline` when disconnected).
- `verify_architecture.py all` validates `docs/specs/device-reachability.example.yaml`
  and `DEV-REACH-01` gate parity.

## Stop conditions

Do not start before `PERF-R2-02` is `Done`. Never store device UDIDs, private
IPs, or SSH credentials in git, never register a self-hosted GitHub Actions
runner (`ADR-0092`), and never substitute a simulator or emulator to pass
`DEV-REACH-01`.
