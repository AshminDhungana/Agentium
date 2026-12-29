import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ModelConfigForm } from '@/components/models/ModelConfigForm';
import type { ModelConfig, ProviderInfo, ProviderType } from '@/types';

const mocks = vi.hoisted(() => ({
  getProviders: vi.fn(),
  createConfig: vi.fn(),
  updateConfig: vi.fn(),
  testConfig: vi.fn(),
  deleteConfig: vi.fn(),
}));

vi.mock('@/services/models', () => ({
  modelsApi: mocks,
  default: mocks,
}));

function makeProvider(
  id: ProviderType,
  displayName: string,
  overrides: Partial<ProviderInfo> = {},
): ProviderInfo {
  return {
    id,
    name: id,
    display_name: displayName,
    requires_api_key: false,
    requires_base_url: false,
    description: `${displayName} provider`,
    popular_models: [`${id}-model`],
    modalities: ['text'],
    supports_text: true,
    supports_video: false,
    supports_audio: false,
    ...overrides,
  };
}

const providers: ProviderInfo[] = [
  makeProvider('anthropic', 'Anthropic'),
  makeProvider('openai', 'OpenAI', {
    modalities: ['text', 'audio'],
    supports_audio: true,
  }),
  makeProvider('azure_openai', 'Azure OpenAI', {
    modalities: ['text', 'audio'],
    supports_audio: true,
  }),
  makeProvider('replicate', 'Replicate', {
    modalities: ['video', 'audio'],
    supports_text: false,
    supports_video: true,
    supports_audio: true,
  }),
  makeProvider('luma', 'Luma AI', {
    modalities: ['video'],
    supports_text: false,
    supports_video: true,
  }),
  makeProvider('comfyui_local', 'ComfyUI Local', {
    modalities: ['video'],
    supports_text: false,
    supports_video: true,
    supports_image: true,
  }),
  makeProvider('elevenlabs', 'ElevenLabs', {
    modalities: ['audio'],
    supports_text: false,
    supports_audio: true,
  }),
  makeProvider('openai_tts', 'OpenAI TTS', {
    modalities: ['audio'],
    supports_text: false,
    supports_audio: true,
  }),
  makeProvider('musicgen', 'MusicGen', {
    modalities: ['audio'],
    supports_text: false,
    supports_audio: true,
  }),
];

function renderCreateForm() {
  const onSave = vi.fn();
  render(<ModelConfigForm onSave={onSave} onCancel={vi.fn()} />);
  return { onSave };
}

async function selectProvider(displayName: string) {
  fireEvent.click(await screen.findByRole('button', { name: `Select ${displayName}` }));
  await screen.findByRole('heading', { name: /Configure/ });
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.getProviders.mockResolvedValue(providers);
  mocks.createConfig.mockResolvedValue({ id: 'new-cfg' });
  mocks.updateConfig.mockResolvedValue({ id: 'cfg-1' });
  mocks.testConfig.mockResolvedValue({ success: true, latency_ms: 12 });
  mocks.deleteConfig.mockResolvedValue(undefined);
});

