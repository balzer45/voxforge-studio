#!/usr/bin/env node
// Optional $0 replacement for Tony Squawk's paid ElevenLabs tools/voices.mjs.
// Runs against a local VoxForge Studio server (http://127.0.0.1:7860) and writes
// data/voice/<clipId>.mp3 + data/voice/list.json directly without any API key or credits.
//
// Usage (from anywhere):
//   node record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --plan
//   node record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --sample
//   node record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --only=nana,al,greg --engine=realtime
//   node record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --only=narrator --engine=studio_hq --redo

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const args = process.argv.slice(2);
const opt = (k) => args.includes(`--${k}`);
const val = (k, def = '') => {
  const hit = args.find((a) => a.startsWith(`--${k}=`));
  return hit ? hit.slice(k.length + 3) : def;
};

const gameDir = path.resolve(val('game-dir', process.cwd()));
const baseUrl = val('url', 'http://127.0.0.1:7860').replace(/\/+$/, '');
const engine = val('engine', 'realtime');
const only = val('only', '') ? val('only', '').split(',').map((s) => s.trim()).filter(Boolean) : null;
const redo = opt('redo');
const sampleOnly = opt('sample');
const planOnly = opt('plan');

async function main() {
  const voiceLinesPath = path.join(gameDir, 'test', 'voice-lines.js');
  if (!fs.existsSync(voiceLinesPath)) {
    throw new Error(`Could not find test/voice-lines.js in ${gameDir}. Pass --game-dir="/path/to/tony-squawk-main"`);
  }

  const { voiceLines } = await import(pathToFileURL(voiceLinesPath).href);
  const outDir = path.join(gameDir, 'data', 'voice');
  fs.mkdirSync(outDir, { recursive: true });

  const fileFor = (l) => path.join(outDir, `${l.id}.mp3`);
  const have = (l) => fs.existsSync(fileFor(l)) && fs.statSync(fileFor(l)).size > 400;

  let todo = voiceLines().filter((l) => (!only || only.includes(l.voice)) && (redo || !have(l)));
  if (sampleOnly) {
    const seen = new Map();
    for (const l of todo) {
      const b = seen.get(l.voice);
      const score = (x) => Math.abs(x.text.length - 60);
      if (!b || score(l) < score(b)) seen.set(l.voice, l);
    }
    todo = [...seen.values()];
  }

  const speakers = [...new Set(todo.map((l) => l.voice))];
  console.log(`Tony Squawk Free Recorder (VoxForge @ ${baseUrl}, engine=${engine})`);
  console.log(`${todo.length} lines to record across ${speakers.length} voices. Cost: $0.00`);
  if (planOnly || !todo.length) return;

  // Verify VoxForge is reachable
  const h = await fetch(`${baseUrl}/api/health`);
  if (!h.ok) throw new Error(`VoxForge server not ready at ${baseUrl}. Run ./start.sh first.`);

  let done = 0;
  let failed = 0;
  for (const l of todo) {
    try {
      const r = await fetch(`${baseUrl}/api/game/speak`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          speaker: l.voice,
          text: l.text,
          engine,
          output_format: 'mp3',
          use_cache: true,
        }),
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const buf = Buffer.from(await r.arrayBuffer());
      fs.writeFileSync(`${fileFor(l)}.part`, buf);
      fs.renameSync(`${fileFor(l)}.part`, fileFor(l));
      done++;
      if (done % 5 === 0 || done === todo.length) {
        process.stdout.write(`\r  Recorded ${done}/${todo.length} (failed: ${failed})`);
      }
    } catch (err) {
      failed++;
      console.error(`\n  Failed [${l.voice}] ${l.id}: ${err.message}`);
    }
  }

  const ids = voiceLines().filter(have).map((l) => l.id).sort();
  fs.writeFileSync(path.join(outDir, 'list.json'), `${JSON.stringify(ids)}\n`);
  console.log(`\nDone! ${done} newly recorded, ${ids.length} total recordings listed in data/voice/list.json.`);
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
