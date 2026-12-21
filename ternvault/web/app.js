"use strict";
const $ = (id) => document.getElementById(id);
const svgNS = "http://www.w3.org/2000/svg";
function node(tag, cls = "", text) {
  const el = document.createElement(tag);
  el.className = cls;
  if (text !== undefined) el.textContent = text;
  return el;
}
function icon(name) {
  const svg = document.createElementNS(svgNS, "svg"),
    use = document.createElementNS(svgNS, "use");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "ico " + name);
  use.setAttribute("href", "icons.svg#" + name);
  svg.append(use);
  return svg;
}
function button(label, symbol, fn, cls = "") {
  const b = node("button", cls, label);
  if (symbol) b.prepend(icon(symbol));
  b.onclick = () => run(fn, b);
  return b;
}
function size(n) {
  const i = Math.min(4, Math.floor(Math.log(Math.max(1, n)) / Math.log(1024)));
  return (
    Number((n / 1024 ** i).toFixed(i ? 1 : 0)) +
    " " +
    ["B", "KiB", "MiB", "GiB", "TiB"][i]
  );
}
const date = (t) =>
  new Date(t).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
const labels = {
  home: ["My files", "folder"],
  stars: ["Starred", "star"],
  media: ["Media", "images"],
  duplicates: ["Duplicates", "copy"],
  versions: ["Recovery", "history"],
  transfers: ["Transfers", "cloud-upload"],
  sync: ["Folder sync", "refresh-cw"],
  settings: ["Settings", "settings"],
};
const filetypes = {
  Images: ["image", "svg png jpg jpeg webp gif"],
  Video: ["video", "mp4 webm"],
  Audio: ["music", "mp3 wav ogg m4a"],
  Documents: ["file-text", "pdf csv txt doc docx xlsx md"],
  Other: ["file", ""],
};
let s = {},
  page = "home",
  folder = "",
  sort = "name",
  order = 1,
  limit = 100,
  grid = false,
  create = false;
let toastTimer,
  closed = false,
  previous = 0,
  uploads = [],
  uploading = false;
const url = (r, save = false) =>
  "file/" + r.id + "?g=" + s.generation + (save ? "&download" : "");
