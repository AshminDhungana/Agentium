import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { ModelsPage } from '@/pages/ModelsPage';
import type { ModelConfig } from '@/types';

const hookMocks = vi.hoisted(() => ({
  useModelConfigs: vi.fn(),
}));

const serviceMocks = vi.hoisted(() => ({
  getConfigPricing: vi.fn(),
}));

vi.mock('@/hooks/useModelConfigs', () => ({
  useModelConfigs: hookMocks.useModelConfigs,
}));

vi.mock('@/services/models', () => ({
  modelsApi: serviceMocks,
}));

const baseConfig: ModelConfig = {
  id: 'cfg-base',
  provider: 'openai',
  config_name: 'Base Config',
  default_model: 'gpt-4o',
  available_models: ['gpt-4o'],
  status: 'active',
  is_default: false,
  settings: { max_tokens: 4000, temperature: 0.7, top_p: 0.9, timeout: 60 },
  total_usage: { requests: 0, tokens: 0, cost_usd: 0 },
  requests_per_minute: 60,
};

function makeConfig(overrides: Partial<ModelConfig>): ModelConfig {
  return { ...baseConfig, ...overrides };
}

function setHookConfigs(configs: ModelConfig[]) {
  hookMocks.useModelConfigs.mockReturnValue({
    configs,
    loading: false,
    error: null,
    activeActions: new Map(),
    pendingDeleteId: null,
    activeCount: configs.filter(c => c.status === 'active').length,
    totalTokens: 0,
    totalCost: 0,
    totalRequests: 0,
    loadConfigs: vi.fn(),
    handleDelete: vi.fn(),
    handleSetDefault: vi.fn(),
    handleTest: vi.fn(),
    handleFetchModels: vi.fn(),
    handleSave: vi.fn(),
    setPendingDeleteId: vi.fn(),
  });
}

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="location-search">{location.search}</output>;
}

function renderPage(configs: ModelConfig[], initialEntry = '/models') {
  setHookConfigs(configs);
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <ModelsPage />
      <LocationProbe />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  serviceMocks.getConfigPricing.mockResolvedValue({ pricing: null });
});

describe('ModelsPage Studio readiness banner', () => {
  it('shows incomplete readiness with both missing actions when no configs exist', () => {
    renderPage([]);

    expect(screen.getByText('Studio setup incomplete')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show video providers' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show audio providers' })).toBeInTheDocument();
    expect(screen.queryByText('Studio Ready')).not.toBeInTheDocument();
  });

  it('shows only the missing audio action when an active video provider exists', () => {
    renderPage([
      makeConfig({
        id: 'luma-1',
        provider: 'luma',
        config_name: 'Luma Video',
        modality: 'video',
      }),
    ]);

    expect(screen.getByText('Studio setup incomplete')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show video providers' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show audio providers' })).toBeInTheDocument();
  });

  it('shows only the missing video action when an active audio provider exists', () => {
    renderPage([
      makeConfig({
        id: 'el-1',
        provider: 'elevenlabs',
        config_name: 'Narration',
        modality: 'audio',
      }),
    ]);

    expect(screen.getByText('Studio setup incomplete')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show video providers' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show audio providers' })).not.toBeInTheDocument();
  });

  it('shows Studio Ready with the optional image hint when video and audio are active', () => {
    renderPage([
      makeConfig({
        id: 'luma-1',
        provider: 'luma',
        config_name: 'Luma Video',
        modality: 'video',
      }),
      makeConfig({
        id: 'el-1',
        provider: 'elevenlabs',
        config_name: 'Narration',
        modality: 'audio',
      }),
    ]);

    expect(screen.getByText('Studio Ready')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show video providers' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show audio providers' })).not.toBeInTheDocument();
    expect(screen.getByText(/Image\/keyframe generation is optional/i)).toBeInTheDocument();
  });

  it('ignores inactive configs when computing readiness', () => {
    renderPage([
      makeConfig({
        id: 'luma-1',
        provider: 'luma',
        config_name: 'Inactive Luma',
        modality: 'video',
        status: 'inactive',
      }),
      makeConfig({
        id: 'el-1',
        provider: 'elevenlabs',
        config_name: 'Narration',
        modality: 'audio',
      }),
    ]);

    expect(screen.getByText('Studio setup incomplete')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show video providers' })).toBeInTheDocument();
  });

  it('switches the modality filter and query string from a missing-modality action', async () => {
    renderPage([]);

    fireEvent.click(screen.getByRole('button', { name: 'Show video providers' }));

    await waitFor(() =>
      expect(screen.getByTestId('location-search').textContent).toBe('?modality=video'),
    );
    expect(screen.getByRole('radio', { name: 'Video' })).toHaveAttribute('aria-checked', 'true');
  });
});

describe('ModelsPage modality filter URL sync', () => {
  const configs = [
    makeConfig({
      id: 'luma-1',
      provider: 'luma',
      config_name: 'Luma Video',
      modality: 'video',
    }),
    makeConfig({
      id: 'replicate-audio',
      provider: 'replicate',
      config_name: 'Replicate Audio',
      modality: 'audio',
    }),
    makeConfig({
      id: 'openai-text',
      provider: 'openai',
      config_name: 'OpenAI Text',
      modality: 'text',
    }),
    makeConfig({
      id: 'openai-audio',
      provider: 'openai',
      config_name: 'OpenAI Audio',
      modality: 'audio',
    }),
  ];

  it('initializes from ?modality= and filters using stored modality', () => {
    renderPage(configs, '/models?modality=video');

    expect(screen.getByRole('radio', { name: 'Video' })).toHaveAttribute('aria-checked', 'true');
    expect(
      screen.getByRole('article', { name: 'Luma Video configuration' }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'Replicate Audio configuration' }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'OpenAI Text configuration' }),
    ).not.toBeInTheDocument();
  });

  it('updates the query string when the user changes tabs and filters by stored modality', async () => {
    renderPage(configs, '/models');

    fireEvent.click(screen.getByRole('radio', { name: 'Audio' }));

    await waitFor(() =>
      expect(screen.getByTestId('location-search').textContent).toBe('?modality=audio'),
    );
    expect(screen.getByRole('radio', { name: 'Audio' })).toHaveAttribute('aria-checked', 'true');
    expect(
      screen.getByRole('article', { name: 'Replicate Audio configuration' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('article', { name: 'OpenAI Audio configuration' }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'Luma Video configuration' }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'OpenAI Text configuration' }),
    ).not.toBeInTheDocument();
  });

  it('filters text configs by stored modality, not provider capabilities', async () => {
    renderPage(configs, '/models');

    fireEvent.click(screen.getByRole('radio', { name: 'Text' }));

    await waitFor(() =>
      expect(screen.getByTestId('location-search').textContent).toBe('?modality=text'),
    );
    expect(
      screen.getByRole('article', { name: 'OpenAI Text configuration' }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'OpenAI Audio configuration' }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole('article', { name: 'Replicate Audio configuration' }),
    ).not.toBeInTheDocument();
  });

  it('falls back to All for unknown modality query values', () => {
    renderPage(configs, '/models?modality=bogus');

    expect(screen.getByRole('radio', { name: 'All' })).toHaveAttribute('aria-checked', 'true');
    expect(
      screen.getByRole('article', { name: 'Luma Video configuration' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('article', { name: 'OpenAI Audio configuration' }),
    ).toBeInTheDocument();
  });
});
