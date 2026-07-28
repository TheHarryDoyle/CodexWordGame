(function attachRosettaSessionController(root) {
  "use strict";

  function createRosettaSessionController(options = {}) {
    const setIntervalFn = options.setIntervalFn || root.setInterval.bind(root);
    const clearIntervalFn = options.clearIntervalFn || root.clearInterval.bind(root);
    const canFinish = options.canFinish || (() => true);
    const onClosed = options.onClosed || (async () => {});
    const onError = options.onError || (() => {});
    const pollMilliseconds = Math.max(250, Number(options.pollMilliseconds || 1000));
    let studyTab = null;
    let sessionContext = null;
    let intervalId = null;
    let completionPending = false;

    function clearIntervalOnly() {
      if (intervalId !== null) clearIntervalFn(intervalId);
      intervalId = null;
    }

    function stop() {
      clearIntervalOnly();
      studyTab = null;
      sessionContext = null;
    }

    async function check() {
      if (!studyTab || completionPending || !canFinish()) return false;
      let closed = false;
      try {
        closed = studyTab.closed === true;
      } catch (_error) {
        return false;
      }
      if (!closed) return false;

      const context = sessionContext;
      clearIntervalOnly();
      studyTab = null;
      sessionContext = null;
      completionPending = true;
      try {
        await onClosed(context);
        return true;
      } catch (error) {
        onError(error);
        return false;
      } finally {
        completionPending = false;
      }
    }

    function watch(tab, context = {}) {
      stop();
      if (!tab) return false;
      studyTab = tab;
      sessionContext = context;
      intervalId = setIntervalFn(() => {
        void check();
      }, pollMilliseconds);
      return true;
    }

    return {
      watch,
      check,
      stop,
      isWatching: () => Boolean(studyTab),
    };
  }

  root.createRosettaSessionController = createRosettaSessionController;
  if (typeof module === "object" && module.exports) {
    module.exports = { createRosettaSessionController };
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
