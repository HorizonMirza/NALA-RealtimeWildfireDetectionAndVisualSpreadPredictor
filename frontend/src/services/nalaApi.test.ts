import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { formatNalaFilename, openLiveFrameInferenceSocket } from './nalaApi';

class FakeSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static last: FakeSocket;

  readyState = FakeSocket.OPEN;
  sent: string[] = [];
  onmessage?: (event: { data: string }) => void;

  constructor(readonly url: string) {
    FakeSocket.last = this;
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    this.readyState = 3;
  }
}

const PARAMS = { conf: 0.25, iou: 0.45, windowFrames: 30, alpha: 0.7 };

beforeEach(() => vi.stubGlobal('WebSocket', FakeSocket));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('sends one frame at a time over /ws/frame', () => {
  const onUpdate = vi.fn();
  const handle = openLiveFrameInferenceSocket(onUpdate);
  const socket = FakeSocket.last;
  expect(socket.url).toMatch(/\/ws\/frame$/);
  expect(handle.sendFrame('a', PARAMS)).toBe(true);
  expect(handle.sendFrame('b', PARAMS)).toBe(false);
  expect(JSON.parse(socket.sent[0])).toEqual({ frame: 'a', ...PARAMS });
  socket.onmessage?.({ data: '{"detections":[]}' });
  expect(onUpdate).toHaveBeenCalledWith({ detections: [] });
  expect(handle.sendFrame('b', PARAMS)).toBe(true);
  handle.disconnect();
  expect(handle.sendFrame('c', PARAMS)).toBe(false);
});

it('names files like "Nala - HH.MM - D Month YYYY.ext"', () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 9, 9, 5));
  expect(formatNalaFilename('mp4')).toBe('Nala - 09.05 - 9 December 2026.mp4');
});
