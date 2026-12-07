// Where the Lerna server is. Empty on localhost (Vite proxies /api and /ws); set at build time for the public sites.
export const API = ((import.meta.env.VITE_API_BASE as string | undefined) ?? "").replace(/\/$/, "");

export const wsUrl = (path: string) =>
  API ? API.replace(/^http/, "ws") + path : `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${path}`;

/** The public simulator shows only the terminal: no side panel with the transcript and the text box. */
export const KIOSK = import.meta.env.VITE_KIOSK === "1";

/** The public app when our PC (and the tunnel to the server) is off: reads come from a snapshot of the
 * real data saved in public/snapshot; anything that would change data says it needs the server. */
export function installOfflineFallback() {
  if (!API) return;
  const real = window.fetch.bind(window);
  const snap = (path: string) => {
    if (path.startsWith("/api/photos/")) return `/snapshot/photos_${path.slice("/api/photos/".length)}`;
    return `/snapshot/${path.replace(/^\/api\//, "").replace(/[^A-Za-z0-9]+/g, "_")}.json`;
  };
  let offline = false;
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (!url.startsWith(API)) return real(input, init);
    const path = url.slice(API.length);
    const method = (init?.method || "GET").toUpperCase();
    if (!offline) {
      try {
        const r = await real(input, { ...init, signal: AbortSignal.timeout(6000) });
        if (r.ok || r.status < 500) return r;
      } catch {
        /* the tunnel is down */
      }
      offline = true;
      document.documentElement.classList.add("offline-demo");
    }
    if (method !== "GET")
      return new Response(JSON.stringify({ error: "Demo offline: calculatorul nostru cu AI-ul nu e pornit acum, deci nu se pot salva lucruri noi." }), { status: 503, headers: { "content-type": "application/json" } });
    return real(snap(path));
  };
}