function toast(message) {
  clearTimeout(toastTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => ($("toast").hidden = true), 4800);
}
async function run(fn, b) {
  if (b) b.disabled = true;
  try {
    return await fn();
  } catch (e) {
    if ($("drawer").open) $("feedback").textContent = e.message;
    else if (!s.open) $("login-error").textContent = e.message;
    else toast(e.message);
  } finally {
    if (b) b.disabled = false;
  }
}
async function api(op, data = {}, binary = false) {
  const block = data instanceof Blob;
  const res = await fetch("do/" + op, {
    method: "POST",
    headers: {
      "X-Tern": "1",
      "X-Generation": s.generation || "",
      "Content-Type": block ? "application/octet-stream" : "application/json",
    },
    body: block ? data : JSON.stringify(data),
  });
  if (res.ok && binary) return res.blob();
  const result = await res.json();
  if (!res.ok) throw Error(result.error || "Refresh this window.");
  return result;
}
function promptFor(title, description, fields, ok) {
  $("ask-title").textContent = title;
  $("description").textContent = description;
  $("warning").textContent = "";
  $("submit").textContent = ok;
  $("fields").replaceChildren();
  for (const [name, label, type = "text", hint = ""] of fields) {
    const l = node("label", "", label),
      input = node(Array.isArray(type) ? "select" : "input");
    if (Array.isArray(type))
      type.forEach((tag) => input.add(new Option(tag, tag)));
    Object.assign(input, {
      name,
      ...(Array.isArray(type) ? {} : { type }),
      placeholder: hint,
      required: true,
      autocomplete: "off",
    });
    l.append(input);
    $("fields").append(l);
  }
  $("modal").showModal();
  return new Promise((resolve) => {
    let submitted = false;
    $("prompt").onsubmit = (e) => {
      e.preventDefault();
      const values = Object.fromEntries(new FormData(e.target));
      $("modal").addEventListener("close", () => resolve(values), {
        once: true,
      });
      submitted = true;
      $("modal").close();
    };
    $("modal").addEventListener(
      "close",
      () => {
        $("fields").replaceChildren();
        if (!submitted) resolve(null);
      },
      { once: true },
    );
  });
}
function login() {
  $("welcome").textContent = create ? "Create a vault" : "Welcome back";
  $("explain").textContent = create
    ? "Files and names are encrypted on this computer. Keep the passphrase somewhere safe. It cannot be reset."
    : "Choose a vault and enter your passphrase to continue.";
  $("profile-select").hidden = create;
  $("create-name").hidden = $("repeat-label").hidden = !create;
  $("alias").required = $("repeat").required = create;
  $("unlock").textContent = create ? "Create vault" : "Unlock vault";
  $("switch-mode").textContent = create
    ? "Use an existing vault"
    : "Create another vault";
  $("switch-mode").hidden = !s.profiles.length;
  $("use-key").hidden = create || !s.shortcuts[$("profile").value];
  $("login-error").textContent = "";
}
async function enter(pass) {
  const name = create ? $("alias").value.trim() : $("profile").value;
  if (create && pass !== $("repeat").value)
    throw Error("Passphrases must match.");
  await api(create ? "create" : "open", { name, password: pass });
  $("login").reset();
  await refresh();
}
function navigate(which, path = "") {
  page = which;
  folder = path;
  limit = 100;
  $("filter").value = $("query").value = "";
  $("main").scrollTop = 0;
  $("rail").classList.remove("show");
  draw();
}
function info(r) {
  r.name = r.path.split("/").at(-1);
  r.ext = r.name.split(".").at(-1).toLowerCase();
  r.kind =
    Object.keys(filetypes).find((k) =>
      filetypes[k][1].split(" ").includes(r.ext),
    ) || "Other";
  return r;
}
async function refresh(poll = false) {
  const old = s,
    result = await api("state");
  if (s !== old || closed) return;
  if (
    poll &&
    result.generation === old.generation &&
    JSON.stringify(result) === previous
  )
    return;
  previous = JSON.stringify(result);
  s = result;
  $("shell").hidden = !s.open;
  $("entry").hidden = s.open;
  if (old.generation !== s.generation || old.open !== s.open) {
    uploads = [];
    page = "home";
    folder = "";
    $("drawer").close();
    $("modal").close();
    for (const id of [
      "strip",
      "rows",
      "details",
      "preview",
      "tools",
      "actions",
      "crumbs",
      "file-name",
      "volume",
      "saved",
      "vault-name",
      "feedback",
      "toast",
    ])
      $(id).replaceChildren();
    $("toast").hidden = true;
    $("query").value = $("filter").value = "";
  }
  if (!s.open) {
    create = !s.profiles.length;
    $("profile").replaceChildren(
      ...s.profiles.map((name) => new Option(name, name)),
    );
    login();
    return;
  }
  s.rows.forEach(info);
  $("demo-label").hidden = !s.demo;
  $("avatar").textContent = s.name[0].toUpperCase();
  $("vault-name").textContent = s.name;
  $("vault-kind").textContent = s.demo ? "Temporary demo" : "Personal vault";
  $("connection").textContent = uploading
    ? "Importing files"
    : s.job.state === "running"
      ? s.job.sync
        ? "Syncing…"
        : "Backing up"
      : s.demo
        ? "Offline demo"
        : s.accounts.some((a) => a.sync)
          ? s.job.error
            ? "Sync delayed"
            : "Auto-sync on"
          : "Local vault";
  $("lock").replaceChildren(
    icon(s.demo ? "power" : "lock"),
    s.demo ? "Quit demo" : "Lock vault",
  );
  $("volume").textContent = size(s.logical) + " in active files";
  $("saved").textContent = size(s.logical - s.unique) + " saved by reuse";
  const totals = {};
  for (const r of s.rows)
    if (r.active) totals[r.kind] = (totals[r.kind] || 0) + r.size;
  $("meter").replaceChildren();
  let x = 0;
  for (const [kind, amount] of Object.entries(totals)) {
    const rect = document.createElementNS(svgNS, "rect");
    const width = (amount * 100) / (s.logical || 1);
    for (const [attr, val] of Object.entries({
      x,
      width,
      height: 5,
      class: kind,
    }))
      rect.setAttribute(attr, val);
    const hint = document.createElementNS(svgNS, "title");
    hint.textContent = kind + " · " + size(amount);
    rect.append(hint);
    $("meter").append(rect);
    x += width;
  }
  draw();
}
function preview(r, large = false) {
  if (r.kind === "Images") {
    const img = node("img");
    img.alt = "";
    img.src = url(r);
    img.loading = "lazy";
    return img;
  }
  if (large && ["Audio", "Video"].includes(r.kind)) {
    const player = node(r.kind.toLowerCase());
    player.controls = true;
    player.preload = "metadata";
    player.src = url(r);
    return player;
  }
  const el = node("span", "filetype " + r.kind);
  el.append(icon(r.dir ? "folder" : filetypes[r.kind][0]));
  return el;
}
function showFile(r) {
  $("file-name").textContent = r.name;
  $("feedback").textContent = "";
  $("preview").replaceChildren(preview(r, true));
  if (["txt", "md", "csv"].includes(r.ext)) {
    const pre = node("pre", "", "Reading…");
    $("preview").replaceChildren(pre);
    fetch(url(r), { headers: r.size ? { Range: "bytes=0-8191" } : {} })
      .then((resp) => {
        if (!resp.ok) throw Error();
        return resp.text();
      })
      .then((t) => (pre.textContent = t))
      .catch(() => (pre.textContent = "Preview unavailable."));
  }
  const data = node("dl");
  for (const [label, value] of Object.entries({
    Location: r.path,
    Size: size(r.size),
    Saved: new Date(r.time).toLocaleString(),
    Blocks: r.chunks,
    "SHA-256": r.hash,
  })) {
    data.append(node("dt", "", label), node("dd", "", value));
  }
  $("details").replaceChildren(data);
  const save = node("a", "primary", "Download");
  save.prepend(icon("download"));
  save.href = url(r, true);
  save.download = r.name;
  $("actions").replaceChildren(
    save,
    button("Verify", "shield-check", async () => {
      $("feedback").textContent = "Verifying all blocks…";
      await api("verify", { id: r.id });
      $("feedback").textContent =
        "Verified. All blocks and the file digest match.";
    }),
    button("Offline copy", "smartphone", async () => {
      const data = await promptFor(
        "Make an offline copy",
        "Save an encrypted .tern file, then transfer it to your phone. Use a separate passphrase with at least 12 characters. Maximum file size is 32 MiB.",
        [
          ["password", "Transfer passphrase", "password"],
          ["again", "Confirm transfer passphrase", "password"],
        ],
        "Export",
      );
      if (!data) return;
      if (data.password !== data.again) throw Error("Passphrases must match.");
      const blob = await api(
        "portable",
        { id: r.id, password: data.password },
        true,
      );
      const link = node("a");
      link.href = URL.createObjectURL(blob);
      link.download = "Transfer.tern";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      $("feedback").textContent =
        "Export prepared. Open the .tern file in the Android app.";
    }),
  );
  const change = async (action) => {
    const result = await api(action, { id: r.id });
    $("drawer").close();
    await refresh();
    if (action !== "star")
      toast(
        action === "restore" ? "Restored " + result.path : "Moved to Recovery.",
      );
  };
  if (r.active)
    $("actions").append(
      button(r.starred ? "Unstar" : "Star", "star", () => change("star")),
      button("Move to Recovery", "history", async () => {
        if (
          await promptFor(
            "Move to Recovery?",
            r.path +
              " will leave the active library. Its encrypted version stays available for recovery.",
            [],
            "Move",
          )
        )
          await change("trash");
      }),
    );
  else
    $("actions").append(
      button("Restore copy", "rotate-ccw", () => change("restore")),
    );
  $("drawer").showModal();
}
function draw() {
  if (!s.open) return;
  const query = $("query").value.toLocaleLowerCase().trim(),
    filter = $("filter").value;
  const browsing = page === "home" && !query;
  const other = ["settings", "transfers", "sync"].includes(page);
  for (const b of document.querySelectorAll("[data-page]"))
    b.setAttribute("aria-current", b.dataset.page === page ? "page" : "false");
  $("crumbs").replaceChildren();
  const parts = folder.split("/").filter(Boolean);
  if (parts.length && browsing) {
    ["My files", ...parts.slice(0, -1)].forEach((name, i) => {
      const dest = i ? parts.slice(0, i).join("/") + "/" : "";
      $("crumbs").append(
        button(name, null, () => navigate("home", dest), "plain"),
        icon("chevron-right"),
      );
    });
  }
  $("title").textContent = query
    ? "Search results"
    : parts.at(-1) || labels[page][0];
  $("listing").hidden = other;
  $("tools").hidden = !other;
  $("recent").hidden = true;
  $("mkdir").hidden = !browsing;
  if (other) {
    tools();
    return;
  }
  const active = s.rows.filter((r) => r.active);
  if (browsing && !folder && !filter) {
    const recent = active.slice(0, 3);
    $("recent").hidden = !recent.length;
    $("strip").replaceChildren(
      ...recent.map((r) => {
        const b = button("", null, () => showFile(r), "sample " + r.kind);
        const image = node("span", "cover");
        image.append(preview(r));
        const caption = node("span", "caption");
        caption.append(
          icon(filetypes[r.kind][0]),
          node("strong", "", r.name),
          node("small", "", size(r.size)),
        );
        b.append(image, caption);
        return b;
      }),
    );
  }
  const copies = new Map();
  for (const r of active) copies.set(r.hash, (copies.get(r.hash) || 0) + 1);
  const dirs = new Map();
  const output = [];
  function directory(path, isFolder = false) {
    if (!path.startsWith(folder)) return;
    const tail = path.slice(folder.length).split("/");
    if (!isFolder && tail.length === 1) return;
    const name = tail[0],
      dest = folder + name + "/";
    if (!dirs.has(dest))
      dirs.set(dest, {
        dir: true,
        name,
        path: dest,
        kind: "Folder",
        size: 0,
        time: 0,
        count: 0,
      });
    return dirs.get(dest);
  }
  if (browsing && !filter) for (const dir of s.folders) directory(dir, true);
  for (const r of s.rows) {
    if (r.active === (page === "versions")) continue;
    if (query && !r.path.toLocaleLowerCase().includes(query)) continue;
    if (filter && r.kind !== filter) continue;
    if (
      (page === "stars" && !r.starred) ||
      (page === "duplicates" && copies.get(r.hash) < 2) ||
      (page === "media" && !["Audio", "Video", "Images"].includes(r.kind))
    )
      continue;
    if (browsing) {
      if (!r.path.startsWith(folder)) continue;
      const dir = directory(r.path);
      if (dir) {
        dir.count++;
        dir.size += r.size;
        dir.time = Math.max(dir.time, r.time);
        if (!filter) continue;
      }
    }
    output.push(r);
  }
  if (!filter) output.push(...dirs.values());
  output.sort(
    (a, b) =>
      Number(!!b.dir) - Number(!!a.dir) ||
      order *
        (sort === "name"
          ? a.name.localeCompare(b.name, undefined, { numeric: true })
          : a[sort] - b[sort]),
  );
  $("listname").textContent =
    page === "versions"
      ? "Previous and removed versions"
      : page === "duplicates"
        ? "Identical file contents"
        : browsing && !folder
          ? "All files"
          : "Files";
  for (const b of document.querySelectorAll("[data-sort]")) {
    b.querySelector("svg")?.remove();
    if (sort === b.dataset.sort)
      b.append(icon(order === 1 ? "arrow-up" : "arrow-down"));
  }
  $("layout").replaceChildren(icon(grid ? "list" : "layout-grid"));
  $("layout").ariaLabel = grid ? "List view" : "Grid view";
  $("rows").classList.toggle("grid", grid);
  $("rows").replaceChildren(
    ...output.slice(0, limit).map((r) => {
      const b = button(
        "",
        null,
        () => (r.dir ? navigate("home", r.path) : showFile(r)),
        "row item",
      );
      const title = node("span", "name");
      title.append(node("strong", "", r.name));
      if (r.dir)
        title.append(
          node("small", "", r.count + (r.count === 1 ? " file" : " files")),
        );
      else if (!browsing || filter) title.append(node("small", "", r.path));
      const thumb = node("span", "thumb");
      thumb.append(preview(r));
      const name = node("span", "identity");
      name.append(thumb, title);
      if (r.starred) name.append(icon("star"));
      b.append(
        name,
        node("span", "date", r.time ? date(r.time) : "—"),
        node("span", "bytes", size(r.size)),
        icon(r.dir ? "chevron-right" : "ellipsis"),
      );
      b.title = r.path;
      return b;
    }),
  );
  $("more").hidden = limit >= output.length;
  $("empty").hidden = !!output.length;
  $("empty").textContent =
    query || filter
      ? "No matches. Try a different file name or type."
      : {
          home: "Drop files here or use Upload to add your first file.",
          stars: "Open a file and select Star to keep it here.",
          media: "Upload a photo, video or audio file to preview it here.",
          versions: "Removed files and previous versions will appear here.",
          duplicates: "No identical files in this vault.",
        }[page];
}

