(() => {
    const panel = document.createElement("section");
    panel.style.cssText = "position:fixed;inset:10px;z-index:2147483647;background:white;color:black;overflow:auto;padding:16px;font:14px monospace";
    const title = document.createElement("h2");
    title.textContent = "Safari native handler memory probe";
    const output = document.createElement("pre");
    output.style.whiteSpace = "pre-wrap";
    panel.append(title);
    const buttons = [];
    let hiddenTransitions = 0;
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) hiddenTransitions++;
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
    const suite = async (variant, lifetimeOnly = false) => {
        buttons.forEach((button) => { button.disabled = true; });
        const run = `${variant}-${Date.now()}`;
        await send({command: "start", run});
        if (!lifetimeOnly) {
            for (let index = 1; index <= 3; index++) {
                show({status: "ramping", run: `${run}-${index}`});
                await send({command: "ramp", run: `${run}-${index}`});
                await wait(3);
            }
        }
        if (variant === "baseline" || lifetimeOnly) {
            await send({command: "ping", run: `${run}-lifetime`, gap_s: 0,
                page_visible: !document.hidden, hidden_transitions: hiddenTransitions});
            for (const gap of [1, 5, 15, 30, 60, 120]) {
                show({status: "waiting", gap_s: gap, keep_safari_foreground: true});
                await wait(gap);
                await send({command: "ping", run: `${run}-lifetime`, gap_s: gap,
                    page_visible: !document.hidden, hidden_transitions: hiddenTransitions});
            }
        }
        show({status: "suite-complete", run});
        buttons.forEach((button) => { button.disabled = false; });
    };
    for (const [label, action] of [
        ["Run baseline (3 ramps + lifetime)", () => suite("baseline")],
        ["Run entitlement (3 ramps)", () => suite("entitlement")],
        ["Lifetime only", () => suite("baseline", true)]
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
    if (location.hash === "#probe-baseline") suite("baseline");
    if (location.hash === "#probe-entitlement") suite("entitlement");
    if (location.hash === "#probe-lifetime") suite("baseline", true);
})();
