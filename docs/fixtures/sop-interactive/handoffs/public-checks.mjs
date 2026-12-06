import assert from 'node:assert/strict';
import {setImmediate} from 'node:timers/promises';
import {pathToFileURL} from 'node:url';

const [, , mode, source] = process.argv;
const {default: pLimit, limitFunction} = await import(pathToFileURL(source));

async function counts() {
	const limit = pLimit(1);
	const gate = Promise.withResolvers();
	const first = limit(async () => {
		await gate.promise;
		return 'first';
	});
	const second = limit(() => 'second');
	try {
		assert.deepEqual([limit.activeCount, limit.pendingCount], [1, 1]);
	} finally {
		gate.resolve();
	}

	assert.deepEqual(await Promise.all([first, second]), ['first', 'second']);
	assert.deepEqual([limit.activeCount, limit.pendingCount], [0, 0]);
}

async function feature() {
	const gate = Promise.withResolvers();
	const started = Promise.withResolvers();
	const limited = limitFunction(async (value, suffix) => {
		started.resolve();
		await gate.promise;
		return value + suffix;
	}, {concurrency: 1, rejectOnClear: true});
	const peer = limitFunction(() => null, {concurrency: 1});
	const first = limited('a', 'b');
	const second = limited('c', 'd');
	try {
		await started.promise;
		assert.deepEqual([limited.activeCount, limited.pendingCount], [1, 1]);
		assert.deepEqual([peer.activeCount, peer.pendingCount], [0, 0]);
		assert.throws(() => { limited.activeCount = 4; }, TypeError);
		assert.throws(() => { limited.pendingCount = 4; }, TypeError);
		const cleared = assert.rejects(second, {name: 'AbortError'});
		limited.clearQueue();
		await cleared;
		assert.deepEqual([limited.activeCount, limited.pendingCount], [1, 0]);
	} finally {
		gate.resolve();
	}
	assert.equal(await first, 'ab');
	assert.deepEqual([limited.activeCount, limited.pendingCount], [0, 0]);
}

async function map() {
	const ordered = pLimit(2);
	const first = Promise.withResolvers();
	const secondFinished = Promise.withResolvers();
	const completionOrder = [];
	const results = ordered.map(new Set(['a', 'b']), async (value, index) => {
		if (index === 0) {
			await first.promise;
		}

		completionOrder.push(value);
		if (index === 1) {
			secondFinished.resolve();
		}

		return `${index}:${value}`;
	});
	await secondFinished.promise;
	first.resolve();
	assert.deepEqual(await results, ['0:a', '1:b']);
	assert.deepEqual(completionOrder, ['b', 'a']);
	assert.deepEqual(await ordered.map({0: 'a', 1: 'b', length: 2},
		(value, index) => `${index}:${value}`), ['0:a', '1:b']);

	const exceptional = pLimit(1);
	const iteratorError = new Error('iteration fails');
	const firstMapperGate = Promise.withResolvers();
	const starts = [];
	function *brokenInput() {
		yield 'first';
		yield 'second';
		throw iteratorError;
	}

	const failure = exceptional.map(brokenInput(), async (value, index) => {
		starts.push([value, index]);
		if (index === 0) {
			await firstMapperGate.promise;
		}

		throw new Error(`mapper ${index} fails`);
	});

	try {
		await assert.rejects(failure, error => error === iteratorError);
		assert.deepEqual(starts, [['first', 0]]);
		assert.deepEqual([exceptional.activeCount, exceptional.pendingCount], [1, 1]);
	} finally {
		firstMapperGate.resolve();
	}
	await exceptional(() => {});
	await setImmediate();
	assert.deepEqual(starts, [['first', 0], ['second', 1]]);
	assert.deepEqual([exceptional.activeCount, exceptional.pendingCount], [0, 0]);
}

async function retention() {
	const limit = pLimit(2);
	const gate = Promise.withResolvers();
	const iteratorError = new Error('iterator failed');
	let completedOutcome;
	function *brokenInput() {
		yield 'complete';
		yield 'pending';
		throw iteratorError;
	}

	const result = limit.map(brokenInput(), async value => {
		if (value === 'pending') {
			await gate.promise;
			return;
		}

		const outcome = {payload: new Array(10_000).fill('result')};
		completedOutcome = new WeakRef(outcome);
		return outcome;
	});
	try {
		await assert.rejects(result, error => error === iteratorError);
		for (let cycle = 0; cycle < 20; cycle++) {
			await setImmediate();
			globalThis.gc();
		}

		assert.equal(limit.activeCount, 1);
		assert.equal(completedOutcome.deref(), undefined,
			'completed outcome remained retained while an unrelated mapper was pending');
	} finally {
		gate.resolve();
	}
}

await {counts, feature, map, retention}[mode]();
console.log(`Public ${mode} check passed.`);
