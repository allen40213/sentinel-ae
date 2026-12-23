import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { chmodSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { ask, callTool, commandFor, isOutOfCredits, notePath, noteStatus, readResult, run } from '../scripts/ai-team.mjs';

const config = { models: { claude: { model: 'c' }, codex: { model: 'x', effort: 'high' }, antigravity: { model: 'g' } }, askTimeoutMinutes: 1, runTimeoutMinutes: 1 };
const all = ['claude', 'codex', 'antigravity'];

function repo(t, branch = 'chore/test') {
  const cwd = mkdtempSync(join(tmpdir(), 'ai-team-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  execFileSync('git', ['init', '-q', '-b', branch], { cwd });
  execFileSync('git', ['-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-q', '--allow-empty', '-m', 'start'], { cwd });
  return cwd;
}
const edit = (cwd, from, to) => { const path = notePath(cwd, 'T1'); writeFileSync(path, readFileSync(path, 'utf8').replace(from, to)); };

test('credit errors are told apart from other failures', () => {
  for (const text of ['RESOURCE_EXHAUSTED', 'Individual quota reached.', "You've hit your usage limit.", 'Your credit balance is too low', 'AI: Out of credits', 'insufficient_quota', 'usage_limit_reached', "You've hit your session limit"]) assert.equal(isOutOfCredits(text), true, text);
  for (const text of ['Please sign in', 'model not found', 'network connection lost', 'context limit reached', 'permission denied']) assert.equal(isOutOfCredits(text), false, text);
});

test('an answer that discusses quotas is not mistaken for running out', () => {
  const stdout = JSON.stringify({ status: 'SUCCESS', response: 'Handle RESOURCE_EXHAUSTED here.' });
  assert.equal(readResult('antigravity', { code: 0, stdout, stderr: '' }).state, 'ok');
});

test('each tool reports its own failures, and an empty reply is a failure', () => {
  assert.equal(readResult('codex', { code: 1, stdout: '{"type":"turn.failed","error":{"message":"You\'ve hit your usage limit."}}', stderr: '' }).state, 'out-of-credits');
  assert.equal(readResult('claude', { code: 1, stdout: '{"is_error":true,"result":"You\'ve hit your session limit"}', stderr: '' }).state, 'out-of-credits');
  assert.equal(readResult('antigravity', { code: 1, stdout: '{"status":"ERROR","error":"RESOURCE_EXHAUSTED"}', stderr: '' }).state, 'out-of-credits');
  assert.equal(readResult('codex', { code: 0, stdout: '', stderr: '' }).state, 'failed');
  assert.equal(readResult('codex', { timedOut: true }).state, 'failed');
});

test('questions are read-only and no command skips permission checks', () => {
  for (const tool of all) for (const write of [true, false]) assert.doesNotMatch(commandFor(tool, { write, prompt: 'q', models: config.models }).args.join(' '), /dangerously|bypass|danger-full-access/);
  assert.ok(commandFor('codex', { write: false, prompt: 'q', models: config.models }).args.includes('read-only'));
  assert.doesNotMatch(commandFor('antigravity', { write: false, prompt: 'q', models: config.models }).args.join(' '), /npm/);
  for (const tool of ['claude', 'antigravity']) assert.ok(commandFor(tool, { write: false, prompt: 'q', models: config.models }).args.includes('plan'));
});

test('running out of credits passes the note and unfinished edits to the next tool', async t => {
  const cwd = repo(t), seen = [];
  const call = async (tool, { prompt }) => {
    seen.push(tool);
    if (tool === 'claude') {
      writeFileSync(join(cwd, 'half.txt'), 'half done');
      edit(cwd, 'Nothing yet.', 'Built the first half.');
      return { state: 'out-of-credits', detail: 'limit' };
    }
    assert.match(prompt, /Claude Code ran out of credits/);
    const note = readFileSync(notePath(cwd, 'T1'), 'utf8');
    assert.match(note, /Built the first half\./);
    assert.match(note, /Claude Code ran out of credits[\s\S]*half\.txt/);
    edit(cwd, 'Status: IN PROGRESS', 'Status: DONE');
    return { state: 'ok', answer: 'finished' };
  };
  const result = await run('T1', { cwd, config, brief: 'Build it', tools: all, call });
  assert.deepEqual(seen, ['claude', 'codex']);
  assert.equal(result.state, 'done');
  assert.equal(readFileSync(join(cwd, 'half.txt'), 'utf8'), 'half done');
});

test('other errors stop the relay instead of moving on', async t => {
  const seen = [];
  const result = await run('T1', { cwd: repo(t), config, brief: 'x', tools: all, call: async tool => { seen.push(tool); return { state: 'failed', detail: 'not signed in' }; } });
  assert.deepEqual(seen, ['claude']);
  assert.equal(result.state, 'failed');
});

test('all tools out of credits keeps the note, and a later run resumes with the earlier log', async t => {
  const cwd = repo(t);
  const spent = async () => ({ state: 'out-of-credits', detail: '' });
  assert.equal((await run('T1', { cwd, config, brief: 'Keep this goal', tools: all, call: spent })).state, 'all-out-of-credits');
  const result = await run('T1', { cwd, config, tools: ['claude'], call: async () => ({ state: 'ok', answer: 'paused' }) });
  assert.equal(result.state, 'unfinished');
  const note = readFileSync(notePath(cwd, 'T1'), 'utf8');
  assert.match(note, /Keep this goal/);
  assert.equal(note.match(/ran out of credits/g).length, 3);
  assert.equal(note.match(/## Relay log/g).length, 1);
});

test('main, missing briefs and unsafe task names are refused', async t => {
  await assert.rejects(run('T1', { cwd: repo(t, 'main'), config, brief: 'x', tools: all }), /never works on main/);
  const cwd = repo(t);
  await assert.rejects(run('T1', { cwd, config, tools: all }), /--brief/);
  assert.throws(() => notePath(cwd, '../../x'));
  assert.equal(existsSync(join(cwd, 'handoffs')), false);
  assert.equal(noteStatus('no status'), 'UNKNOWN');
});

test('questions return every answer and report unexpected file changes', async t => {
  const cwd = repo(t);
  const { answers, filesChanged } = await ask('q', { cwd, config, tools: ['codex', 'antigravity'], call: async tool => {
    if (tool === 'codex') writeFileSync(join(cwd, 'surprise.txt'), 'x');
    return tool === 'codex' ? { state: 'ok', answer: 'A' } : { state: 'failed', detail: 'B' };
  } });
  assert.deepEqual(answers.map(a => a.state), ['ok', 'failed']);
  assert.equal(filesChanged, true);
});

test('a real child process gets the prompt but not paid API keys', { skip: process.platform === 'win32' }, async t => {
  const cwd = repo(t), fake = join(cwd, 'codex');
  writeFileSync(fake, `#!${process.execPath}\nlet p='';process.stdin.on('data',d=>p+=d).on('end',()=>{console.log(JSON.stringify({type:'item.completed',item:{type:'agent_message',text:p+':'+(process.env.OPENAI_API_KEY??'no key')}}));console.log(JSON.stringify({type:'turn.completed'}))});\n`);
  chmodSync(fake, 0o755);
  const result = await callTool('codex', { cwd, prompt: 'hello', write: false, models: config.models, minutes: 1, env: { ...process.env, PATH: cwd + delimiter + process.env.PATH, OPENAI_API_KEY: 'synthetic' } });
  assert.deepEqual(result, { state: 'ok', answer: 'hello:no key' });
});
