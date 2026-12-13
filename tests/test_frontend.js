const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(
  path.join(__dirname, '..', 'starter', 'static', 'main.js'),
  'utf8'
);

function createTimerContext() {
  const clock = {now: 0};
  const timer = {textContent: ''};
  const intervals = new Map();
  let nextIntervalId = 1;
  const context = {
    Date: class {
      static now() {
        return clock.now;
      }
    },
    document: {
      getElementById(id) {
        if (id === 'timer') return timer;
        throw new Error(`Unexpected element lookup: ${id}`);
      }
    },
    window: {
      addEventListener() {}
    },
    setInterval(callback, delay) {
      const id = nextIntervalId++;
      intervals.set(id, {callback, delay});
      return id;
    },
    clearInterval(id) {
      intervals.delete(id);
    }
  };
  vm.createContext(context);
  vm.runInContext(source, context);
  return {clock, context, intervals, timer};
}

test('timer formats, updates once, resets, and stops cleanly', () => {
  const {clock, context, intervals, timer} = createTimerContext();

  assert.equal(vm.runInContext('formatTime(0)', context), '00:00');
  assert.equal(vm.runInContext('formatTime(125)', context), '02:05');

  vm.runInContext('startTimer()', context);
  assert.equal(intervals.size, 1);
  assert.equal(intervals.values().next().value.delay, 1000);

  clock.now = 65000;
  intervals.values().next().value.callback();
  assert.equal(timer.textContent, '01:05');

  vm.runInContext('startTimer()', context);
  assert.equal(intervals.size, 1);
  assert.equal(timer.textContent, '00:00');

  clock.now += 2000;
  intervals.values().next().value.callback();
  assert.equal(timer.textContent, '00:02');

  vm.runInContext('stopTimer()', context);
  assert.equal(intervals.size, 0);
  clock.now += 5000;
  vm.runInContext('updateTimer()', context);
  assert.equal(timer.textContent, '00:02');
});

test('frontend difficulty values match the Flask clue counts', () => {
  const {context} = createTimerContext();
  const difficultyCounts = JSON.parse(
    vm.runInContext('JSON.stringify(DIFFICULTY_CLUES)', context)
  );

  assert.deepEqual(difficultyCounts, {easy: 45, medium: 35, hard: 27});
});
