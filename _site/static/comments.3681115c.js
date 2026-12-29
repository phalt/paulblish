// Comments on highlighted text, stored in readers' AT Protocol accounts (spec 8.19).
// Reading needs no sign-in. comments-auth.js is loaded only to sign in and write.

const COLLECTION = "software.paulwrites.annotation";
const HIDE_COLLECTION = "software.paulwrites.annotationHide";
const INDEX = "https://constellation.microcosm.blue"; // which records link to this page
const RECORDS = "https://slingshot.microcosm.blue"; // the records themselves
const PROFILES = "https://public.api.bsky.app"; // names, avatars, moderation labels

const CONTEXT = 64;
const MAX_QUOTE = 1000;
const MAX_TEXT = 3000;
const RECENT_MS = 10 * 60 * 1000; // how long the index may take to show a change
const MAX_RECORDS = 500; // per page of the site
const WIDE = "(min-width: 1200px)"; // room for the margin column, same as the table of contents

const READER_SCOPE = `atproto repo:${COLLECTION}?action=create&action=delete`;
const OWNER_SCOPE = `${READER_SCOPE} repo:${HIDE_COLLECTION}?action=create&action=delete`;

// === Quotes: plain string functions ===

export function describe(text, start, end) {
  return {
    exact: text.slice(start, end),
    prefix: text.slice(Math.max(0, start - CONTEXT), start),
    suffix: text.slice(end, end + CONTEXT),
  };
}

function matching(a, b, fromEnd) {
  let n = 0;
  const at = (s) => s[fromEnd ? s.length - 1 - n : n];
  while (n < a.length && n < b.length && at(a) === at(b)) n++;
  return n;
}

// The context picks between repeated passages. A passage that is still ambiguous is not guessed.
export function locate(text, { exact, prefix = "", suffix = "" }) {
  const hits = [];
  for (let start = text.indexOf(exact); start !== -1; start = text.indexOf(exact, start + 1)) {
    const end = start + exact.length;
    const before = matching(text.slice(Math.max(0, start - CONTEXT), start), prefix, true);
    hits.push({ start, end, score: before + matching(text.slice(end, end + CONTEXT), suffix, false) });
  }
  hits.sort((a, b) => b.score - a.score);
  if (!hits.length || hits[0].score === hits[1]?.score) return null;
  return { start: hits[0].start, end: hits[0].end };
}

// === Records: written by anyone, so nothing in them is trusted ===

const isText = (value, max) => typeof value === "string" && value.trim() !== "" && value.length <= max;
const isContext = (value) => value === undefined || (typeof value === "string" && value.length <= 1000);

export function parseComment({ uri, cid, did, value }, subject) {
  if (value?.subject !== subject || !isText(value.text, MAX_TEXT * 4) || Number.isNaN(Date.parse(value.createdAt))) {
    return null;
  }
  const comment = { uri, cid, did, text: value.text, createdAt: new Date(value.createdAt) };
  if (value.reply !== undefined) {
    const root = value.reply?.root?.uri;
    return typeof root === "string" ? { ...comment, root } : null;
  }
  const quote = value.target;
  if (!isText(quote?.exact, MAX_QUOTE * 4) || !isContext(quote.prefix) || !isContext(quote.suffix)) return null;
  return { ...comment, quote };
}

export function buildThreads(comments) {
  const byDate = [...comments].sort((a, b) => a.createdAt - b.createdAt);
  const threads = new Map(byDate.filter((c) => c.quote).map((c) => [c.uri, { root: c, replies: [] }]));
  for (const c of byDate) if (c.root) threads.get(c.root)?.replies.push(c); // no root on the page: not shown
  return [...threads.values()];
}

