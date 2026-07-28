"use strict";

const ALARM_NAME = "sample-rosetta-focus";
const ALARM_PERIOD_MINUTES = 0.5;
const MAX_INCREMENT_MILLISECONDS = 45_000;
const TARGET_HOSTNAME = "totale.rosettastone.com";
const HUB_ENDPOINT = "http://127.0.0.1:8000/api/daily/rosetta-focus";
const STORAGE_KEY = "rosettaFocusState";

let sampleQueue = Promise.resolve();

function emptyState() {
  return {
    focusedSecondsByDate: {},
    remainderMillisecondsByDate: {},
    lastSampleAtMilliseconds: null,
    lastSampleWasFocused: false,
  };
}

function normalizeIntegerRecord(value) {
  const normalized = {};
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return normalized;
  }

  for (const [key, rawNumber] of Object.entries(value)) {
    if (typeof rawNumber === "number" && Number.isFinite(rawNumber)) {
      normalized[key] = Math.max(0, Math.floor(rawNumber));
    }
  }
  return normalized;
}

function normalizeState(value) {
  const state = emptyState();
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return state;
  }

  state.focusedSecondsByDate = normalizeIntegerRecord(
    value.focusedSecondsByDate,
  );
  state.remainderMillisecondsByDate = normalizeIntegerRecord(
    value.remainderMillisecondsByDate,
  );
  if (
    typeof value.lastSampleAtMilliseconds === "number" &&
    Number.isFinite(value.lastSampleAtMilliseconds)
  ) {
    state.lastSampleAtMilliseconds = value.lastSampleAtMilliseconds;
  }
  state.lastSampleWasFocused = value.lastSampleWasFocused === true;
  return state;
}

