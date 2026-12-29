import { describe, expect, it } from 'vitest';
import {
  configMatchesModalityFilter,
  getDefaultModality,
  getEffectiveModalities,
  getMediaFieldDescriptors,
  getMediaParamValues,
  getMediaSummary,
  getProviderModalities,
  getStudioReadiness,
  isImageCapableProvider,
  isMultiModalityProvider,
  resolveConfigModality,
  serializeMediaParams,
  validateMediaParams,
  type MediaModality,
} from '@/utils/mediaConfig';

describe('media config provider capabilities', () => {
  it('mirrors backend provider modalities', () => {
    expect(getProviderModalities('luma')).toEqual(['video']);
    expect(getProviderModalities('comfyui_local')).toEqual(['video']);
    expect(getProviderModalities('elevenlabs')).toEqual(['audio']);
    expect(getProviderModalities('openai')).toEqual(['text', 'audio']);
    expect(getProviderModalities('azure_openai')).toEqual(['text', 'audio']);
    expect(getProviderModalities('replicate')).toEqual(['video', 'audio']);
    expect(getProviderModalities('unknown_provider')).toEqual(['text']);
  });

  it('reports primary modality and multi-modality providers', () => {
    expect(getDefaultModality('openai')).toBe('text');
    expect(getDefaultModality('replicate')).toBe('video');
    expect(getDefaultModality('luma')).toBe('video');
    expect(getDefaultModality('elevenlabs')).toBe('audio');
    expect(isMultiModalityProvider('replicate')).toBe(true);
    expect(isMultiModalityProvider('openai')).toBe(true);
    expect(isMultiModalityProvider('azure_openai')).toBe(true);
    expect(isMultiModalityProvider('luma')).toBe(false);
  });

  it('knows image-capable providers', () => {
    expect(isImageCapableProvider('replicate')).toBe(true);
    expect(isImageCapableProvider('COMFYUI_LOCAL')).toBe(true);
    expect(isImageCapableProvider('luma')).toBe(false);
  });
});

describe('getMediaFieldDescriptors', () => {
  const keys = (provider: string, modality: MediaModality) =>
    getMediaFieldDescriptors(provider, modality).map(f => f.key);

  it('returns video fields for all video providers', () => {
    expect(keys('luma', 'video')).toEqual(['aspect_ratio', 'max_clip_duration_seconds']);
    expect(keys('replicate', 'video')).toEqual(['aspect_ratio', 'max_clip_duration_seconds']);
  });

  it('adds workflow JSON only for ComfyUI video', () => {
    expect(keys('comfyui_local', 'video')).toEqual([
      'aspect_ratio',
      'max_clip_duration_seconds',
      'workflow_json',
    ]);
    expect(keys('runway', 'video')).not.toContain('workflow_json');
  });

  it('returns voice_id and speed for ElevenLabs audio', () => {
    expect(keys('elevenlabs', 'audio')).toEqual(['voice_id', 'speed']);
  });

  it('returns speed only for other TTS-capable audio providers', () => {
    expect(keys('openai_tts', 'audio')).toEqual(['speed']);
    expect(keys('openai', 'audio')).toEqual(['speed']);
    expect(keys('azure_openai', 'audio')).toEqual(['speed']);
    expect(keys('kokoro', 'audio')).toEqual(['speed']);
    expect(keys('edge_tts', 'audio')).toEqual(['speed']);
  });

  it('returns no fields for music, text, or non-applicable modality combinations', () => {
    expect(keys('musicgen', 'audio')).toEqual([]);
    expect(keys('suno', 'audio')).toEqual([]);
    expect(keys('openai', 'text')).toEqual([]);
    expect(keys('anthropic', 'text')).toEqual([]);
    expect(keys('replicate', 'audio')).toEqual([]);
    expect(keys('luma', 'text')).toEqual([]);
    expect(keys('elevenlabs', 'video')).toEqual([]);
  });

  it('describes bounds and options', () => {
    const video = getMediaFieldDescriptors('luma', 'video');
    const aspect = video.find(f => f.key === 'aspect_ratio');
    const duration = video.find(f => f.key === 'max_clip_duration_seconds');
    expect(aspect?.type).toBe('select');
    expect(aspect?.options?.map(o => o.value)).toEqual(['16:9', '9:16', '1:1']);
    expect(duration?.type).toBe('number');
    expect(duration?.min).toBe(4);
    expect(duration?.max).toBe(15);

    const speed = getMediaFieldDescriptors('kokoro', 'audio')[0];
    expect(speed.key).toBe('speed');
    expect(speed.type).toBe('number');
    expect(speed.min).toBe(0.5);
    expect(speed.max).toBe(2);
    expect(speed.step).toBe(0.05);
  });

  it('uses readable text in media field help copy', () => {
    const video = getMediaFieldDescriptors('luma', 'video');
    const audio = getMediaFieldDescriptors('elevenlabs', 'audio');
    const help = [...video, ...audio]
      .map((field) => field.helpText ?? '')
      .join(' ');

    expect(help).not.toMatch(/â€|Ã|Â/);
    expect(audio.find((field) => field.key === 'speed')?.helpText).toContain('0.5–2.0');
    expect(video.find((field) => field.key === 'max_clip_duration_seconds')?.helpText).toContain(
      '4–15',
    );
  });
});

