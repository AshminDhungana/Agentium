import type { ModelConfig } from '@/types';

export type MediaModality = 'text' | 'video' | 'audio';
export type ModalityFilter = 'all' | MediaModality;

export const MODALITY_LABELS: Record<MediaModality, string> = {
  text: 'Text',
  video: 'Video',
  audio: 'Audio',
};

// Mirrors backend PROVIDER_MODALITIES in backend/services/model_provider.py.
// Keys are normalized provider ids (uppercase, non-alphanumerics collapsed to _).
export const PROVIDER_MODALITIES: Record<string, MediaModality[]> = {
  OPENAI: ['text', 'audio'],
  ANTHROPIC: ['text'],
  GEMINI: ['text'],
  GROQ: ['text'],
  MISTRAL: ['text'],
  COHERE: ['text'],
  TOGETHER: ['text'],
  FIREWORKS: ['text'],
  PERPLEXITY: ['text'],
  AI21: ['text'],
  MOONSHOT: ['text'],
  DEEPSEEK: ['text'],
  QIANWEN: ['text'],
  ZHIPU: ['text'],
  XAI: ['text'],
  AZURE_OPENAI: ['text', 'audio'],
  LOCAL: ['text'],
  CUSTOM: ['text'],
  OPENAI_COMPATIBLE: ['text'],
  OPENROUTER: ['text'],
  LUMA: ['video'],
  RUNWAY: ['video'],
  REPLICATE: ['video', 'audio'],
  KLING: ['video'],
  MINIMAX: ['video'],
  COMFYUI_LOCAL: ['video'],
  ELEVENLABS: ['audio'],
  OPENAI_TTS: ['audio'],
  KOKORO: ['audio'],
  EDGE_TTS: ['audio'],
  MUSICGEN: ['audio'],
  SUNO: ['audio'],
};

export const IMAGE_CAPABLE_PROVIDERS = new Set(['REPLICATE', 'COMFYUI_LOCAL']);

export const TTS_CAPABLE_PROVIDERS = new Set([
  'ELEVENLABS',
  'OPENAI_TTS',
  'OPENAI',
  'AZURE_OPENAI',
  'KOKORO',
  'EDGE_TTS',
]);

