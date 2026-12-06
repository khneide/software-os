import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const {limitFunction} = await import(pathToFileURL(process.argv[2]));

for (const rejectOnClear of [false, true]) {
	const running = Promise.withResolvers();
	const started = Promise.withResolvers();
	const rejection = new Error('application failure');
	const first = limitFunction(async (a, b) => {
		if (a === 'hold') {
			started.resolve();
			await running.promise;
			return [a, b];
		}

		if (a === 'reject') {
			throw rejection;
		}

		assert.fail('A cleared callback executed');
	}, {concurrency: 1, rejectOnClear});
	const second = limitFunction(() => 'second', {concurrency: 1});
	const counts = callback => [callback.activeCount, callback.pendingCount];
	assert.deepEqual(counts(first), [0, 0]);
	assert.throws(() => {first.activeCount = 9;}, TypeError);
	assert.throws(() => {first.pendingCount = 9;}, TypeError);
	const runningResult = first('hold', 2);
	await started.promise;
	let discardedSettled = false;
	const discarded = first('discarded');
	const discardedResult = discarded.then(
		() => {discardedSettled = true;},
		error => {
			discardedSettled = true;
			return error;
		},
	);
	assert.deepEqual(counts(first), [1, 1]);
	assert.deepEqual(counts(second), [0, 0]);
	assert.equal(await second(), 'second');
	first.clearQueue();
	assert.deepEqual(counts(first), [1, 0]);
	if (rejectOnClear) {
		assert.equal((await discardedResult).name, 'AbortError');
	}

	running.resolve();
	assert.deepEqual(await runningResult, ['hold', 2]);
	await assert.rejects(first('reject'), error => error === rejection);
	assert.deepEqual(counts(first), [0, 0]);
	assert.equal(discardedSettled, rejectOnClear);
	console.log(`live, read-only and per-limiter counts, args, results and rejections (rejectOnClear=${rejectOnClear})`);
}