describe('validateMediaParams', () => {
  it('accepts empty optional fields', () => {
    const descriptors = getMediaFieldDescriptors('comfyui_local', 'video');
    expect(validateMediaParams({}, descriptors)).toEqual({});
    expect(
      validateMediaParams(
        { aspect_ratio: '', max_clip_duration_seconds: '', workflow_json: '   ' },
        descriptors,
      ),
    ).toEqual({});
  });

  it('validates clip duration bounds', () => {
    const descriptors = getMediaFieldDescriptors('luma', 'video');
    expect(validateMediaParams({ max_clip_duration_seconds: '3' }, descriptors)).toHaveProperty(
      'max_clip_duration_seconds',
    );
    expect(validateMediaParams({ max_clip_duration_seconds: '16' }, descriptors)).toHaveProperty(
      'max_clip_duration_seconds',
    );
    expect(validateMediaParams({ max_clip_duration_seconds: '10' }, descriptors)).toEqual({});
    expect(validateMediaParams({ max_clip_duration_seconds: 'abc' }, descriptors)).toHaveProperty(
      'max_clip_duration_seconds',
    );
  });

  it('validates speed bounds', () => {
    const descriptors = getMediaFieldDescriptors('elevenlabs', 'audio');
    expect(validateMediaParams({ speed: '0.4' }, descriptors)).toHaveProperty('speed');
    expect(validateMediaParams({ speed: '2.5' }, descriptors)).toHaveProperty('speed');
    expect(validateMediaParams({ speed: '1' }, descriptors)).toEqual({});
    expect(validateMediaParams({ speed: '1.25' }, descriptors)).toEqual({});
  });

  it('requires workflow_json to be a JSON object', () => {
    const descriptors = getMediaFieldDescriptors('comfyui_local', 'video');
    expect(validateMediaParams({ workflow_json: '{bad' }, descriptors)).toHaveProperty(
      'workflow_json',
    );
    expect(validateMediaParams({ workflow_json: '[1,2]' }, descriptors)).toHaveProperty(
      'workflow_json',
    );
    expect(validateMediaParams({ workflow_json: '"text"' }, descriptors)).toHaveProperty(
      'workflow_json',
    );
    expect(validateMediaParams({ workflow_json: 'null' }, descriptors)).toHaveProperty(
      'workflow_json',
    );
    expect(validateMediaParams({ workflow_json: '{"1":{"class_type":"KSampler"}}' }, descriptors)).toEqual({});
  });
});