export function normalizeProviderId(provider: string): string {
  return (provider || '')
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

export function normalizeModality(modality?: string | null): MediaModality | null {
  const value = (modality ?? '').trim().toLowerCase();
  return value === 'text' || value === 'video' || value === 'audio' ? value : null;
}

export function getProviderModalities(provider: string): MediaModality[] {
  return PROVIDER_MODALITIES[normalizeProviderId(provider)] ?? ['text'];
}

export function getDefaultModality(provider: string): MediaModality {
  return getProviderModalities(provider)[0] ?? 'text';
}

export function isMultiModalityProvider(provider: string): boolean {
  return getProviderModalities(provider).length > 1;
}

export function isImageCapableProvider(provider: string): boolean {
  return IMAGE_CAPABLE_PROVIDERS.has(normalizeProviderId(provider));
}

export function isTtsCapableProvider(provider: string): boolean {
  return TTS_CAPABLE_PROVIDERS.has(normalizeProviderId(provider));
}

type ModalityConfigLike = Pick<ModelConfig, 'provider' | 'modality'>;

/**
 * Mirrors backend user_has_video_audio_models() effective-modality rules:
 * stored modality is authoritative when supported; a legacy stored "text"
 * on a provider that does not support text falls back to provider modalities.
 */
export function getEffectiveModalities(config: ModalityConfigLike): MediaModality[] {
  const supported = getProviderModalities(config.provider);
  const stored = (config.modality ?? 'text').trim().toLowerCase() || 'text';

  if ((supported as string[]).includes(stored)) {
    return [stored as MediaModality];
  }
  if (stored === 'text' && !supported.includes('text')) {
    return supported;
  }
  return [];
}

/** Resolve a valid modality for the edit form, falling back to the provider's primary modality. */
export function resolveConfigModality(
  provider: string,
  stored?: string | null,
): MediaModality {
  const supported = getProviderModalities(provider);
  const normalized = normalizeModality(stored);
  if (normalized && supported.includes(normalized)) {
    return normalized;
  }
  const rawStored = (stored ?? 'text').trim().toLowerCase() || 'text';
  if (rawStored === 'text' && !supported.includes('text')) {
    return supported[0] ?? 'text';
  }
  return supported[0] ?? 'text';
}

export function isValidModalityFilter(value: string | null): value is ModalityFilter {
  return value === 'all' || value === 'text' || value === 'video' || value === 'audio';
}

export function configMatchesModalityFilter(
  config: ModalityConfigLike,
  filter: ModalityFilter,
): boolean {
  if (filter === 'all') return true;
  return getEffectiveModalities(config).includes(filter);
}

export type MediaParamKey =
  | 'aspect_ratio'
  | 'max_clip_duration_seconds'
  | 'workflow_json'
  | 'voice_id'
  | 'speed';

export type MediaFieldType = 'select' | 'number' | 'text' | 'textarea';

export interface MediaFieldOption {
  value: string;
  label: string;
}

export interface MediaFieldDescriptor {
  key: MediaParamKey;
  label: string;
  type: MediaFieldType;
  options?: MediaFieldOption[];
  min?: number;
  max?: number;
  step?: number;
  placeholder?: string;
  helpText?: string;
}

export type MediaParamValues = Partial<Record<MediaParamKey, string>>;
export type MediaParamErrors = Partial<Record<MediaParamKey, string>>;

const RECOGNIZED_MEDIA_PARAM_KEYS: readonly MediaParamKey[] = [
  'aspect_ratio',
  'max_clip_duration_seconds',
  'workflow_json',
  'voice_id',
  'speed',
];

const ASPECT_RATIO_OPTIONS: MediaFieldOption[] = [
  { value: '16:9', label: '16:9 (landscape)' },
  { value: '9:16', label: '9:16 (portrait)' },
  { value: '1:1', label: '1:1 (square)' },
];

const SPEED_FIELD: MediaFieldDescriptor = {
  key: 'speed',
  label: 'Speech Speed',
  type: 'number',
  min: 0.5,
  max: 2,
  step: 0.05,
  placeholder: 'Provider default',
  helpText: 'Playback speed multiplier (0.5–2.0). Leave empty for the provider default.',
};

export function getMediaFieldDescriptors(
  provider: string,
  modality: MediaModality,
): MediaFieldDescriptor[] {
  const id = normalizeProviderId(provider);

  if (!getProviderModalities(provider).includes(modality)) {
    return [];
  }

  if (modality === 'video') {
    const fields: MediaFieldDescriptor[] = [
      {
        key: 'aspect_ratio',
        label: 'Default Aspect Ratio',
        type: 'select',
        options: ASPECT_RATIO_OPTIONS,
        helpText: 'Default frame shape for generated clips.',
      },
      {
        key: 'max_clip_duration_seconds',
        label: 'Max Clip Duration (seconds)',
        type: 'number',
        min: 4,
        max: 15,
        step: 1,
        placeholder: 'Provider default',
        helpText: 'Maximum length of a generated clip (4–15 seconds).',
      },
    ];
    if (id === 'COMFYUI_LOCAL') {
      fields.push({
        key: 'workflow_json',
        label: 'Workflow JSON Template',
        type: 'textarea',
        placeholder: '{"3": {"class_type": "KSampler", "inputs": {}}}',
        helpText: 'Optional ComfyUI API-format workflow template. Must be a JSON object.',
      });
    }
    return fields;
  }

  if (modality === 'audio') {
    if (id === 'ELEVENLABS') {
      return [
        {
          key: 'voice_id',
          label: 'Voice ID',
          type: 'text',
          placeholder: 'e.g. 21m00Tcm4TlvDq8ikWAM',
          helpText: 'ElevenLabs voice identifier. Leave empty to use the provider default.',
        },
        SPEED_FIELD,
      ];
    }
    if (isTtsCapableProvider(provider)) {
      return [SPEED_FIELD];
    }
  }

  return [];
}

export function validateMediaParams(
  values: MediaParamValues,
  descriptors: MediaFieldDescriptor[],
): MediaParamErrors {
  const errors: MediaParamErrors = {};
  for (const field of descriptors) {
    const raw = (values[field.key] ?? '').trim();
    if (!raw) continue;

    if (field.type === 'number') {
      const num = Number(raw);
      if (!Number.isFinite(num)) {
        errors[field.key] = 'Enter a valid number.';
        continue;
      }
      if (
        (field.min !== undefined && num < field.min) ||
        (field.max !== undefined && num > field.max)
      ) {
        errors[field.key] = `Must be between ${field.min} and ${field.max}.`;
      }
    } else if (field.key === 'workflow_json') {
      try {
        const parsed: unknown = JSON.parse(raw);
        if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
          errors[field.key] = 'Workflow template must be a JSON object.';
        }
      } catch {
        errors[field.key] = 'Enter valid JSON for the workflow template.';
      }
    }
  }
  return errors;
}

