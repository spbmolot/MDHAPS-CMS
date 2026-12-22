import { describe, expect, it } from 'vitest';

import { ConfigError, loadConfig, normalizeApiUrl } from '../src/config.js';

describe('normalizeApiUrl', () => {
  it('adds /api to an origin and preserves an existing /api suffix', () => {
    expect(normalizeApiUrl('http://localhost:8020')).toBe('http://localhost:8020/api');
    expect(normalizeApiUrl('http://localhost:8020/')).toBe('http://localhost:8020/api');
    expect(normalizeApiUrl('http://localhost:8020/api')).toBe('http://localhost:8020/api');
    expect(normalizeApiUrl('http://localhost:8020/api/')).toBe('http://localhost:8020/api');
  });

  it('keeps a reverse-proxy path prefix', () => {
    expect(normalizeApiUrl('https://example.com/cms')).toBe('https://example.com/cms/api');
    expect(normalizeApiUrl('https://example.com/cms/api/')).toBe('https://example.com/cms/api');
  });

  it('rejects invalid or credential-bearing URLs without echoing them', () => {
    expect(() => normalizeApiUrl('not-a-url')).toThrow(ConfigError);
    expect(() => normalizeApiUrl('ftp://example.com')).toThrow(/http or https/);
    expect(() => normalizeApiUrl('https://user:secret-value@example.com')).toThrow(/credentials/);
    expect(() => normalizeApiUrl('https://example.com/api?key=secret-value')).toThrow(
      /query string or fragment/
    );
  });
});

describe('loadConfig', () => {
  it('loads required values and default numeric limits', () => {
    expect(
      loadConfig({
        MDHAPS_API_URL: 'http://localhost:8020',
        MDHAPS_API_KEY: 'mk_live_test_secret',
      })
    ).toEqual({
      apiUrl: 'http://localhost:8020/api',
      apiKey: 'mk_live_test_secret',
      timeoutMs: 10_000,
      maxResponseBytes: 5 * 1024 * 1024,
    });
  });

  it('parses an optional timeout', () => {
    expect(
      loadConfig({
        MDHAPS_API_URL: 'http://localhost:8020/api',
        MDHAPS_API_KEY: 'mk_live_test_secret',
        MDHAPS_API_TIMEOUT_MS: '2500',
      }).timeoutMs
    ).toBe(2500);
  });

  it('parses an optional maximum response size', () => {
    expect(
      loadConfig({
        MDHAPS_API_URL: 'http://localhost:8020/api',
        MDHAPS_API_KEY: 'mk_live_test_secret',
        MDHAPS_API_MAX_RESPONSE_BYTES: '1048576',
      }).maxResponseBytes
    ).toBe(1_048_576);
  });

  it('accepts the documented maximum timeout and rejects values above it', () => {
    const baseEnv = {
      MDHAPS_API_URL: 'http://localhost:8020',
      MDHAPS_API_KEY: 'mk_live_test_secret',
    };

    expect(loadConfig({ ...baseEnv, MDHAPS_API_TIMEOUT_MS: '600000' }).timeoutMs).toBe(600_000);
    expect(() => loadConfig({ ...baseEnv, MDHAPS_API_TIMEOUT_MS: '600001' })).toThrow(
      /positive integer from 1 to 600000 milliseconds/
    );
  });

  it('rejects malformed maximum response sizes', () => {
    const baseEnv = {
      MDHAPS_API_URL: 'http://localhost:8020',
      MDHAPS_API_KEY: 'mk_live_test_secret',
    };

    expect(() => loadConfig({ ...baseEnv, MDHAPS_API_MAX_RESPONSE_BYTES: 'abc' })).toThrow(
      /positive integer/
    );
    expect(() => loadConfig({ ...baseEnv, MDHAPS_API_MAX_RESPONSE_BYTES: '0' })).toThrow(
      /positive integer/
    );
  });

  it('reports missing variables without leaking their values', () => {
    const secret = 'mk_live_secret_that_must_not_appear';
    let message = '';
    try {
      loadConfig({ MDHAPS_API_KEY: secret });
    } catch (error) {
      message = error instanceof Error ? error.message : String(error);
    }
    expect(message).toContain('MDHAPS_API_URL');
    expect(message).not.toContain(secret);
  });

  it('rejects malformed timeouts', () => {
    expect(() =>
      loadConfig({
        MDHAPS_API_URL: 'http://localhost:8020',
        MDHAPS_API_KEY: 'mk_live_test_secret',
        MDHAPS_API_TIMEOUT_MS: 'abc',
      })
    ).toThrow(/positive integer/);
    expect(() =>
      loadConfig({
        MDHAPS_API_URL: 'http://localhost:8020',
        MDHAPS_API_KEY: 'mk_live_test_secret',
        MDHAPS_API_TIMEOUT_MS: '0',
      })
    ).toThrow(/positive integer/);
  });
});