describe('serializeMediaParams', () => {
  it('preserves existing unknown keys and writes recognized fields with typed values', () => {
    const descriptors = getMediaFieldDescriptors('comfyui_local', 'video');
    const result = serializeMediaParams(
      {
        aspect_ratio: '16:9',
        max_clip_duration_seconds: '10',
        workflow_json: '{"1":{"class_type":"KSampler"}}',
      },
      { custom_flag: true, aspect_ratio: '1:1', stale_key: 'keep' },
      descriptors,
    );
    expect(result).toEqual({
      custom_flag: true,
      stale_key: 'keep',
      aspect_ratio: '16:9',
      max_clip_duration_seconds: 10,
      workflow_json: { 1: { class_type: 'KSampler' } },
    });
  });

  it('removes recognized keys that are cleared', () => {
    const descriptors = getMediaFieldDescriptors('elevenlabs', 'audio');
    const result = serializeMediaParams(
      { voice_id: '', speed: '1.2' },
      { voice_id: 'old-voice', speed: 1, custom_flag: true },
      descriptors,
    );
    expect(result).toEqual({ speed: 1.2, custom_flag: true });
    expect(result).not.toHaveProperty('voice_id');
  });

  it('does not add values for fields not in the descriptors', () => {
    const descriptors = getMediaFieldDescriptors('luma', 'video');
    const result = serializeMediaParams(
      { aspect_ratio: '9:16', voice_id: 'ignored', speed: '1' },
      undefined,
      descriptors,
    );
    expect(result).toEqual({ aspect_ratio: '9:16' });
  });

  it('drops recognized keys that are not valid for the active descriptors', () => {
    const descriptors = getMediaFieldDescriptors('openai', 'audio');
    const result = serializeMediaParams(
      { speed: '1.2' },
      { aspect_ratio: '16:9', max_clip_duration_seconds: 10, speed: 1.0, custom_flag: true },
      descriptors,
    );
    expect(result).toEqual({ speed: 1.2, custom_flag: true });
  });

  it('drops all recognized keys when the active modality has no media fields', () => {
    const result = serializeMediaParams(
      {},
      { speed: 1.2, voice_id: 'voice-abc', custom_flag: true },
      [],
    );
    expect(result).toEqual({ custom_flag: true });
  });

  it('prefills values from extra_params', () => {
    const descriptors = getMediaFieldDescriptors('comfyui_local', 'video');
    const values = getMediaParamValues(
      {
        aspect_ratio: '16:9',
        max_clip_duration_seconds: 12,
        workflow_json: { 1: { class_type: 'KSampler' } },
        unknown: 'x',
      },
      descriptors,
    );
    expect(values).toEqual({
      aspect_ratio: '16:9',
      max_clip_duration_seconds: '12',
      workflow_json: JSON.stringify({ 1: { class_type: 'KSampler' } }, null, 2),
    });
  });

  it('returns empty values when extras are missing', () => {
    const descriptors = getMediaFieldDescriptors('luma', 'video');
    expect(getMediaParamValues(undefined, descriptors)).toEqual({});
  });
});

describe('effective modality and filtering helpers', () => {
  it('treats stored modality as authoritative when supported', () => {
    expect(getEffectiveModalities({ provider: 'replicate', modality: 'video' })).toEqual(['video']);
    expect(getEffectiveModalities({ provider: 'replicate', modality: 'audio' })).toEqual(['audio']);
    expect(getEffectiveModalities({ provider: 'openai', modality: 'text' })).toEqual(['text']);
    expect(getEffectiveModalities({ provider: 'openai', modality: 'audio' })).toEqual(['audio']);
  });

  it('falls back to provider modalities for legacy rows', () => {
    expect(getEffectiveModalities({ provider: 'luma' })).toEqual(['video']);
    expect(getEffectiveModalities({ provider: 'luma', modality: 'text' })).toEqual(['video']);
    expect(getEffectiveModalities({ provider: 'elevenlabs' })).toEqual(['audio']);
    expect(getEffectiveModalities({ provider: 'comfyui_local' })).toEqual(['video']);
  });

  it('returns empty effective modalities for unsupported stored modalities', () => {
    expect(getEffectiveModalities({ provider: 'luma', modality: 'audio' })).toEqual([]);
    expect(getEffectiveModalities({ provider: 'replicate', modality: 'audio' })).toEqual(['audio']);
  });

  it('resolves a valid form modality', () => {
    expect(resolveConfigModality('luma', 'text')).toBe('video');
    expect(resolveConfigModality('luma', 'video')).toBe('video');
    expect(resolveConfigModality('luma', 'audio')).toBe('video');
    expect(resolveConfigModality('openai', 'audio')).toBe('audio');
    expect(resolveConfigModality('openai', undefined)).toBe('text');
  });

  it('matches filter using effective modality', () => {
    const luma = { provider: 'luma', modality: 'text' as const }; // legacy row
    const replicateAudio = { provider: 'replicate', modality: 'audio' as const };
    expect(configMatchesModalityFilter(luma, 'all')).toBe(true);
    expect(configMatchesModalityFilter(luma, 'video')).toBe(true);
    expect(configMatchesModalityFilter(luma, 'audio')).toBe(false);
    expect(configMatchesModalityFilter(replicateAudio, 'audio')).toBe(true);
    expect(configMatchesModalityFilter(replicateAudio, 'video')).toBe(false);
    expect(configMatchesModalityFilter(replicateAudio, 'text')).toBe(false);
  });
});