function tools() {
  const root = $("tools");
  root.replaceChildren();
  function line(title, detail, ...controls) {
    const div = node("div", "setting"),
      label = node("div");
    label.append(node("strong", "", title), node("small", "", detail));
    div.append(label, ...controls);
    root.append(div);
    return div;
  }
  if (page === "transfers") {
    for (const job of uploads) {
      const div = line(
        job.file.name,
        job.note,
        button(
          job.paused ? "Resume" : "Pause",
          job.paused ? "play" : "pause",
          () => {
            job.paused = !job.paused;
            if (!job.paused) drain();
            tools();
          },
        ),
      );
      if (job.done || job.error) div.lastChild.remove();
      if (job.error)
        div.append(
          button("Retry", "rotate-ccw", () => {
            job.error = false;
            drain();
          }),
        );
      if (!job.done) {
        const bar = node("progress");
        bar.max = job.file.size || 1;
        bar.value = job.sent;
        bar.ariaLabel = job.file.name;
        div.firstChild.append(bar);
      }
    }
    if (s.job.state)
      line(
        s.job.account,
        s.job.error ||
          s.job.state +
            " · " +
            s.job.done +
            " of " +
            s.job.total +
            " blocks checked",
      );
    if (!uploads.length && !s.job.state)
      line(
        "No active transfers",
        "Upload a file or start a backup. Reselecting an interrupted upload reuses blocks already saved.",
      );
    return;
  }
  if (page === "sync") {
    line(
      "Automatic folder import",
      "Changes flow from a local folder into this vault every minute while unlocked. Source deletions never remove vault files.",
    );
    if (s.demo) {
      line(
        "Personal vault required",
        "The demo cannot read folders on your computer. Use the main app to enable sync.",
      );
      return;
    }
    for (const item of s.watch)
      line(
        item.alias,
        item.path,
        button("Stop", null, async () => {
          await api("unwatch", { alias: item.alias });
          await refresh();
        }),
      );
    root.append(
      button(
        "Watch folder",
        "folder-plus",
        async () => {
          const data = await promptFor(
            "Watch a folder",
            "Use an absolute path to a folder you own. Its contents will be copied now and included in Telegram sync if enabled. Use a new destination name.",
            [
              ["path", "Local folder path"],
              ["alias", "Destination folder name"],
            ],
            "Import",
          );
          if (data) {
            toast("Importing folder…");
            await api("watch", data);
            await refresh();
          }
        },
        "primary",
      ),
    );
    if (s.watch.length)
      root.append(
        button("Scan now", "refresh-cw", async () => {
          await api("scan");
          await refresh();
        }),
      );
    root.append(node("p", "", s.note));
    return;
  }
  line(
    "Integrity check",
    "Authenticate every stored file, including prior versions.",
    button("Check vault", "shield-check", async () => {
      const result = await api("audit");
      toast(result.checked + " file versions verified.");
    }),
  );
  if (!s.demo) {
    const enabled = !!s.shortcuts[s.name];
    line(
      "Device unlock",
      "Use a compatible passkey with user verification and PRF. Your device may offer biometrics or a PIN. The vault locks after 15 minutes of inactivity.",
      button(enabled ? "Disable" : "Set up", "fingerprint", async () => {
        let wrapped = "",
          password = "";
        if (!enabled) {
          const d = await promptFor(
            "Set up device unlock",
            "Confirm your passphrase. Your browser will prompt to create and use a device credential.",
            [["password", "Passphrase", "password"]],
            "Continue",
          );
          if (!d) return;
          password = d.password;
          wrapped = await deviceKey.enable(s.name, password);
        }
        await api("passkey", { wrapped, password });
        await refresh();
      }),
    );
    line(
      "File manager access",
      s.drive
        ? "WebDAV is active until you lock. Anyone with the address can read and change files. Keep it private."
        : "Enable a temporary WebDAV address on this computer for compatible file managers.",
      button(s.drive ? "Disable" : "Enable", "hard-drive", async () => {
        await api("drive", { enable: !s.drive });
        await refresh();
      }),
    );
    if (s.drive)
      root.append(
        button("Copy private address", "copy", async () => {
          await navigator.clipboard.writeText(s.drive);
          toast("Address copied. Clear your clipboard after use.");
        }),
      );
    line(
      "Telegram sync",
      "Sync encrypted files and history via Saved Messages while unlocked. On your phone, sign in and choose vault " +
        s.tag +
        ".",
      button("Connect", "plus", () => connect()),
    );
    for (const a of s.accounts) {
      const r = a.receipt;
      line(
        a.name + (a.sync ? " · Auto-sync on" : ""),
        r
          ? (a.sync ? "Last sync " : "Last backup ") +
              new Date(r.time).toLocaleString() +
              " · " +
              r.uploaded +
              " new blocks"
          : "No completed backup",
        button(
          a.sync ? "Pause sync" : "Enable sync",
          "refresh-cw",
          async () => {
            if (
              !a.sync &&
              !(await promptFor(
                "Sync with " + a.name + "?",
                "Sync all encrypted versions and deletions with this account. Other accounts will switch to manual backups.",
                [],
                "Enable sync",
              ))
            )
              return;
            await api("autosync", { id: a.id, enable: !a.sync });
            await refresh();
          },
        ),
        button(a.sync ? "Sync now" : "Back up", "cloud-upload", async () => {
          if (a.sync) {
            await api("backup", { id: a.id });
            return refresh();
          }
          if (
            !(await promptFor(
              "Back up to " + a.name + "?",
              "This sends encrypted versions, including recovery history, to this account’s Saved Messages. Existing backups stay there.",
              [],
              "Back up",
            ))
          )
            return;
          await api("backup", { id: a.id });
          await refresh();
          navigate("transfers");
        }),
        button("Remove", null, async () => {
          if (
            await promptFor(
              "Remove this connection?",
              "This forgets the local session. Revoke it in Telegram Devices as well. Cloud files are retained.",
              [],
              "Remove",
            )
          ) {
            await api("disconnect", { id: a.id });
            await refresh();
          }
        }),
      );
    }
  } else
    line(
      "Temporary demo",
      "All sample files are local. Telegram, device enrollment and watched folders are available in the main app. Quit to discard this vault.",
    );
  line(
    "Ternvault for Android",
    "Sign in to the same Telegram account and unlock with your vault passphrase. Both devices keep offline copies. For individual files, Offline copy still creates a portable .tern file.",
  );
  line(
    "Exit Ternvault",
    "Close the local service after use. Closing this tab alone leaves the service running.",
    button("Quit", "power", quit),
  );
}
async function connect(join = false) {
  try {
    await signIn(join);
  } finally {
    await api("cancel").catch(() => {});
  }
}
async function signIn(join) {
  const config = await promptFor(
    "Connect Telegram",
    join
      ? "Use your API credentials from my.telegram.org to find synced vaults in Saved Messages."
      : "Use your API credentials from my.telegram.org. Signing in enables automatic sync of this vault and its encrypted history to Saved Messages. Previous accounts switch to manual backups.",
    [
      ["api", "API ID"],
      ["secret", "API hash", "password"],
      ["phone", "Phone including country code", "tel"],
    ],
    "Send code",
  );
  if (!config) return;
  await api("connect", config);
  const code = await promptFor(
    "Verify Telegram",
    "Enter the code received in Telegram.",
    [["code", "Login code", "password"]],
    "Verify",
  );
  if (!code) return;
  let res = await api("confirm", code);
  if (res.twoFactor) {
    const pw = await promptFor(
      "Two-step verification",
      "Enter your Telegram password.",
      [["password", "Password", "password"]],
      "Connect",
    );
    if (!pw) return;
    res = await api("confirm", pw);
  }
  if (join) {
    if (!res.tags?.length)
      throw Error(
        "No vaults found. Enable sync on the first device, then try again.",
      );
    const choice = await promptFor(
      "Open a synced vault",
      "Match the ID on your other device. This computer will download all encrypted files and history, then sync automatically.",
      [
        ["tag", "Vault ID", res.tags],
        ["name", "New local name", "text", "Personal"],
        ["password", "Vault passphrase", "password"],
      ],
      "Open and sync",
    );
    if (!choice) return;
    await api("join", choice);
    $("login").reset();
  }
  await refresh();
}
function queue(files) {
  const base = page === "home" && !$("query").value ? folder : "";
  for (const file of files)
    uploads.unshift({ file, path: base + file.name, note: "Queued", sent: 0 });
  drain();
}
async function transfer(job) {
  const file = job.file;
  const old = s.rows.find((r) => r.active && r.path === job.path);
  if (old && !job.expected) {
    if (
      !(await promptFor(
        "Save a new version?",
        job.path +
          " already exists. The current version will move to Recovery.",
        [],
        "Save version",
      ))
    ) {
      job.done = true;
      job.note = "Skipped";
      return;
    }
    job.expected = old.id;
  }
  const hashes = [];
  job.sent = 0;
  for (let i = 0; i < file.size; i += s.block) {
    if (job.paused) return;
    job.note = "Checking " + size(i) + " of " + size(file.size);
    const bytes = await file.slice(i, i + s.block).arrayBuffer();
    hashes.push(
      Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        (n) => n.toString(16).padStart(2, "0"),
      ).join(""),
    );
  }
  const missing = new Set((await api("plan", { hashes })).missing);
  let reused = 0;
  for (let i = 0; i < hashes.length; i++) {
    if (job.paused) return;
    const part = file.slice(i * s.block, (i + 1) * s.block);
    if (missing.delete(hashes[i])) await api("block?sha=" + hashes[i], part);
    else reused += part.size;
    job.sent += part.size;
    job.note = size(job.sent) + " of " + size(file.size);
  }
  if (job.paused) return;
  await api("finish", {
    hashes,
    path: job.path,
    size: file.size,
    expected: job.expected,
  });
  job.done = true;
  job.note = "Saved · " + size(reused) + " reused";
  await refresh();
}
async function drain() {
  if (uploading) return;
  uploading = true;
  $("connection").textContent = "Importing files";
  let job;
  while ((job = uploads.find((t) => !t.paused && !t.done && !t.error))) {
    try {
      await transfer(job);
      if (job.done) toast(job.file.name + " · " + job.note);
    } catch (e) {
      job.note = e.message;
      job.error = true;
      toast(e.message);
    }
  }
  uploading = false;
  await run(() => refresh());
}
async function quit() {
  if (
    !(await promptFor(
      "Quit Ternvault?",
      s.demo
        ? "All files in this demo will be discarded."
        : "Running transfers will stop. Unfinished blocks can be reused on retry.",
      [],
      "Quit",
    ))
  )
    return;
  await api("quit");
  closed = true;
  document.body.replaceChildren(
    node("p", "empty", "Ternvault has stopped. You can close this tab."),
  );
}
function bind() {
  document
    .querySelectorAll("[data-i]")
    .forEach((i) => i.replaceWith(icon(i.dataset.i)));
  for (const [key, [name, symbol]] of Object.entries(labels)) {
    if (key === "settings") continue;
    const b = button(name, symbol, () => navigate(key));
    b.dataset.page = key;
    $("nav").append(b);
  }
  document.querySelector("[data-page=settings]").onclick = () =>
    navigate("settings");
  $("login").onsubmit = (e) => {
    e.preventDefault();
    run(() => enter($("password").value), $("unlock"));
  };
  $("switch-mode").onclick = () => {
    create = !create;
    $("login").reset();
    login();
  };
  $("profile").onchange = login;
  $("use-key").onclick = () =>
    run(async () => {
      const name = $("profile").value;
      await enter(await deviceKey.unlock(name, s.shortcuts[name]));
    }, $("use-key"));
  $("join").onclick = () => run(() => connect(true), $("join"));
  $("cancel").onclick = () => $("modal").close();
  $("close").onclick = () => $("drawer").close();
  $("drawer").onclose = () => $("preview").replaceChildren();
  $("menu").onclick = () => $("rail").classList.toggle("show");
  $("main").onclick = () => $("rail").classList.remove("show");
  $("profile-button").onclick = () => navigate("settings");
  $("tasks").onclick = () => navigate("transfers");
  $("lock").onclick = () =>
    run(async () => {
      if (s.demo) return quit();
      if (uploading) throw Error("Pause imports first.");
      await api("lock");
      await refresh();
    });
  document.querySelector(".exit").onclick = () => run(quit);
  $("add").onclick = () => $("picker").click();
  $("picker").onchange = (e) => {
    queue([...e.target.files]);
    e.target.value = "";
  };
  for (const action of ["dragover", "drop"])
    document.addEventListener(action, (e) => {
      e.preventDefault();
      if (
        action === "drop" &&
        s.open &&
        !document.querySelector("dialog[open]")
      )
        queue([...e.dataTransfer.files]);
    });
  $("mkdir").onclick = () =>
    run(async () => {
      const d = await promptFor(
        "New folder",
        "Create a folder in " + (folder || "My files") + ".",
        [["name", "Folder name"]],
        "Create",
      );
      if (d) {
        await api("folder", { path: folder + d.name });
        await refresh();
      }
    });
  $("query").oninput = () => {
    const term = $("query").value;
    if (!["home", "versions"].includes(page)) navigate("home");
    $("query").value = term;
    limit = 100;
    draw();
  };
  $("filter").onchange = draw;
  $("layout").onclick = () => {
    grid = !grid;
    draw();
  };
  $("more").onclick = () => {
    limit += 100;
    draw();
  };
  document.querySelectorAll("[data-sort]").forEach(
    (b) =>
      (b.onclick = () => {
        order = sort === b.dataset.sort ? -order : 1;
        sort = b.dataset.sort;
        draw();
      }),
  );
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && s.open) {
      e.preventDefault();
      $("query").select();
    }
    if (e.key === "Escape") $("rail").classList.remove("show");
  });
  let touch = 0;
  for (const event of ["pointerdown", "keydown"])
    document.addEventListener(event, () => {
      if (s.open && Date.now() - touch > 30000) {
        touch = Date.now();
        api("touch").catch(() => {});
      }
    });
  setInterval(() => {
    if (uploading && page === "transfers") tools();
  }, 400);
  setInterval(() => {
    if (!closed && s.open)
      refresh(true).catch(() =>
        toast("Local service unavailable. Restart Ternvault."),
      );
  }, 3500);
  run(() => refresh());
}
bind();