// The index can lag behind a reader's own changes. recent is [{ uri, at, cid, value }], without value for a deletion.
export function applyRecent(records, recent, { collection, subject, did, now }) {
  const byUri = new Map(records.map((record) => [record.uri, record]));
  for (const { uri, at, cid, value } of recent) {
    const [author, type] = uri.slice("at://".length).split("/");
    if (now - at > RECENT_MS || type !== collection || (did && author !== did)) continue;
    if (!value) byUri.delete(uri);
    else if (value.subject === subject) byUri.set(uri, { uri, cid, did: author, value });
  }
  return [...byUri.values()];
}

// Labels an account puts on itself are not moderation
export function isModerated(profile) {
  return (profile.labels ?? []).some((label) => label.src !== profile.did && !label.neg);
}

// === Network ===

async function query(base, method, params) {
  const response = await fetch(`${base}/xrpc/${method}?${new URLSearchParams(params)}`, {
    headers: { accept: "application/json" },
  });
  if (!response.ok) throw Object.assign(new Error(`${method} answered ${response.status}`), { status: response.status });
  return response.json();
}

async function linkedRecords(collection, subject, onlyDid) {
  const links = [];
  let cursor;
  do {
    const params = [["subject", subject], ["source", `${collection}:subject`], ["limit", "100"]];
    if (onlyDid) params.push(["did", onlyDid]);
    if (cursor) params.push(["cursor", cursor]);
    const page = await query(INDEX, "blue.microcosm.links.getBacklinks", params);
    links.push(...page.records.filter((r) => r.collection === collection && (!onlyDid || r.did === onlyDid)));
    cursor = page.cursor;
  } while (cursor && links.length < MAX_RECORDS);

  const records = await Promise.all(
    links.map(async ({ did, rkey }) => {
      const uri = `at://${did}/${collection}/${rkey}`;
      try {
        const { cid, value } = await query(RECORDS, "blue.microcosm.repo.getRecordByUri", { at_uri: uri });
        return { uri, cid, did, value };
      } catch (error) {
        // Deleted, but still in the index. Any other failure must not look like "no comments" or "not hidden".
        if (error.status === 400 || error.status === 404) return null;
        throw error;
      }
    }),
  );
  const options = { collection, subject, did: onlyDid, now: Date.now() };
  return applyRecent(records.filter(Boolean), readRecent(), options);
}

const readRecent = () => JSON.parse(localStorage.getItem("comments-recent") ?? "[]");

function remember(change) {
  const now = Date.now();
  const kept = readRecent().filter(({ uri, at }) => uri !== change.uri && now - at <= RECENT_MS);
  localStorage.setItem("comments-recent", JSON.stringify([...kept, { ...change, at: now }]));
}

async function loadProfiles(dids) {
  const batches = [];
  for (let i = 0; i < dids.length; i += 25) batches.push(dids.slice(i, i + 25));
  const pages = await Promise.all(
    batches.map((batch) => query(PROFILES, "app.bsky.actor.getProfiles", batch.map((did) => ["actors", did]))),
  );
  return new Map(pages.flatMap((page) => page.profiles).map((profile) => [profile.did, profile]));
}

// === Page text: what the author wrote, without buttons, tools and program output ===

const NOT_TEXT = "button, script, style, svg, .code-header, .linenos, .code-output, .html-embed, .mermaid, .diagram";

function readText(body) {
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, (node) =>
    node.nodeType === Node.ELEMENT_NODE && node.matches(NOT_TEXT) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  );
  let text = "";
  const points = []; // points[i] is where text[i] is in the page
  for (let node; (node = walker.nextNode()); ) {
    if (node.nodeType !== Node.TEXT_NODE) continue;
    for (let i = 0; i < node.data.length; i++) {
      const space = /\s/.test(node.data[i]);
      if (space && (text === "" || text.endsWith(" "))) continue;
      text += space ? " " : node.data[i];
      points.push([node, i]);
    }
  }
  return { text, points };
}

function toRange({ points }, start, end) {
  const range = document.createRange();
  range.setStart(...points[start]);
  const [node, offset] = points[end - 1];
  range.setEnd(node, offset + 1);
  return range;
}

