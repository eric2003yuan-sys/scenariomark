function parseDelimited(text, header, separator, tableName) {
  const fail = (msg) => {
    throw Error(tableName + ": " + msg);
  };
  const raw = text.replace(/^\uFEFF/, "").split(/\r\n?|\n/);
  const records = [];
  for (let j = 0; j < raw.length; j++) {
    if (!raw[j].length) continue;
    const cells = [];
    let v = "",
      quoted = false,
      ended = false;
    for (let i = 0; i < raw[j].length; i++) {
      const c = raw[j][i];
      if (quoted) {
        if (c !== '"') v += c;
        else if (raw[j][i + 1] === '"') {
          i++;
          v += '"';
        } else {
          quoted = false;
          ended = true;
        }
      } else if (c === separator) {
        cells.push(v);
        v = "";
        ended = false;
      } else if (c === '"' && !v && !ended) {
        quoted = true;
      } else if (c === '"' || ended)
        fail("Malformed quotes on line " + (j + 1));
      else v += c;
    }
    if (quoted) fail("Multiline fields are not supported. Line " + (j + 1));
    cells.push(v);
    if (
      !records.length &&
      (cells.join(",") !== header || cells.length !== header.split(",").length)
    )
      fail("Expected header " + header);
    cells.line = j + 1;
    records.push(cells);
  }
  if (!records.length) fail("Missing header");
  return records.slice(1);
}
