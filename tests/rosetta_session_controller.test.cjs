const test = require("node:test");
const assert = require("node:assert/strict");
const {
  createRosettaSessionController,
} = require("../web/rosetta_session_controller.js");

function fakeIntervals() {
  const callbacks = new Map();
  let nextId = 1;
  return {
    callbacks,
    setIntervalFn(callback) {
      const id = nextId;
      nextId += 1;
      callbacks.set(id, callback);
      return id;
    },
    clearIntervalFn(id) {
      callbacks.delete(id);
    },
  };
}

test("a closed Rosetta tab completes its session exactly once", async () => {
  const timers = fakeIntervals();
  const tab = { closed: false };
  const completed = [];
  const controller = createRosettaSessionController({
    ...timers,
    onClosed: async (context) => {
      completed.push(context.sessionId);
      await Promise.resolve();
    },
  });

  assert.equal(controller.watch(tab, { sessionId: "session-1" }), true);
  tab.closed = true;
  await Promise.all([controller.check(), controller.check()]);
  await controller.check();

  assert.deepEqual(completed, ["session-1"]);
  assert.equal(controller.isWatching(), false);
  assert.equal(timers.callbacks.size, 0);
});

test("a tab closed before the watcher starts is completed on the first check", async () => {
  const timers = fakeIntervals();
  const completed = [];
  const controller = createRosettaSessionController({
    ...timers,
    onClosed: async (context) => completed.push(context.sessionId),
  });

  controller.watch({ closed: true }, { sessionId: "session-2" });
  assert.equal(await controller.check(), true);
  assert.deepEqual(completed, ["session-2"]);
});

test("background or mobile uncertainty keeps the manual finish fallback", async () => {
  const timers = fakeIntervals();
  let visible = false;
  let completionCount = 0;
  const tab = { closed: true };
  const controller = createRosettaSessionController({
    ...timers,
    canFinish: () => visible,
    onClosed: async () => {
      completionCount += 1;
    },
  });

  controller.watch(tab, { sessionId: "session-3" });
  assert.equal(await controller.check(), false);
  assert.equal(controller.isWatching(), true);
  visible = true;
  assert.equal(await controller.check(), true);
  assert.equal(completionCount, 1);
});

test("a completion error stops auto-retries and reports the manual fallback", async () => {
  const timers = fakeIntervals();
  const errors = [];
  const controller = createRosettaSessionController({
    ...timers,
    onClosed: async () => {
      throw new Error("Hub unavailable");
    },
    onError: (error) => errors.push(error.message),
  });

  controller.watch({ closed: true }, { sessionId: "session-4" });
  assert.equal(await controller.check(), false);
  assert.deepEqual(errors, ["Hub unavailable"]);
  assert.equal(controller.isWatching(), false);
  assert.equal(timers.callbacks.size, 0);
});

test("a blocked popup does not start a watcher", () => {
  const timers = fakeIntervals();
  const controller = createRosettaSessionController({ ...timers });
  assert.equal(controller.watch(null, { sessionId: "session-5" }), false);
  assert.equal(controller.isWatching(), false);
  assert.equal(timers.callbacks.size, 0);
});