function localDateKey(timestampMilliseconds) {
  const date = new Date(timestampMilliseconds);
  const year = String(date.getFullYear()).padStart(4, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function nextLocalMidnight(timestampMilliseconds) {
  const date = new Date(timestampMilliseconds);
  return new Date(
    date.getFullYear(),
    date.getMonth(),
    date.getDate() + 1,
  ).getTime();
}

function offsetLocalDateKey(timestampMilliseconds, dayOffset) {
  const date = new Date(timestampMilliseconds);
  date.setDate(date.getDate() + dayOffset);
  return localDateKey(date.getTime());
}

function ensureDate(state, dateKey) {
  if (!Object.hasOwn(state.focusedSecondsByDate, dateKey)) {
    state.focusedSecondsByDate[dateKey] = 0;
  }
  if (!Object.hasOwn(state.remainderMillisecondsByDate, dateKey)) {
    state.remainderMillisecondsByDate[dateKey] = 0;
  }
}

function addFocusedInterval(state, previousSampleAt, sampledAt) {
  const elapsedMilliseconds = sampledAt - previousSampleAt;
  if (
    elapsedMilliseconds <= 0 ||
    elapsedMilliseconds > MAX_INCREMENT_MILLISECONDS
  ) {
    return;
  }

  let cursor = previousSampleAt;

  while (cursor < sampledAt) {
    const dateKey = localDateKey(cursor);
    ensureDate(state, dateKey);

    const midnight = nextLocalMidnight(cursor);
    const segmentEnd = Math.min(sampledAt, Math.max(cursor + 1, midnight));
    const segmentMilliseconds = segmentEnd - cursor;
    const accumulatedMilliseconds =
      state.remainderMillisecondsByDate[dateKey] + segmentMilliseconds;
    const wholeSeconds = Math.floor(accumulatedMilliseconds / 1000);

    state.focusedSecondsByDate[dateKey] += wholeSeconds;
    state.remainderMillisecondsByDate[dateKey] =
      accumulatedMilliseconds - wholeSeconds * 1000;
    cursor = segmentEnd;
  }
}

async function isRosettaFocused() {
  const focusedWindow = await chrome.windows.getLastFocused();
  if (
    !focusedWindow ||
    focusedWindow.focused !== true ||
    !Number.isInteger(focusedWindow.id) ||
    focusedWindow.id < 0
  ) {
    return false;
  }

  const [activeTab] = await chrome.tabs.query({
    active: true,
    windowId: focusedWindow.id,
  });
  if (!activeTab || typeof activeTab.url !== "string") {
    return false;
  }

  try {
    return new URL(activeTab.url).hostname === TARGET_HOSTNAME;
  } catch {
    return false;
  }
}

async function postFocusedTotal(localDate, focusedSeconds) {
  const response = await fetch(HUB_ENDPOINT, {
    method: "POST",
    headers: {
      "Content-Type": "text/plain;charset=UTF-8",
    },
    body: JSON.stringify({
      local_date: localDate,
      focused_seconds: focusedSeconds,
    }),
    cache: "no-store",
    credentials: "omit",
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    // A malformed local response should retry just like an unavailable Hub.
  }
  if (!response.ok || payload?.ok !== true) {
    const reason = payload?.message || `HTTP ${response.status}`;
    throw new Error(`Codex Study Hub rejected the focus update: ${reason}`);
  }
}

async function postRecentTotals(state, sampledAt) {
  const currentDate = localDateKey(sampledAt);
  const previousDate = offsetLocalDateKey(sampledAt, -1);
  const dates = [currentDate, previousDate].filter((dateKey) =>
    Object.hasOwn(state.focusedSecondsByDate, dateKey),
  );
  const results = await Promise.allSettled(
    dates.map((dateKey) =>
      postFocusedTotal(dateKey, state.focusedSecondsByDate[dateKey]),
    ),
  );
  if (results.some((result) => result.status === "rejected")) {
    throw new Error("One or more recent focus totals did not sync.");
  }
}

async function sampleAndSync() {
  const currentlyFocused = await isRosettaFocused();
  const sampledAt = Date.now();
  const stored = await chrome.storage.local.get(STORAGE_KEY);
  const state = normalizeState(stored[STORAGE_KEY]);

  if (
    state.lastSampleWasFocused &&
    state.lastSampleAtMilliseconds !== null
  ) {
    addFocusedInterval(
      state,
      state.lastSampleAtMilliseconds,
      sampledAt,
    );
  }

  const currentDate = localDateKey(sampledAt);
  ensureDate(state, currentDate);
  state.lastSampleAtMilliseconds = sampledAt;
  state.lastSampleWasFocused = currentlyFocused;

  // Save the monotonic counters before attempting the optional local POST.
  await chrome.storage.local.set({ [STORAGE_KEY]: state });

  try {
    await postRecentTotals(state, sampledAt);
  } catch (error) {
    // The next sample reposts today and yesterday, so midnight retries are safe.
    console.warn("Rosetta Focus could not reach Codex Study Hub.", error);
  }
}

function queueSample() {
  sampleQueue = sampleQueue
    .then(sampleAndSync)
    .catch((error) => {
      console.warn("Rosetta Focus sample failed.", error);
    });
  return sampleQueue;
}

async function resetSamplingBoundaryAndQueue() {
  const stored = await chrome.storage.local.get(STORAGE_KEY);
  const state = normalizeState(stored[STORAGE_KEY]);
  state.lastSampleAtMilliseconds = null;
  state.lastSampleWasFocused = false;
  await chrome.storage.local.set({ [STORAGE_KEY]: state });
  return queueSample();
}

async function ensureAlarm() {
  const existingAlarm = await chrome.alarms.get(ALARM_NAME);
  if (!existingAlarm) {
    await chrome.alarms.create(ALARM_NAME, {
      delayInMinutes: ALARM_PERIOD_MINUTES,
      periodInMinutes: ALARM_PERIOD_MINUTES,
    });
  }
}

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) {
    void queueSample();
  }
});

chrome.runtime.onInstalled.addListener(() => {
  void ensureAlarm();
  void resetSamplingBoundaryAndQueue();
});

chrome.runtime.onStartup.addListener(() => {
  void ensureAlarm();
  void resetSamplingBoundaryAndQueue();
});

// Alarms can disappear after browser or extension lifecycle changes.
void ensureAlarm();
