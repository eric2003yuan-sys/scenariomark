// A review is an annotation on one frozen report. It never changes a score.
function makeNotes(root, report, available, custom = {}) {
  const words = {
    open: "Unreviewed",
    confirmed: "Confirmed issue",
    justified: "Justified deviation",
    insufficient: "Insufficient evidence",
    dismissed: "False alarm",
    note: "Evidence or next step",
    flag: "Reason",
    decision: "Decision",
    save: "Export decisions",
    load: "Import decisions",
    total: "Saved in this tab",
    help: "Export before closing. Notes stay in this tab until you download them. Only import notes for this exact report.",
    invalid:
      "Import failed. Check the report, fields or conflicting notes. Existing notes are unchanged.",
    imported: "Decisions imported.",
    saved: "Download requested. Keep this file private.",
    ...custom,
  };
  const states = [
    "open",
    "confirmed",
    "justified",
    "insufficient",
    "dismissed",
  ];
  const records = new Map();
  const key = (id, reason) => JSON.stringify([id, reason]);
  const schema = "scenariomark.decisions.v1";
  function node(tag, text, id) {
    const x = document.createElement(tag);
    if (text) x.textContent = text;
    if (id) x.id = id;
    return x;
  }
  const row = node("div", "", "annotation"),
    form = node("div", "", "annotationFields"),
    flag = node("select", "", "noteReason"),
    decision = node("select", "", "decision"),
    note = node("input", "", "note"),
    count = node("small", "", "noteCount"),
    log = node("p", "", "noteMessage"),
    save = node("button", words.save, "saveNotes"),
    load = node("button", words.load, "loadNotes"),
    file = node("input", "", "notesFile");
  flag.setAttribute("aria-label", words.flag);
  decision.setAttribute("aria-label", words.decision);
  note.setAttribute("aria-label", words.note);
  note.placeholder = words.note;
  note.maxLength = 500;
  note.type = "text";
  note.autocomplete = "off";
  file.type = "file";
  file.accept = ".json,application/json";
  file.hidden = true;
  for (const value of states) decision.add(new Option(words[value], value));
  log.setAttribute("role", "status");
  form.append(flag, decision, note);
  row.append(save, load, file, count);
  root.append(form, row, node("small", words.help), log);
  let selected = null;
  function stats() {
    count.textContent = words.total + " · " + records.size;
    save.disabled = records.size === 0;
  }
  function read() {
    const r = records.get(key(selected, flag.value));
    decision.value = r?.decision || "open";
    note.value = r?.note || "";
    stats();
  }
  function edit() {
    if (!selected || !flag.value) return;
    const k = key(selected, flag.value);
    if (decision.value === "open" && !note.value) records.delete(k);
    else
      records.set(k, {
        id: selected,
        reason: flag.value,
        decision: decision.value,
        note: note.value,
      });
    log.textContent = "";
    stats();
  }
  decision.onchange = edit;
  note.oninput = edit;
  flag.onchange = read;
  save.onclick = () => {
    const blob = new Blob(
      [
        JSON.stringify(
          { schema, report, entries: [...records.values()] },
          null,
          2,
        ) + "\n",
      ],
      { type: "application/json" },
    );
    const url = URL.createObjectURL(blob),
      a = node("a");
    a.href = url;
    a.download = "review-decisions-" + report.slice(0, 10) + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    log.textContent = words.saved;
  };
  load.onclick = () => file.click();
  file.onchange = async () => {
    const f = file.files[0];
    if (!f) return;
    file.value = "";
    try {
      const data = JSON.parse(await f.text());
      if (
        data?.schema !== schema ||
        data.report !== report ||
        !Array.isArray(data.entries)
      )
        throw Error();
      const additions = new Map();
      for (const r of data.entries) {
        if (
          !r ||
          !available.get(r.id)?.includes(r.reason) ||
          !states.includes(r.decision) ||
          typeof r.note !== "string" ||
          r.note.length > 500 ||
          /[\r\n]/.test(r.note)
        )
          throw Error();
        const k = key(r.id, r.reason),
          old = records.get(k);
        if (
          additions.has(k) ||
          (old && (old.decision !== r.decision || old.note !== r.note))
        )
          throw Error();
        additions.set(k, {
          id: r.id,
          reason: r.reason,
          decision: r.decision,
          note: r.note,
        });
      }
      for (const [k, r] of additions) records.set(k, r);
      read();
      log.textContent = words.imported;
    } catch {
      log.textContent = words.invalid;
    }
  };
  return function select(id, reasons, preferred = "") {
    selected = id;
    form.hidden = !id || !reasons.length;
    flag.replaceChildren();
    for (const code of reasons)
      flag.add(new Option(code.replaceAll("_", " "), code));
    if (reasons.includes(preferred)) flag.value = preferred;
    read();
  };
}
