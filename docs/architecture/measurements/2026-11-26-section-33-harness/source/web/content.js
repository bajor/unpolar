// The page side of the handler measurement. A URL hash starts a suite with no
// tap, so a device case runs unattended once the extension is enabled:
//   #probe-idle    one idle reading (is the extension live at all)
//   #probe-engine  the 33.4 engine shapes in the handler process
//   #probe-lifetime the 33.9 gap series
(() => {
    const panel = document.createElement("section");
    panel.style.cssText = "position:fixed;inset:10px;z-index:2147483647;background:white;color:black;overflow:auto;padding:16px;font:13px monospace";
    const title = document.createElement("h2");
    title.textContent = "unpolar section 33 handler probe";
    const output = document.createElement("pre");
    output.style.whiteSpace = "pre-wrap";
    panel.append(title);
    const buttons = [];
    let hiddenTransitions = 0;
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) hiddenTransitions++;
        show({visibilitychange: true, hidden: document.hidden, at: Date.now()});
    });
    const show = (value) => { output.textContent += JSON.stringify(value) + "\n"; };
    const wait = (seconds) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));
    const send = async (message) => {
        const before = Date.now();
        try {
            const reply = await browser.runtime.sendMessage({...message,
                entry_point: location.protocol === "https:" ? "content-script" : "extension-page"});
            show({request: message, reply, sent_ms: before, received_ms: Date.now()});
            return reply;
        } catch (error) {
            show({request: message, error: String(error), sent_ms: before, received_ms: Date.now()});
            return null;
        }
    };
    const engineSuite = async () => {
        buttons.forEach((button) => { button.disabled = true; });
        const run = `handler-${Date.now()}`;
        await send({command: "idle", run: `${run}-idle`});
        const shapes = [
            {case: "handler-s256-f10-u64", fixtures: "Library/Caches/f10-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s256-f10-u64-fresh2", fixtures: "Library/Caches/f10-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s256-f10-u64-fresh3", fixtures: "Library/Caches/f10-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s256-f1-u64", fixtures: "Library/Caches/f1-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s256-f15-u64", fixtures: "Library/Caches/f15-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s128-f10-u64", fixtures: "Library/Caches/f10-s128.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s512-f10-u64", fixtures: "Library/Caches/f10-s512.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 64},
            {case: "handler-s256-f10-u128", fixtures: "Library/Caches/f10-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf", n_ubatch: 128}
        ];
        for (const shape of shapes) {
            show({status: "engine", ...shape});
            await send({command: "engine", run, ...shape, n_ctx: 1024, threads: 4, repeats: 1});
            await wait(2);
        }
        show({status: "engine-suite-complete", run});
        buttons.forEach((button) => { button.disabled = false; });
    };
    const lifetimeSuite = async () => {
        const run = `lifetime-${Date.now()}`;
        await send({command: "engine", run, case: "lifetime-load", fixtures: "Library/Caches/f1-s256.tsv", model: "Library/Caches/pico-t-Q8_0.gguf",
                    n_ctx: 1024, n_ubatch: 64, threads: 4, repeats: 1});
        for (const gap of [1, 5, 15, 30, 60, 120, 300, 600]) {
            show({status: "waiting", gap_s: gap});
            await wait(gap);
            await send({command: "ping", run, gap_s: gap, page_visible: !document.hidden,
                        hidden_transitions: hiddenTransitions});
        }
        show({status: "lifetime-complete", run});
    };
    const rampSuite = async () => {
        const run = `ramp-${Date.now()}`;
        await send({command: "idle", run});
        for (let index = 1; index <= 3; index++) await send({command: "ramp", run: `${run}-${index}`});
        show({status: "ramp-complete", run});
    };
    for (const [label, action] of [
        ["Engine shapes (33.4)", engineSuite],
        ["Lifetime (33.9)", lifetimeSuite],
        ["Ramp (33.13)", rampSuite],
        ["Idle only", () => send({command: "idle", run: `idle-${Date.now()}`})]
    ]) {
        const button = document.createElement("button");
        button.textContent = label;
        button.onclick = action;
        buttons.push(button);
        panel.append(button);
    }
    panel.append(output);
    document.documentElement.append(panel);
    show({ready: true, date: new Date().toISOString(), user_agent: navigator.userAgent});
    if (location.hash === "#probe-idle") send({command: "idle", run: `idle-${Date.now()}`});
    if (location.hash === "#probe-engine") engineSuite();
    if (location.hash === "#probe-lifetime") lifetimeSuite();
    if (location.hash === "#probe-ramp") rampSuite();
})();