function quoteFromRange(body, range) {
  if (!body.contains(range.startContainer) || !body.contains(range.endContainer)) return null;
  const { text, points } = readText(body);
  let start = points.findIndex(([node, offset]) => range.comparePoint(node, offset) >= 0);
  if (start === -1) return null;
  let end = start;
  while (end < points.length && range.comparePoint(points[end][0], points[end][1] + 1) === 0) end++;
  while (start < end && text[start] === " ") start++;
  while (end > start && text[end - 1] === " ") end--;
  const quote = describe(text, start, end);
  // A quote that can't be found again would make a lost comment
  return start < end && end - start <= MAX_QUOTE && locate(text, quote) ? quote : null;
}

function quoteFromSelection(body) {
  const selection = getSelection();
  return selection.isCollapsed || !selection.rangeCount ? null : quoteFromRange(body, selection.getRangeAt(0));
}

// === Interface ===

const ICON =
  '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M12 7v6M9 10h6"/></svg>';

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("aria-") || key === "role") node.setAttribute(key, value);
    else node[key] = value;
  }
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

function start(root) {
  const site = `https://${root.dataset.site}`;
  const subject = site + root.dataset.path;
  const owner = root.dataset.owner;
  const body = document.querySelector(".article-body");
  const layer = root.querySelector(".comments-layer");
  const footer = root.querySelector(".comments-footer");
  const dialog = root.querySelector("dialog");
  const hint = document.querySelector(".comments-hint"); // missing in older custom templates
  const wide = matchMedia(WIDE);

  let comments = [];
  let hidden = new Map(); // comment uri -> uri of the owner's hide record
  let profiles = new Map();
  let placed = [];
  let lost = [];
  let active = []; // uris of the open threads
  let failed = false;
  let draft = null; // { quote } or { root }, with text
  let signingIn = false; // the sign-in form below the article is open
  let me = JSON.parse(localStorage.getItem("comments-account") ?? "null"); // { did, handle }

  // --- Sign-in and writing ---

  let authModule;
  async function auth() {
    authModule ??= import(root.dataset.auth).then((module) => {
      module.configure(site, OWNER_SCOPE);
      return module;
    });
    return authModule;
  }

  function account(value) {
    me = value;
    if (value) localStorage.setItem("comments-account", JSON.stringify(value));
    else localStorage.removeItem("comments-account");
  }

  async function write(method, collection, body) {
    const module = await auth();
    try {
      return await module.call(me.did, `com.atproto.repo.${method}`, { repo: me.did, collection, ...body });
    } catch (error) {
      if (!(error instanceof module.SignedOutError)) throw error;
      account(null);
      signingIn = !draft;
      draw();
      if (!draft) alert("Your sign-in has ended. Sign in again below the article.");
      throw new Error("Your sign-in has ended. Sign in again.");
    }
  }

  async function create(collection, fields) {
    const value = { $type: collection, subject, ...fields, createdAt: new Date().toISOString() };
    const { uri, cid } = await write("createRecord", collection, { record: value });
    remember({ uri, cid, value });
    return { uri, cid, did: me.did, value };
  }
  async function remove(collection, uri) {
    await write("deleteRecord", collection, { rkey: uri.split("/").pop() });
    remember({ uri });
  }

  async function post() {
    const text = draft.text.trim();
    const record = { text };
    if (draft.quote) {
      record.target = draft.quote;
    } else {
      const thread = visibleThreads().find((t) => t.root.uri === draft.root);
      if (!thread) throw new Error("This thread was deleted.");
      const ref = ({ uri, cid }) => ({ uri, cid });
      record.reply = { root: ref(thread.root), parent: ref(thread.replies.at(-1) ?? thread.root) };
    }
    const comment = parseComment(await create(COLLECTION, record), subject);
    comments.push(comment);
    active = [comment.root ?? comment.uri];
    draft = null;
    sessionStorage.removeItem("comments-draft");
    place();
  }

  // --- Which comments show ---

  function visible(comment) {
    if (hidden.has(comment.uri) && me?.did !== owner) return false; // the owner sees them, marked, to undo it
    if (comment.did === me?.did) return true;
    const profile = profiles.get(comment.did);
    return profile !== undefined && !isModerated(profile);
  }

  const visibleThreads = () => buildThreads(comments.filter(visible));

  function place() {
    const page = readText(body);
    placed = [];
    lost = [];
    for (const thread of visibleThreads()) {
      const hit = locate(page.text, thread.root.quote);
      if (hit) placed.push({ ...thread, ...hit, range: toRange(page, hit.start, hit.end) });
      else lost.push(thread);
    }
    placed.sort((a, b) => a.start - b.start);
    if (draft?.quote) {
      const hit = locate(page.text, draft.quote);
      draft.range = hit && toRange(page, hit.start, hit.end);
    }
    draw();
  }

  // --- Drawing ---

  // Runs an action from a button, and shows a failure beside it
  function button(text, action, className = "") {
    const node = el("button", { type: "button", textContent: text, className });
    node.onclick = async (event) => {
      event.stopPropagation();
      node.disabled = true;
      node.parentElement.querySelector(".comment-error")?.remove();
      try {
        await action();
      } catch (error) {
        node.after(el("span", { className: "comment-error", role: "alert", textContent: error.message }));
      }
      node.disabled = false;
    };
    return node;
  }

  function drawComment(comment) {
    const mine = comment.did === me?.did;
    const profile = profiles.get(comment.did);
    // This label asks apps not to show the account to signed-out readers
    const discreet = (profile?.labels ?? []).some((label) => label.val === "!no-unauthenticated");
    const handle = profile?.handle ?? (mine ? me.handle : comment.did);
    const name = (!discreet && profile?.displayName) || handle;
    const avatar = !discreet && profile?.avatar?.startsWith("https://") ? profile.avatar : null;
    const isHidden = hidden.has(comment.uri);

    const actions = el("div", { className: "comment-actions" });
    if (mine) {
      actions.append(
        button("Delete", async () => {
          if (!confirm("Delete this comment?")) return;
          await remove(COLLECTION, comment.uri);
          comments = comments.filter((c) => c !== comment);
          place();
        }),
      );
    }
    if (me?.did === owner && !mine) {
      actions.append(
        button(isHidden ? "Show" : "Hide", async () => {
          if (isHidden) {
            await remove(HIDE_COLLECTION, hidden.get(comment.uri));
            hidden.delete(comment.uri);
          } else {
            hidden.set(comment.uri, (await create(HIDE_COLLECTION, { annotation: comment.uri })).uri);
          }
          place();
        }),
      );
    }
    return el(
      "div",
      { className: isHidden ? "comment comment-hidden" : "comment" },
      el(
        "div",
        { className: "comment-author" },
        avatar ? el("img", { src: avatar, alt: "", loading: "lazy" }) : el("i", { textContent: name[0].toUpperCase() }),
        el("a", {
          href: `https://bsky.app/profile/${comment.did}`,
          title: `@${handle}`,
          textContent: name,
          rel: "nofollow ugc noopener",
          target: "_blank",
        }),
        el("time", {
          dateTime: comment.createdAt.toISOString(),
          textContent: comment.createdAt.toLocaleDateString(undefined, { day: "numeric", month: "short" }),
        }),
      ),
      el("p", { textContent: comment.text }),
      isHidden && el("small", { textContent: "Hidden from readers" }),
      actions.childElementCount > 0 && actions,
    );
  }

  function openDraft(next) {
    draft = { text: "", ...next };
    if (next.root) active = [next.root];
    getSelection().removeAllRanges();
    tip.hidden = true;
    place();
    root.querySelector(".comment-form textarea")?.focus();
  }

  function closeDraft() {
    draft = null;
    sessionStorage.removeItem("comments-draft");
    draw();
  }

  function drawForm() {
    const text = el("textarea", {
      value: draft.text,
      maxLength: MAX_TEXT,
      rows: 3,
      placeholder: draft.quote ? "Write a comment" : "Write a reply",
      "aria-label": draft.quote ? "Comment" : "Reply",
    });
    text.oninput = () => (draft.text = text.value);
    const form = el("div", { className: "comment-form" }, text);
    const cancel = button("Cancel", closeDraft);
    if (me) {
      const send = button("Post", async () => {
        if (!draft.text.trim()) return text.focus();
        await post();
      }, "comment-primary");
      form.append(
        el("div", { className: "comment-actions" }, send, cancel),
        el("small", { textContent: `Public, from your account @${me.handle}` }),
      );
    } else {
      form.append(drawSignIn("Sign in with Bluesky or another AT Protocol account to post."), el("div", { className: "comment-actions" }, cancel));
    }
    form.onclick = (event) => event.stopPropagation();
    return form;
  }

  // The handle field suggests accounts. Any other handle can still be typed in full.
  let lists = 0;
  function drawSignIn(message) {
    const listId = `comment-people-${lists++}`;
    const input = el("input", {
      type: "text",
      role: "combobox",
      placeholder: "your-name.bsky.social",
      autocomplete: "off",
      autocapitalize: "off",
      spellcheck: false,
      "aria-label": "Your Bluesky or AT Protocol handle",
      "aria-autocomplete": "list",
      "aria-expanded": "false",
      "aria-controls": listId,
    });
    const list = el("ul", { id: listId, role: "listbox", hidden: true, "aria-label": "Accounts" });
    let timer;
    let lookup;
    let index = -1;

    function close() {
      clearTimeout(timer);
      lookup?.abort();
      list.hidden = true;
      index = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    function pick(handle) {
      input.value = handle;
      close();
      input.focus();
    }
    function mark(next) {
      const items = [...list.children];
      index = (next + items.length) % items.length;
      items.forEach((item, i) => item.setAttribute("aria-selected", String(i === index)));
      input.setAttribute("aria-activedescendant", items[index].id);
    }
    async function suggest(q) {
      lookup = new AbortController();
      const { signal } = lookup;
      try {
        const url = `${PROFILES}/xrpc/app.bsky.actor.searchActorsTypeahead?${new URLSearchParams({ q, limit: "5" })}`;
        const { actors } = await (await fetch(url, { signal })).json();
        if (signal.aborted) return;
        const items = actors.map((actor, i) => {
          const item = el(
            "li",
            { id: `${listId}-${i}`, role: "option", "aria-selected": "false" },
            actor.avatar ? el("img", { src: actor.avatar, alt: "" }) : el("i"),
            el("b", { textContent: actor.displayName || actor.handle }),
            el("span", { textContent: `@${actor.handle}` }),
          );
          item.onmousedown = (event) => {
            event.preventDefault(); // keep the focus in the field
            pick(actor.handle);
          };
          return item;
        });
        list.replaceChildren(...items);
        list.hidden = !items.length;
        input.setAttribute("aria-expanded", String(items.length > 0));
      } catch {
        if (!signal.aborted) close(); // suggestions are optional
      }
    }
    input.oninput = () => {
      close();
      const q = input.value.trim().replace(/^@/, "");
      if (q.length > 1) timer = setTimeout(suggest, 150, q);
    };
    input.onblur = close;

    const go = button("Sign in", async () => {
      const handle = input.value.trim().replace(/^@/, "");
      if (!handle) return input.focus();
      if (location.hostname === "localhost") {
        throw new Error("To sign in on a local preview, open it at http://127.0.0.1 instead of localhost.");
      }
      if (draft) {
        const { quote, root: replyTo, text } = draft;
        sessionStorage.setItem("comments-draft", JSON.stringify({ quote, root: replyTo, text, path: location.pathname }));
      }
      sessionStorage.setItem("comments-return", location.pathname);
      try {
        await (await auth()).signIn(handle, (did) => (did === owner ? OWNER_SCOPE : READER_SCOPE));
      } catch (error) {
        console.error(error);
        throw new Error("Could not start the sign-in. Check the handle and try again.");
      }
    }, "comment-primary");

    input.onkeydown = (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        if (index >= 0) pick(list.children[index].lastChild.textContent.slice(1));
        else go.click();
      } else if (!list.hidden && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
        event.preventDefault();
        mark(event.key === "ArrowDown" ? index + 1 : Math.max(index, 0) - 1);
      } else if (!list.hidden && event.key === "Escape") {
        event.preventDefault(); // close the list, not the dialog
        event.stopPropagation();
        close();
      }
    };
    return el(
      "div",
      { className: "comment-sign-in" },
      el("small", { textContent: message }),
      el("div", { className: "comment-handle" }, input, list),
      go,
    );
  }

  function drawThread(thread, open) {
    const { uri } = thread.root;
    const card = el("div", { className: open ? "comment-thread comment-open" : "comment-thread" });
    card.append(drawComment(thread.root));
    if (open) card.append(...thread.replies.map(drawComment));
    const replying = draft?.root === uri;
    if (replying) card.append(drawForm());
    else {
      const more = !open && thread.replies.length;
      const label = more ? `${more} ${more === 1 ? "reply" : "replies"}` : "Reply";
      card.append(button(label, () => (more ? show([uri]) : openDraft({ root: uri })), "comment-reply"));
    }
    return card;
  }

  function show(uris) {
    active = uris;
    draw();
  }

  const box = (range) => {
    const rects = range.getClientRects();
    return { first: rects[0] ?? range.getBoundingClientRect(), last: rects[rects.length - 1] ?? range.getBoundingClientRect() };
  };

  // Cards sit beside their text. The open one is exactly beside it, and the others make room.
  function drawMargin(origin) {
    const cards = placed.map((thread) => {
      const open = active.includes(thread.root.uri);
      const node = drawThread(thread, open);
      node.onclick = () => !open && show([thread.root.uri]);
      return { node, open, start: thread.start, top: box(thread.range).first.top - origin.top };
    });
    if (draft?.range) {
      const node = el("div", { className: "comment-thread comment-open" }, drawForm());
      cards.push({ node, open: true, draft: true, top: box(draft.range).first.top - origin.top });
      cards.sort((a, b) => a.top - b.top);
    }
    layer.append(...cards.map((card) => card.node));
    const gap = 12;
    const heights = cards.map((card) => card.node.offsetHeight + gap);
    const pinned = Math.max(0, cards.findIndex((card) => (draft?.range ? card.draft : card.open)));
    for (let i = pinned - 1; i >= 0; i--) cards[i].top = Math.min(cards[i].top, cards[i + 1].top - heights[i]);
    for (let i = pinned + 1; i < cards.length; i++) {
      cards[i].top = Math.max(cards[i].top, cards[i - 1].top + heights[i - 1]);
    }
    for (const card of cards) card.node.style.top = `${card.top}px`;
  }

  // Narrow screens: a dot under the end of the text opens the threads in a sheet
  function drawDots(origin) {
    const dots = [];
    for (const thread of placed) {
      const { last } = box(thread.range);
      const [x, y] = [last.right - origin.left, last.bottom - origin.top];
      const near = dots.find((dot) => Math.abs(dot.x - x) < 24 && Math.abs(dot.y - y) < 12);
      if (near) near.threads.push(thread);
      else dots.push({ x, y, threads: [thread] });
    }
    for (const { x, y, threads } of dots) {
      const count = threads.reduce((sum, thread) => sum + 1 + thread.replies.length, 0);
      const dot = el("button", {
        type: "button",
        className: "comment-dot",
        "aria-label": `${count} ${count === 1 ? "comment" : "comments"}`,
      }, el("b", { textContent: String(count) }));
      dot.style.cssText = `left:${x}px;top:${y}px`;
      dot.onclick = () => show(threads.map((thread) => thread.root.uri));
      layer.append(dot);
    }
  }

  function drawSheet() {
    const threads = placed.filter((thread) => active.includes(thread.root.uri));
    const content = [];
    for (const thread of threads) {
      content.push(el("blockquote", { textContent: thread.root.quote.exact }), drawThread(thread, true));
    }
    if (draft?.quote) content.push(el("blockquote", { textContent: draft.quote.exact }), drawForm());
    if (!content.length) return dialog.close();
    dialog.replaceChildren(
      el("header", {}, el("b", { textContent: "Comments" }), button("Close", () => dialog.close())),
      ...content,
    );
    if (!dialog.open) dialog.showModal();
  }

  // Beside the reading time: the first sign that the article takes comments
  function drawHint() {
    if (!hint) return;
    const count = placed.reduce((sum, thread) => sum + 1 + thread.replies.length, 0);
    hint.hidden = false;
    hint.innerHTML = ICON;
    hint.append(
      count
        ? button(`${count} ${count === 1 ? "comment" : "comments"}`, () => {
            const [first] = placed;
            const { top } = box(first.range).first;
            scrollTo({ top: top + scrollY - innerHeight / 3 });
            show([first.root.uri]);
          })
        : "Select text to comment",
    );
  }

  function drawFooter() {
    const line = el("p", { className: "comments-account" });
    if (me) {
      line.append(
        `Select text to comment on it. Signed in as @${me.handle}. `,
        button("Sign out", async () => {
          const { did } = me;
          account(null);
          draw();
          await (await auth()).signOut(did);
        }),
      );
    } else {
      line.append("Select text to comment on it. ", button("Sign in", () => {
        signingIn = !signingIn;
        draw();
      }));
    }
    footer.replaceChildren(line);
    if (failed) footer.append(el("p", { role: "status", textContent: "Comments could not load. Reload the page to try again." }));
    if (!me && signingIn) footer.append(drawSignIn("Use your Bluesky or other AT Protocol account."));
    if (!lost.length) return;
    footer.append(el("h2", { textContent: "Comments on text that has changed" }));
    for (const thread of lost) {
      footer.append(el("blockquote", { textContent: thread.root.quote.exact }), drawThread(thread, true));
    }
  }

  function draw() {
    const typing = document.activeElement?.closest(".comment-form textarea");
    const cursor = typing && root.contains(typing) ? typing.selectionStart : null;
    layer.replaceChildren();
    if (window.Highlight && CSS.highlights) {
      const open = placed.filter((thread) => active.includes(thread.root.uri)).map((thread) => thread.range);
      if (draft?.range) open.push(draft.range);
      CSS.highlights.set("comment", new Highlight(...placed.map((thread) => thread.range)));
      CSS.highlights.set("comment-open", new Highlight(...open));
    }
    const origin = layer.getBoundingClientRect();
    if (wide.matches) {
      if (dialog.open) dialog.close();
      drawMargin(origin);
    } else {
      drawDots(origin);
      drawSheet();
    }
    drawFooter();
    drawHint();
    if (cursor !== null) {
      const next = root.querySelector(".comment-form textarea");
      next?.focus({ preventScroll: true });
      next?.setSelectionRange(cursor, cursor);
    }
  }

  // --- Events ---

  dialog.addEventListener("close", () => {
    if (wide.matches) return;
    active = [];
    draft = null;
    sessionStorage.removeItem("comments-draft");
    dialog.replaceChildren();
    draw();
  });
  dialog.addEventListener("click", (event) => event.target === dialog && dialog.close());

  const tip = el("button", { type: "button", className: "comment-tip", textContent: "Comment", hidden: true });
  root.append(tip);
  let selected = null;
  tip.onpointerdown = (event) => event.preventDefault(); // keep the selection
  tip.onclick = () => openDraft({ quote: selected });

  // Beside the paragraph under the mouse
  const add = el("button", { type: "button", className: "comment-add", title: "Comment on this", hidden: true });
  add.setAttribute("aria-label", "Comment on this paragraph");
  add.innerHTML = ICON;
  root.append(add);
  let hovered = null;
  body.addEventListener("mouseover", (event) => {
    if (event.target.closest(NOT_TEXT)) return;
    const block = event.target.closest("p, li, h1, h2, h3, h4, h5, h6, pre");
    if (!block || block === hovered?.block || !body.contains(block)) return;
    const range = document.createRange();
    range.selectNodeContents(block);
    const quote = quoteFromRange(body, range);
    hovered = { block, quote };
    add.hidden = !quote;
    if (quote) add.style.top = `${block.getBoundingClientRect().top - layer.getBoundingClientRect().top}px`;
  });
  body.closest("main").addEventListener("mouseleave", () => {
    hovered = null;
    add.hidden = true;
  });
  add.onclick = () => {
    add.hidden = true;
    openDraft({ quote: hovered.quote });
    hovered = null;
  };

  let settle;
  document.addEventListener("selectionchange", () => {
    clearTimeout(settle);
    settle = setTimeout(() => {
      selected = dialog.open ? null : quoteFromSelection(body);
      tip.hidden = !selected;
      if (!selected) return;
      const rect = getSelection().getRangeAt(0).getBoundingClientRect();
      const origin = layer.getBoundingClientRect();
      tip.style.left = `${rect.left + rect.width / 2 - origin.left}px`;
      tip.style.top = `${rect.top - origin.top}px`;
    }, 100);
  });

  body.addEventListener("click", (event) => {
    if (!getSelection().isCollapsed || event.target.closest("a, button, input, select, textarea, label")) return;
    const inside = (rect) =>
      event.clientX >= rect.left && event.clientX <= rect.right && event.clientY >= rect.top && event.clientY <= rect.bottom;
    const uris = placed.filter((t) => [...t.range.getClientRects()].some(inside)).map((t) => t.root.uri);
    if (uris.length || active.length) show(uris);
  });

  // Images, diagrams, fonts and program output move the text
  new ResizeObserver(() => draw()).observe(body);
  wide.addEventListener("change", () => draw());

  // --- Load ---

  async function load() {
    const saved = JSON.parse(sessionStorage.getItem("comments-draft") ?? "null");
    if (saved?.path === location.pathname) {
      draft = { quote: saved.quote, root: saved.root, text: saved.text };
      if (draft.root) active = [draft.root];
    }
    try {
      const [records, hides] = await Promise.all([
        linkedRecords(COLLECTION, subject),
        linkedRecords(HIDE_COLLECTION, subject, owner),
      ]);
      const loaded = records.map((record) => parseComment(record, subject)).filter(Boolean);
      hidden = new Map(hides.map((hide) => [hide.value?.annotation, hide.uri]));
      const dids = new Set(loaded.map((comment) => comment.did));
      if (me) dids.add(me.did);
      profiles = await loadProfiles([...dids]);
      comments = loaded;
      if (me) account({ did: me.did, handle: profiles.get(me.did)?.handle ?? me.handle });
    } catch (error) {
      console.error(error);
      failed = true;
    }
    place();
    if (draft?.range) {
      const { top } = draft.range.getBoundingClientRect();
      if (top < 0 || top > innerHeight - 200) scrollTo({ top: top + scrollY - innerHeight / 3 });
    }
  }
  load();
}

const root = globalThis.document?.querySelector(".comments");
if (root) start(root);
