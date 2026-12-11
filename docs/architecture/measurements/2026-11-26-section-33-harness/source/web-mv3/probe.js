// The popup: 33.11 behaviour checks that only a popup can make.
const out = document.getElementById("out");
const show = (value) => { out.textContent += JSON.stringify(value) + "\n"; };
show({popup_opened: true, at: new Date().toISOString()});
document.getElementById("idle").onclick = async () => {
    try {
        show(await browser.runtime.sendNativeMessage("org.unpolar.HandlerMemoryProbe",
            {command: "idle", run: `popup-${Date.now()}`}));
    } catch (error) { show({error: String(error)}); }
};
document.getElementById("contains").onclick = async () => {
    for (const origin of ["https://example.com/*", "https://example.org/*"]) {
        try {
            show({origin, contains: await browser.permissions.contains({origins: [origin]})});
        } catch (error) { show({origin, error: String(error)}); }
    }
};
document.getElementById("grant").onclick = async () => {
    try {
        show({requested: await browser.permissions.request({origins: ["https://example.org/*"]})});
    } catch (error) { show({error: String(error)}); }
};
