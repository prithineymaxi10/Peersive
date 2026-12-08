const $ = (id) => document.getElementById(id);
chrome.storage.local.get(["token", "host", "incognito"]).then((v) => { $("token").value = v.token || ""; if (v.host) $("host").value = v.host; $("inc").checked = !!v.incognito; });
$("save").onclick = async () => {
  const host = $("host").value.trim().replace(/\/+$/, "");
  if (!/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(host)) { $("s").textContent = "Use http://127.0.0.1:PORT"; return; }
  await chrome.storage.local.set({ token: $("token").value.trim(), host, incognito: $("inc").checked });
  $("s").textContent = "Saved"; chrome.action.setBadgeText({ text: "" });
};
