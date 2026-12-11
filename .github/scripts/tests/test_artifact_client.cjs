const {test} = require("node:test");
const assert = require("node:assert/strict");
const {mkdtempSync, mkdirSync, rmSync, statSync, writeFileSync} = require("node:fs");
const {createRequire} = require("node:module");
const {tmpdir} = require("node:os");
const path = require("node:path");
const {pipeline} = require("node:stream/promises");
const {pathToFileURL} = require("node:url");

const artifactPath = path.join(__dirname, "..", "node_modules", "@actions", "artifact", "lib", "artifact.js");
const artifactRequire = createRequire(artifactPath);
const archiverRequire = createRequire(artifactRequire.resolve("archiver"));

function fixture(t) {
  const root = mkdtempSync(path.join(tmpdir(), "oad-artifact-{fixtures}-"));
  t.after(() => rmSync(root, {recursive: true, force: true}));
  writeFileSync(path.join(root, "keep.txt"), "public fixture");
  writeFileSync(path.join(root, "private.txt"), "excluded fixture");
  return root;
}

test("archiver utilities honor absolute ignores in directories containing braces", t => {
  const root = fixture(t);
  const {file} = archiverRequire("archiver-utils");
  const matches = file.expand({
    cwd: root,
    ignore: path.join(root, "private.txt").replaceAll("\\", "/"),
  }, "*.txt");
  assert.deepEqual(matches, ["keep.txt"]);
});

test("artifact client loads and produces a readable ZIP with patched dependencies", {timeout: 10000}, async t => {
  const root = fixture(t);
  mkdirSync(path.join(root, "nested"));
  const source = path.join(root, "nested", "result.txt");
  writeFileSync(source, "artifact contents");
  await import(pathToFileURL(artifactPath).href);
  const zipPath = path.join(path.dirname(artifactPath), "internal", "upload", "zip.js");
  const {createZipUploadStream} = await import(pathToFileURL(zipPath).href);
  const zip = await createZipUploadStream([{
    sourcePath: source,
    destinationPath: "nested/result.txt",
    stats: statSync(source),
  }]);

  const {Parse} = artifactRequire("unzip-stream");
  const parser = Parse();
  const entries = [];
  parser.on("entry", entry => {
    entries.push((async () => {
      const chunks = [];
      for await (const chunk of entry) chunks.push(chunk);
      return [entry.path, Buffer.concat(chunks).toString("utf8")];
    })());
  });
  await pipeline(zip, parser);
  assert.deepEqual(await Promise.all(entries), [["nested/result.txt", "artifact contents"]]);
});