describe('ModelConfigForm media provider UX', () => {
  it('hides media fields for text-only providers', async () => {
    renderCreateForm();
    await selectProvider('Anthropic');

    expect(screen.queryByLabelText('Modality')).not.toBeInTheDocument();
    expect(screen.queryByText('Media Defaults')).not.toBeInTheDocument();
  });

  it('shows a modality selector only for multi-modality providers and switches fields with modality', async () => {
    renderCreateForm();
    await selectProvider('OpenAI');

    const modalitySelect = screen.getByLabelText('Modality') as HTMLSelectElement;
    expect(modalitySelect.value).toBe('text');
    expect(screen.queryByText('Media Defaults')).not.toBeInTheDocument();

    fireEvent.change(modalitySelect, { target: { value: 'audio' } });

    expect(screen.getByText('Media Defaults')).toBeInTheDocument();
    expect(screen.getByLabelText('Speech Speed')).toBeInTheDocument();
    expect(screen.queryByLabelText('Voice ID')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Default Aspect Ratio')).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Speech Speed'), {
      target: { value: '1.25' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create configuration' }));

    await waitFor(() => expect(mocks.createConfig).toHaveBeenCalledTimes(1));
    expect(mocks.createConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'openai',
        modality: 'audio',
        extra_params: { speed: 1.25 },
      }),
    );
  });

  it('shows video fields for video providers and submits typed extra_params', async () => {
    renderCreateForm();
    await selectProvider('Luma AI');

    expect(screen.queryByLabelText('Modality')).not.toBeInTheDocument();
    expect(screen.getByText('Media Defaults')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Default Aspect Ratio'), {
      target: { value: '16:9' },
    });
    fireEvent.change(screen.getByLabelText('Max Clip Duration (seconds)'), {
      target: { value: '10' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create configuration' }));

    await waitFor(() => expect(mocks.createConfig).toHaveBeenCalledTimes(1));
    expect(mocks.createConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'luma',
        modality: 'video',
        extra_params: { aspect_ratio: '16:9', max_clip_duration_seconds: 10 },
      }),
    );
  });

  it('adds workflow JSON only for ComfyUI and blocks invalid JSON inline', async () => {
    renderCreateForm();
    await selectProvider('ComfyUI Local');

    expect(screen.queryByLabelText('Default Aspect Ratio')).toBeInTheDocument();
    const workflow = screen.getByLabelText('Workflow JSON Template');

    fireEvent.change(workflow, { target: { value: '{not json' } });

    expect(await screen.findByText(/Enter valid JSON/i)).toBeInTheDocument();
    expect(workflow).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('button', { name: 'Create configuration' })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'Create configuration' }));
    expect(mocks.createConfig).not.toHaveBeenCalled();

    fireEvent.change(workflow, {
      target: { value: '{"1":{"class_type":"KSampler"}}' },
    });
    expect(screen.queryByText(/Enter valid JSON/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Create configuration' }));

    await waitFor(() => expect(mocks.createConfig).toHaveBeenCalledTimes(1));
    expect(mocks.createConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'comfyui_local',
        modality: 'video',
        extra_params: { workflow_json: { 1: { class_type: 'KSampler' } } },
      }),
    );
  });

  it('shows voice_id and speed for ElevenLabs', async () => {
    renderCreateForm();
    await selectProvider('ElevenLabs');

    expect(screen.getByLabelText('Voice ID')).toBeInTheDocument();
    expect(screen.getByLabelText('Speech Speed')).toBeInTheDocument();
    expect(screen.queryByLabelText('Default Aspect Ratio')).not.toBeInTheDocument();
  });

  it('shows only speed for other TTS providers', async () => {
    renderCreateForm();
    await selectProvider('OpenAI TTS');

    expect(screen.getByLabelText('Speech Speed')).toBeInTheDocument();
    expect(screen.queryByLabelText('Voice ID')).not.toBeInTheDocument();
  });

  it('shows no media fields for music providers', async () => {
    renderCreateForm();
    await selectProvider('MusicGen');

    expect(screen.queryByText('Media Defaults')).not.toBeInTheDocument();
  });

  it('replicate exposes the modality selector and resets fields when switching modality', async () => {
    renderCreateForm();
    await selectProvider('Replicate');

    const modalitySelect = screen.getByLabelText('Modality') as HTMLSelectElement;
    expect(modalitySelect.value).toBe('video');
    expect(screen.getByLabelText('Default Aspect Ratio')).toBeInTheDocument();

    fireEvent.change(modalitySelect, { target: { value: 'audio' } });
    expect(screen.queryByLabelText('Default Aspect Ratio')).not.toBeInTheDocument();
    expect(screen.queryByText('Media Defaults')).not.toBeInTheDocument();
  });

  it('prefills stored modality and extras on edit and preserves unknown extra_params on update', async () => {
    const initialConfig: ModelConfig = {
      id: 'cfg-1',
      provider: 'elevenlabs',
      config_name: 'Narration',
      default_model: 'eleven_multilingual_v2',
      available_models: ['eleven_multilingual_v2'],
      status: 'active',
      is_default: false,
      settings: { max_tokens: 4000, temperature: 0.7, top_p: 0.9, timeout: 60 },
      total_usage: { requests: 0, tokens: 0, cost_usd: 0 },
      requests_per_minute: 60,
      modality: 'audio',
      extra_params: { voice_id: 'voice-abc', speed: 1.2, custom_flag: true },
    };

    const onSave = vi.fn();
    render(
      <ModelConfigForm initialConfig={initialConfig} onSave={onSave} onCancel={vi.fn()} />,
    );
    await screen.findByRole('heading', { name: /Configure/ });

    expect(screen.queryByLabelText('Modality')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Voice ID')).toHaveValue('voice-abc');
    expect(screen.getByLabelText('Speech Speed')).toHaveValue(1.2);

    fireEvent.change(screen.getByLabelText('Voice ID'), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Update configuration' }));

    await waitFor(() => expect(mocks.updateConfig).toHaveBeenCalledTimes(1));
    const [id, payload] = mocks.updateConfig.mock.calls[0];
    expect(id).toBe('cfg-1');
    expect(payload).toMatchObject({
      modality: 'audio',
      extra_params: { speed: 1.2, custom_flag: true },
    });
    expect(payload.extra_params).not.toHaveProperty('voice_id');
  });

  it('resolves a legacy text modality on a media provider to its supported modality when editing', async () => {
    const initialConfig: ModelConfig = {
      id: 'cfg-legacy',
      provider: 'luma',
      config_name: 'Legacy Luma',
      default_model: 'ray-2',
      available_models: ['ray-2'],
      status: 'active',
      is_default: false,
      settings: { max_tokens: 4000, temperature: 0.7, top_p: 0.9, timeout: 60 },
      total_usage: { requests: 0, tokens: 0, cost_usd: 0 },
      requests_per_minute: 60,
      modality: 'text',
    };

    render(
      <ModelConfigForm initialConfig={initialConfig} onSave={vi.fn()} onCancel={vi.fn()} />,
    );
    await screen.findByRole('heading', { name: /Configure/ });

    expect(screen.getByLabelText('Default Aspect Ratio')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Update configuration' }));

    await waitFor(() => expect(mocks.updateConfig).toHaveBeenCalledTimes(1));
    const [, payload] = mocks.updateConfig.mock.calls[0];
    expect(payload).toMatchObject({ modality: 'video', extra_params: {} });
  });

  it('prunes modality-specific extras when an edited multi-modality config switches modality', async () => {
    const initialConfig: ModelConfig = {
      id: 'cfg-openai-audio',
      provider: 'openai',
      config_name: 'OpenAI Audio',
      default_model: 'gpt-4o-audio-preview',
      available_models: ['gpt-4o-audio-preview'],
      status: 'active',
      is_default: false,
      settings: { max_tokens: 4000, temperature: 0.7, top_p: 0.9, timeout: 60 },
      total_usage: { requests: 0, tokens: 0, cost_usd: 0 },
      requests_per_minute: 60,
      modality: 'audio',
      extra_params: { speed: 1.2, custom_flag: true },
    };

    render(
      <ModelConfigForm initialConfig={initialConfig} onSave={vi.fn()} onCancel={vi.fn()} />,
    );
    await screen.findByRole('heading', { name: /Configure/ });

    expect(screen.getByLabelText('Speech Speed')).toHaveValue(1.2);
    fireEvent.change(screen.getByLabelText('Modality'), { target: { value: 'text' } });
    expect(screen.queryByLabelText('Speech Speed')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Update configuration' }));

    await waitFor(() => expect(mocks.updateConfig).toHaveBeenCalledTimes(1));
    const [id, payload] = mocks.updateConfig.mock.calls[0];
    expect(id).toBe('cfg-openai-audio');
    expect(payload).toMatchObject({
      modality: 'text',
      extra_params: { custom_flag: true },
    });
    expect(payload.extra_params).not.toHaveProperty('speed');
  });

  it('sends modality and extra_params when testing a connection', async () => {
    renderCreateForm();
    await selectProvider('Luma AI');

    fireEvent.change(screen.getByLabelText('Default Aspect Ratio'), {
      target: { value: '9:16' },
    });
    fireEvent.click(
      screen.getByRole('button', { name: 'Test connection with current settings' }),
    );

    await waitFor(() => expect(mocks.createConfig).toHaveBeenCalledTimes(1));
    expect(mocks.createConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        config_name: '__test_connection__',
        provider: 'luma',
        modality: 'video',
        extra_params: { aspect_ratio: '9:16' },
      }),
    );
    await waitFor(() => expect(mocks.deleteConfig).toHaveBeenCalledWith('new-cfg'));
  });
});