export function serializeMediaParams(
  values: MediaParamValues,
  existingExtraParams: Record<string, unknown> | undefined,
  descriptors: MediaFieldDescriptor[],
): Record<string, unknown> {
  const result: Record<string, unknown> = { ...(existingExtraParams ?? {}) };
  const activeKeys = new Set(descriptors.map((field) => field.key));

  // Recognized keys that do not apply to the active modality/provider are
  // pruned so stale defaults never survive a modality switch. Unknown keys
  // are preserved untouched.
  for (const key of RECOGNIZED_MEDIA_PARAM_KEYS) {
    if (!activeKeys.has(key)) {
      delete result[key];
    }
  }

  for (const field of descriptors) {
    const raw = (values[field.key] ?? '').trim();
    if (!raw) {
      delete result[field.key];
      continue;
    }
    if (field.key === 'workflow_json') {
      result[field.key] = JSON.parse(raw);
    } else if (field.type === 'number') {
      result[field.key] = Number(raw);
    } else {
      result[field.key] = raw;
    }
  }
  return result;
}

export function getMediaParamValues(
  extraParams: Record<string, unknown> | undefined,
  descriptors: MediaFieldDescriptor[],
): MediaParamValues {
  const values: MediaParamValues = {};
  if (!extraParams) return values;

  for (const field of descriptors) {
    const value = extraParams[field.key];
    if (value === undefined || value === null) continue;
    if (field.key === 'workflow_json') {
      values[field.key] = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
    } else {
      values[field.key] = String(value);
    }
  }
  return values;
}

function formatSpeed(speed: number): string {
  return Number.isInteger(speed) ? speed.toFixed(1) : String(speed);
}

export function getMediaSummary(extraParams?: Record<string, unknown>): string[] {
  if (!extraParams) return [];
  const items: string[] = [];

  const aspect = extraParams.aspect_ratio;
  if (typeof aspect === 'string' && aspect.trim()) {
    items.push(aspect.trim());
  }

  const maxDuration = extraParams.max_clip_duration_seconds;
  if (typeof maxDuration === 'number' && Number.isFinite(maxDuration)) {
    items.push(`Max ${maxDuration}s`);
  } else if (
    typeof maxDuration === 'string' &&
    maxDuration.trim() &&
    Number.isFinite(Number(maxDuration))
  ) {
    items.push(`Max ${Number(maxDuration)}s`);
  }

  const voice = extraParams.voice_id;
  if (typeof voice === 'string' && voice.trim()) {
    items.push(`Voice: ${voice.trim()}`);
  }

  const speed = extraParams.speed;
  if (typeof speed === 'number' && Number.isFinite(speed)) {
    items.push(`Speed ${formatSpeed(speed)}x`);
  }

  const workflow = extraParams.workflow_json;
  if (
    workflow !== undefined &&
    workflow !== null &&
    typeof workflow === 'object' &&
    !Array.isArray(workflow)
  ) {
    items.push('ComfyUI workflow configured');
  }

  return items;
}

export type RequiredStudioModality = 'video' | 'audio';

export interface StudioReadiness {
  video: boolean;
  audio: boolean;
  image: boolean;
  ready: boolean;
  missing: RequiredStudioModality[];
}

type ReadinessConfigLike = Pick<ModelConfig, 'provider' | 'modality' | 'status'>;

export function getStudioReadiness(configs: ReadinessConfigLike[]): StudioReadiness {
  let video = false;
  let audio = false;
  let image = false;

  for (const config of configs) {
    if (config.status !== 'active') continue;

    const effective = getEffectiveModalities(config);
    if (effective.includes('video')) video = true;
    if (effective.includes('audio')) audio = true;
    if (isImageCapableProvider(config.provider)) image = true;
  }

  const missing: RequiredStudioModality[] = [];
  if (!video) missing.push('video');
  if (!audio) missing.push('audio');

  return {
    video,
    audio,
    image,
    ready: video && audio,
    missing,
  };
}
