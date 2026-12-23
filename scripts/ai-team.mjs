// Lets one coding tool question the others, and passes a task on when credits run out.
// Usage and limits: docs/AI-TEAM.md
import { spawn, execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const NAMES = { claude: 'Claude Code', codex: 'Codex', antigravity: 'Antigravity' };

// Only ever tested against the error output of a run that failed, never against an answer.
const OUT_OF_CREDITS = /RESOURCE_EXHAUSTED|out of (extra |AI )?(credits|usage)|quota (has been |was )?(reached|exceeded|exhausted)|(exceeded|exhausted|reached)[^.\n]{0,40}\b(quota|usage limit)|insufficient_quota|usage[_ ]limit[_ ]reached|(hit|reached) your [^.\n]{0,40}limit|credit balance is too low/i;

export const isOutOfCredits = text => OUT_OF_CREDITS.test(text);

// Paid API keys in the shell must not replace the signed-in subscriptions.
const API_KEYS = ['ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CODEX_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY'];

// Antigravity cannot ask for permission when run this way, and one refused command ends its turn.
// Questions get this short list. Tasks use its auto mode, which reviews each command, inside its sandbox.
const READ_COMMANDS = ['git status', 'git diff', 'git log', 'git show', 'git grep', 'git ls-tree', 'ls', 'cat', 'head', 'tail', 'grep', 'rg', 'wc', 'sed -n'];
const READ_RULE = `\n\nPrefer your own file reading and search tools. The only terminal commands allowed are: ${READ_COMMANDS.join(', ')}. Run one at a time, without pipes, redirects, && or cd. Any other command ends your turn without an answer.`;

export function commandFor(tool, { write, prompt, models }) {
  const { model, effort } = models[tool];
  if (tool === 'claude') return {
    file: 'claude', input: prompt,
    args: ['-p', '--output-format', 'json', '--model', model, ...(effort ? ['--effort', effort] : []),
      '--permission-mode', write ? 'acceptEdits' : 'plan',
      ...(write ? ['--allowedTools', 'Bash(npm test:*)', 'Bash(npm run build:*)', 'Bash(git status:*)', 'Bash(git diff:*)', 'Bash(git log:*)'] : [])],
  };
  if (tool === 'codex') return {
    file: 'codex', input: prompt,
    args: ['exec', '--json', '-m', model, ...(effort ? ['-c', `model_reasoning_effort="${effort}"`] : []),
      '-s', write ? 'workspace-write' : 'read-only', '-'],
  };
  if (tool === 'antigravity') return {
    file: 'agy', input: '',
    args: ['--output-format', 'json', '--model', model, '--sandbox', '--mode', write ? 'auto' : 'plan',
      ...(write ? [] : ['--settings', JSON.stringify({ permissions: { allow: READ_COMMANDS.map(command => `command(${command})`) } })]),
      '-p', write ? prompt : prompt + READ_RULE],
  };
  throw new Error(`Unknown tool: ${tool}`);
}

const jsonLines = text => text.split('\n').flatMap(line => { try { return [JSON.parse(line)]; } catch { return []; } });

export function readResult(tool, { code, stdout, stderr, timedOut, spawnError }) {
  if (spawnError) return { state: 'failed', detail: spawnError };
  if (timedOut) return { state: 'failed', detail: 'Timed out.' };
  let answer = '', error = '', completed = false;
  if (tool === 'codex') {
    for (const event of jsonLines(stdout)) {
      if (event.type === 'item.completed' && event.item?.type === 'agent_message') answer = event.item.text;
      if (event.type === 'turn.completed') completed = true;
      if (event.type === 'error') error += `${event.message}\n`;
      if (event.type === 'turn.failed') error += `${event.error?.message}\n`;
    }
  } else {
    let result;
    try { result = JSON.parse(stdout); } catch { result = jsonLines(stdout).at(-1); }
    if (tool === 'claude') {
      completed = Boolean(result) && result.is_error === false;
      answer = result?.result ?? '';
    } else {
      completed = result?.status === 'SUCCESS';
      answer = result?.response ?? '';
    }
    if (!completed) error = result ? JSON.stringify(result) : stdout;
  }
  if (code === 0 && completed && answer.trim()) return { state: 'ok', answer: answer.trim() };
  const detail = `${error}\n${stderr}`.trim().slice(-2000) || `Exited with code ${code} and no answer.`;
  return { state: isOutOfCredits(detail) ? 'out-of-credits' : 'failed', detail };
}

export function callTool(tool, { cwd, minutes, env = process.env, ...options }) {
  const { file, args, input } = commandFor(tool, options);
  const childEnv = { ...env };
  for (const key of API_KEYS) delete childEnv[key];
  return new Promise(resolve => {
    const child = spawn(file, args, { cwd, env: childEnv });
    let stdout = '', stderr = '', timedOut = false;
    const timer = setTimeout(() => { timedOut = true; child.kill('SIGTERM'); }, minutes * 60_000);
    child.stdout.on('data', data => { stdout += data; });
    child.stderr.on('data', data => { stderr += data; });
    child.stdin.on('error', () => {});
    child.on('error', error => { clearTimeout(timer); resolve(readResult(tool, { spawnError: error.message })); });
    child.on('close', code => { clearTimeout(timer); resolve(readResult(tool, { code, stdout, stderr, timedOut })); });
    child.stdin.end(input);
  });
}

const MISSION = 'Sentinel AE is an accessibility tool that meets the end user where they are: their device, their access needs, their way of working. Computer use is the main feature: seeing the screen, acting on it, checking the result and stopping safely. Voice and everything else support it. Judge every choice by whether it helps a disabled person understand, act or stay in control.';

const git = (cwd, ...args) => execFileSync('git', args, { cwd, encoding: 'utf8' }).trim();

export async function ask(question, { cwd, config, tools, call = callTool }) {
  const prompt = `You are advising the lead developer of Sentinel AE. ${MISSION}
Read AGENTS.md first, then whatever code you need. Do not change any files.
Answer the question below on its merits. Give your recommendation, the evidence for it (file and line), the main risk, and how confident you are. Say what you could not check.

Question: ${question}`;
  const before = git(cwd, 'status', '--porcelain');
  const answers = await Promise.all(tools.map(async tool => ({
    tool, ...await call(tool, { cwd, prompt, write: false, models: config.models, minutes: config.askTimeoutMinutes }),
  })));
  return { answers, filesChanged: git(cwd, 'status', '--porcelain') !== before };
}

const AUTO = '<!-- Written by scripts/ai-team.mjs. Do not edit below this line. -->';

export const notePath = (cwd, task) => {
  if (!/^[A-Za-z0-9][A-Za-z0-9-]{0,40}$/.test(task)) throw new Error('Task IDs may use only letters, numbers and dashes, for example T1.');
  return join(cwd, 'handoffs', `${task}.md`);
};

export const newNote = (task, brief) => `# Handoff: ${task}

Status: IN PROGRESS

## Goal

${brief}

## Done so far

Nothing yet.

## Still to do

Everything in the goal.

## Decisions and why

None yet.

## Tests run and results

None yet.

## Watch out for

Nothing yet.

${AUTO}

## Relay log
`;

export const noteStatus = text => /^Status:\s*(DONE|BLOCKED|IN PROGRESS)\s*$/m.exec(text.split(AUTO)[0])?.[1] ?? 'UNKNOWN';

// The log is kept by this script, so it stays right even when a tool is cut off mid-task.
function record(path, log, entry, cwd) {
  const changed = git(cwd, 'status', '--short') || 'none';
  log.push(`### ${new Date().toISOString()}: ${entry}\n\nBranch: ${git(cwd, 'branch', '--show-current')}, at ${git(cwd, 'rev-parse', '--short', 'HEAD')}\n\nUncommitted files:\n\n\`\`\`\n${changed}\n\`\`\``);
  const own = readFileSync(path, 'utf8').split(AUTO)[0].trimEnd();
  writeFileSync(path, `${own}\n\n${AUTO}\n\n## Relay log\n\n${log.join('\n\n')}\n`);
}

const workPrompt = (tool, task, previous) => `You are ${NAMES[tool]}, working on Sentinel AE task ${task}. ${MISSION}
${previous ? `${NAMES[previous]} ran out of credits partway through, and you are taking over. Its unfinished edits are in the working tree. Run git status and git diff, check them against the note, and continue. Do not start again or throw its work away.\n` : ''}
1. Read AGENTS.md, then handoffs/${task}.md. The note holds the goal, what is done and what is left.
2. Do the remaining work.
3. After EVERY step, before starting the next, update "Done so far", "Still to do", "Decisions and why", "Tests run and results" and "Watch out for" in handoffs/${task}.md. You may be cut off without warning, and the next tool will know only what is written there. Leave everything from the "Written by scripts/ai-team.mjs" line down alone.
4. Run npm test and npm run build before finishing. Record the real results, including failures and anything you did not test.
5. Change the Status line to DONE only when the goal is met and the tests pass. Use BLOCKED, with the reason, if you need Allen.

Do not commit, push, merge, switch branches or change anything outside this folder. Use synthetic data only.`;

export async function run(task, { cwd, config, brief, tools, call = callTool, say = () => {} }) {
  const path = notePath(cwd, task);
  const branch = git(cwd, 'branch', '--show-current');
  if (!branch || branch === 'main') throw new Error('Switch to a task branch first. This never works on main.');
  if (!existsSync(path)) {
    if (!brief) throw new Error(`There is no handoffs/${task}.md yet. Add --brief "what to build".`);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, newNote(task, brief));
  }
  const log = [(readFileSync(path, 'utf8').split('## Relay log\n')[1] ?? '').trim()].filter(Boolean);
  let previous;
  for (const tool of tools) {
    say(`${NAMES[tool]} is working on ${task}.`);
    record(path, log, `${NAMES[tool]} started`, cwd);
    const result = await call(tool, { cwd, prompt: workPrompt(tool, task, previous), write: true, models: config.models, minutes: config.runTimeoutMinutes });
    if (result.state === 'out-of-credits') {
      record(path, log, `${NAMES[tool]} ran out of credits`, cwd);
      say(`${NAMES[tool]} ran out of credits. The handoff note is saved.`);
      previous = tool;
      continue;
    }
    if (result.state === 'failed') {
      // Another tool would hide a real fault, so stop and show it.
      record(path, log, `${NAMES[tool]} stopped on an error that was not about credits`, cwd);
      return { state: 'failed', tool, detail: result.detail };
    }
    const status = noteStatus(readFileSync(path, 'utf8'));
    record(path, log, `${NAMES[tool]} finished its turn with status ${status}`, cwd);
    return { state: status === 'DONE' ? 'done' : 'unfinished', tool, status, answer: result.answer };
  }
  return { state: 'all-out-of-credits' };
}