describe('getStudioReadiness', () => {
  it('reports both modalities missing when there are no active configs', () => {
    expect(getStudioReadiness([])).toEqual({
      video: false,
      audio: false,
      image: false,
      ready: false,
      missing: ['video', 'audio'],
    });
  });

  it('reports video only as incomplete', () => {
    const readiness = getStudioReadiness([
      { provider: 'luma', modality: 'video', status: 'active' },
    ]);
    expect(readiness.video).toBe(true);
    expect(readiness.audio).toBe(false);
    expect(readiness.image).toBe(false);
    expect(readiness.ready).toBe(false);
    expect(readiness.missing).toEqual(['audio']);
  });

  it('reports audio only as incomplete', () => {
    const readiness = getStudioReadiness([
      { provider: 'elevenlabs', modality: 'audio', status: 'active' },
    ]);
    expect(readiness.video).toBe(false);
    expect(readiness.audio).toBe(true);
    expect(readiness.ready).toBe(false);
    expect(readiness.missing).toEqual(['video']);
  });

  it('reports ready with active video and audio configs', () => {
    const readiness = getStudioReadiness([
      { provider: 'luma', modality: 'video', status: 'active' },
      { provider: 'elevenlabs', modality: 'audio', status: 'active' },
    ]);
    expect(readiness).toEqual({
      video: true,
      audio: true,
      image: false,
      ready: true,
      missing: [],
    });
  });

  it('ignores inactive, testing, and error configs', () => {
    const readiness = getStudioReadiness([
      { provider: 'luma', modality: 'video', status: 'inactive' },
      { provider: 'elevenlabs', modality: 'audio', status: 'testing' },
      { provider: 'openai', modality: 'audio', status: 'error' },
      { provider: 'replicate', modality: 'video', status: 'inactive' },
    ]);
    expect(readiness.ready).toBe(false);
    expect(readiness.image).toBe(false);
    expect(readiness.missing).toEqual(['video', 'audio']);
  });

  it('uses legacy fallback for media provider rows without a stored modality', () => {
    const readiness = getStudioReadiness([
      { provider: 'comfyui_local', status: 'active' },
      { provider: 'elevenlabs', status: 'active' },
    ]);
    expect(readiness.video).toBe(true);
    expect(readiness.audio).toBe(true);
    expect(readiness.image).toBe(true);
    expect(readiness.ready).toBe(true);
  });

  it('does not count a text config as audio even on a multi-modal provider', () => {
    const readiness = getStudioReadiness([
      { provider: 'openai', modality: 'text', status: 'active' },
    ]);
    expect(readiness.audio).toBe(false);
    expect(readiness.ready).toBe(false);
    expect(readiness.missing).toEqual(['video', 'audio']);
  });

  it('marks image capability only from an active image-capable config', () => {
    const active = getStudioReadiness([
      { provider: 'replicate', modality: 'video', status: 'active' },
      { provider: 'elevenlabs', modality: 'audio', status: 'active' },
    ]);
    expect(active.image).toBe(true);
    expect(active.ready).toBe(true);

    const inactive = getStudioReadiness([
      { provider: 'replicate', modality: 'video', status: 'inactive' },
    ]);
    expect(inactive.image).toBe(false);
  });
});

describe('getMediaSummary', () => {
  it('returns configured video defaults', () => {
    expect(
      getMediaSummary({
        aspect_ratio: '16:9',
        max_clip_duration_seconds: 10,
        workflow_json: { 1: { class_type: 'KSampler' } },
        unknown: 'ignored',
      }),
    ).toEqual(['16:9', 'Max 10s', 'ComfyUI workflow configured']);
  });

  it('returns configured audio defaults', () => {
    expect(getMediaSummary({ voice_id: 'voice-abc', speed: 1 })).toEqual([
      'Voice: voice-abc',
      'Speed 1.0x',
    ]);
    expect(getMediaSummary({ speed: 1.25 })).toEqual(['Speed 1.25x']);
  });

  it('returns an empty list for missing, unknown, or malformed values', () => {
    expect(getMediaSummary(undefined)).toEqual([]);
    expect(getMediaSummary({})).toEqual([]);
    expect(getMediaSummary({ custom: true })).toEqual([]);
    expect(
      getMediaSummary({
        aspect_ratio: '',
        max_clip_duration_seconds: 'nope',
        voice_id: '   ',
        speed: 'fast',
        workflow_json: 'not-an-object',
      }),
    ).toEqual([]);
  });
});
