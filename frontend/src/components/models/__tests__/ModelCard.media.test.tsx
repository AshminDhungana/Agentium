import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { ModelCard } from '@/components/models/ModelCard';
import type { ModelConfig } from '@/types';

const mocks = vi.hoisted(() => ({
  getConfigPricing: vi.fn(),
}));

vi.mock('@/services/models', () => ({
  modelsApi: mocks,
}));

const baseConfig: ModelConfig = {
  id: 'cfg-1',
  provider: 'openai',
  config_name: 'OpenAI Config',
  default_model: 'gpt-4o',
  available_models: ['gpt-4o'],
  status: 'active',
  is_default: false,
  settings: { max_tokens: 4000, temperature: 0.7, top_p: 0.9, timeout: 60 },
  total_usage: { requests: 0, tokens: 0, cost_usd: 0 },
  requests_per_minute: 60,
};

const noop = () => {};

function renderCard(overrides: Partial<ModelConfig> = {}) {
  const config = { ...baseConfig, ...overrides };
  return render(
    <ModelCard
      config={config}
      activeAction={null}
      pendingDeleteId={null}
      onTest={noop}
      onFetchModels={noop}
      onEdit={noop}
      onDelete={noop}
      onSetDefault={noop}
      onPendingDelete={noop}
    />,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.getConfigPricing.mockResolvedValue({ pricing: null });
});

describe('ModelCard media UX', () => {
  it('uses stored modality for badges instead of provider heuristics', () => {
    renderCard({ provider: 'openai', modality: 'audio' });

    expect(screen.getByText('Audio')).toBeInTheDocument();
    expect(screen.queryByText('Text')).not.toBeInTheDocument();
  });

  it('falls back to provider capabilities for legacy rows without a usable modality', () => {
    renderCard({ provider: 'luma', modality: 'text' });

    expect(screen.getByText('Video')).toBeInTheDocument();
    expect(screen.queryByText('Text')).not.toBeInTheDocument();
  });

  it('renders configured video defaults and never shows raw workflow JSON', () => {
    renderCard({
      provider: 'comfyui_local',
      modality: 'video',
      extra_params: {
        aspect_ratio: '16:9',
        max_clip_duration_seconds: 10,
        workflow_json: { 1: { class_type: 'KSampler' } },
      },
    });

    const group = screen.getByRole('group', { name: 'Media defaults' });
    expect(within(group).getByText('16:9')).toBeInTheDocument();
    expect(within(group).getByText('Max 10s')).toBeInTheDocument();
    expect(within(group).getByText('ComfyUI workflow configured')).toBeInTheDocument();
    expect(screen.queryByText(/class_type/)).not.toBeInTheDocument();
  });

  it('renders configured audio defaults', () => {
    renderCard({
      provider: 'elevenlabs',
      modality: 'audio',
      extra_params: { voice_id: 'voice-abc', speed: 1 },
    });

    const group = screen.getByRole('group', { name: 'Media defaults' });
    expect(within(group).getByText('Voice: voice-abc')).toBeInTheDocument();
    expect(within(group).getByText('Speed 1.0x')).toBeInTheDocument();
  });

  it('hides the summary block when no recognized media defaults are configured', () => {
    renderCard({
      provider: 'luma',
      modality: 'video',
      extra_params: { custom_flag: true },
    });

    expect(
      screen.queryByRole('group', { name: 'Media defaults' }),
    ).not.toBeInTheDocument();
  });
});
