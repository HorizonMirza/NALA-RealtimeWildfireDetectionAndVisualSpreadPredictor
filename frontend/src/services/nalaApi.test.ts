import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, noticeForError, openLiveFrameInferenceSocket } from './nalaApi';

class FakeSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static all: FakeSocket[] = [];

  readyState = FakeSocket.CONNECTING;
  sent: string[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;

  constructor(readonly url: string) {
    FakeSocket.all.push(this);
  }
  open() {
    this.readyState = FakeSocket.OPEN;
    this.onopen?.();
  }
  send(data: string) {
    this.sent.push(data);
  }
  reply(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }
  close() {
    this.readyState = 3;
    this.onclose?.();
  }
}

const PARAMS = { conf: 0.25, iou: 0.45, windowFrames: 30, alpha: 0.7 };

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal('window', globalThis);
  vi.stubGlobal('WebSocket', FakeSocket);
  vi.spyOn(console, 'warn').mockImplementation(() => {});
  FakeSocket.all = [];
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function openSocket() {
  const onUpdate = vi.fn();
  const onStatus = vi.fn();
  const handle = openLiveFrameInferenceSocket(onUpdate, onStatus);
  return { handle, onUpdate, onStatus, socket: () => FakeSocket.all[FakeSocket.all.length - 1] };
}

describe('live frame socket', () => {
  it('sends one frame at a time and frees up after an error reply', () => {
    const { handle, onUpdate, onStatus, socket } = openSocket();
    expect(handle.sendFrame('a', PARAMS)).toBe(false);
    socket().open();
    expect(handle.sendFrame('a', PARAMS)).toBe(true);
    expect(handle.sendFrame('b', PARAMS)).toBe(false);
    socket().reply({ error: 'Inference failed.', code: 'inference_failed' });
    expect(onUpdate).not.toHaveBeenCalled();
    expect(onStatus).toHaveBeenLastCalledWith('failing');
    expect(handle.sendFrame('c', PARAMS)).toBe(true);
    socket().reply({ detections: [] });
    expect(onUpdate).toHaveBeenCalledTimes(1);
    expect(onStatus).toHaveBeenLastCalledWith('live');
  });

  it('reconnects with growing delays and tells the operator', () => {
    const { onStatus, socket } = openSocket();
    socket().open();
    socket().close();
    expect(onStatus).toHaveBeenLastCalledWith('reconnecting');
    vi.advanceTimersByTime(1000);
    expect(FakeSocket.all).toHaveLength(2);
    socket().close();
    vi.advanceTimersByTime(1000);
    expect(FakeSocket.all).toHaveLength(2);
    vi.advanceTimersByTime(1000);
    expect(FakeSocket.all).toHaveLength(3);
  });

  it('keeps showing that the server is full instead of a lost connection', () => {
    const { onStatus, socket } = openSocket();
    socket().open();
    socket().reply({ error: 'The server is busy.', code: 'busy' });
    socket().close();
    expect(onStatus).toHaveBeenLastCalledWith('busy');
    vi.advanceTimersByTime(1000);
    expect(FakeSocket.all).toHaveLength(2);
  });

  it('reports a slow start and drops a connection that never answers', () => {
    const { handle, onStatus, socket } = openSocket();
    vi.advanceTimersByTime(3000);
    expect(onStatus).toHaveBeenLastCalledWith('connecting');
    socket().open();
    handle.sendFrame('a', PARAMS);
    vi.advanceTimersByTime(45_000);
    expect(onStatus).toHaveBeenLastCalledWith('reconnecting');
  });

  it('stays closed after disconnect', () => {
    const { handle, socket } = openSocket();
    socket().open();
    handle.disconnect();
    vi.advanceTimersByTime(60_000);
    expect(FakeSocket.all).toHaveLength(1);
  });
});

describe('noticeForError', () => {
  it.each([
    [413, 'fileTooLarge'],
    [429, 'serverBusy'],
    [503, 'serverBusy'],
    [400, 'fileUnreadable'],
    [500, 'saveFailed'],
  ] as const)('maps status %i to %s', (status, notice) => {
    expect(noticeForError(new ApiError('Failed', status), 'saveFailed')).toBe(notice);
  });

  it('falls back when the request never reached the server', () => {
    expect(noticeForError(new TypeError('Failed to fetch'), 'uploadFailed')).toBe('uploadFailed');
  });
});