const HELP = `Ask the other tools (they read, but do not edit):
  npm run team -- ask "Which approach should T1 use?" [--with codex,antigravity]

Work on a task, passing it on when credits run out:
  npm run team -- run T1 --brief "What to build" [--from codex]

Continue a task from its handoff note:
  npm run team -- run T1 [--from claude]`;

async function main(argv) {
  const cwd = join(dirname(fileURLToPath(import.meta.url)), '..');
  const config = JSON.parse(readFileSync(join(cwd, 'ai-team.config.json'), 'utf8'));
  const flags = {}, words = [];
  for (let i = 0; i < argv.length; i++) argv[i].startsWith('--') ? flags[argv[i].slice(2)] = argv[++i] : words.push(argv[i]);
  const known = list => { for (const tool of list) if (!NAMES[tool]) throw new Error(`Unknown tool "${tool}". Use claude, codex or antigravity.`); return list; };
  const [command, subject] = words;
  if (command === 'ask' && subject) {
    const tools = known((flags.with ?? 'codex,antigravity').split(','));
    console.log(`Asking ${tools.map(tool => NAMES[tool]).join(' and ')}. This can take several minutes.`);
    const { answers, filesChanged } = await ask(subject, { cwd, config, tools });
    const text = answers.map(a => `## ${NAMES[a.tool]} (${config.models[a.tool].model}): ${a.state}\n\n${a.answer ?? a.detail}`).join('\n\n');
    const folder = join(cwd, 'work', 'ai-team');
    mkdirSync(folder, { recursive: true });
    const file = join(folder, `ask-${new Date().toISOString().replace(/[:.]/g, '-')}.md`);
    writeFileSync(file, `# ${subject}\n\n${text}\n`);
    console.log(`\n${text}\n\nSaved to ${file}`);
    if (filesChanged) console.log('Warning: files changed while the tools were answering. Check git status.');
    if (answers.every(a => a.state !== 'ok')) process.exitCode = 1;
  } else if (command === 'run' && subject) {
    const from = known([flags.from ?? config.order[0]])[0];
    const start = config.order.indexOf(from);
    const tools = [...config.order.slice(start), ...config.order.slice(0, start)];
    const result = await run(subject, { cwd, config, brief: flags.brief, tools, say: console.log });
    if (result.state === 'done') console.log(`\n${NAMES[result.tool]} reports ${subject} is done. Review the changes before committing.\n\n${result.answer}`);
    else if (result.state === 'unfinished') console.log(`\n${NAMES[result.tool]} stopped with status ${result.status}. See handoffs/${subject}.md.\n\n${result.answer}`);
    else if (result.state === 'failed') console.log(`\n${NAMES[result.tool]} hit an error that was not about credits, so the task was not passed on:\n${result.detail}`);
    else console.log(`\nAll three tools are out of credits. Progress is in handoffs/${subject}.md. Run the same command when one has credit again.`);
    if (result.state !== 'done') process.exitCode = 1;
  } else console.log(HELP);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main(process.argv.slice(2)).catch(error => { console.error(error.message); process.exitCode = 1; });
